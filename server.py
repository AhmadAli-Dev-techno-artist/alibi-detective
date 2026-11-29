"""Alibi — Interactive Noir Mystery Detective Agent server."""

from collections import OrderedDict, deque
from copy import deepcopy
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import threading
import time
import uuid

from cases import STARTER_CASES, sanitize_case
from gemini_client import call_gemini_json, load_api_key


ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
STATE_LOCK = threading.Lock()

# Safety & quota limits for public Cloud Run deployment
MAX_BODY_BYTES = 16 * 1024
MAX_QUESTION_CHARS = 400
MAX_CLAIM_CHARS = 400
MAX_MOTIVE_CHARS = 500
MAX_THEME_CHARS = 80
MAX_SETTING_CHARS = 150
MAX_AI_CASES = 25
MAX_SESSIONS = 250

# In-memory store of active cases (starter + bounded AI-generated) and per-visitor sessions
STARTER_IDS = {c["id"] for c in STARTER_CASES}
CASE_STORE: OrderedDict[str, dict] = OrderedDict(
    (c["id"], deepcopy(c)) for c in STARTER_CASES
)
SESSION_STORE: OrderedDict[tuple[str, str], dict] = OrderedDict()


class SlidingWindowRateLimiter:
    """Thread-safe per-IP sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], deque[float]] = {}

    def check(self, key: str, bucket_name: str, rules: tuple[tuple[int, int], ...]) -> tuple[bool, int]:
        """Record a hit if allowed across all (limit, window_seconds) rules; else return (False, retry_after)."""
        now = time.monotonic()
        bucket_key = (bucket_name, key)
        with self._lock:
            dq = self._buckets.setdefault(bucket_key, deque())
            max_window = max(w for _, w in rules)
            cutoff = now - max_window
            while dq and dq[0] < cutoff:
                dq.popleft()

            for limit, window in rules:
                win_start = now - window
                count = sum(1 for ts in dq if ts >= win_start)
                if count >= limit:
                    oldest_in_win = next((ts for ts in dq if ts >= win_start), now)
                    retry_after = max(1, int(oldest_in_win + window - now) + 1)
                    return False, retry_after

            dq.append(now)
            # Prune idle keys occasionally to prevent unbounded growth
            if len(self._buckets) > 2000:
                stale = [k for k, v in self._buckets.items() if not v]
                for k in stale:
                    del self._buckets[k]
            return True, 0


RATE_LIMITER = SlidingWindowRateLimiter()
AI_TURN_LIMITS = ((15, 60), (60, 3600))
CASE_GEN_LIMITS = ((3, 600), (8, 3600))


def _sanitize_visitor_id(raw: str | None) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", (raw or "").strip())
    return cleaned[:64] if len(cleaned) >= 8 else "default"


def _validate_text(value: str | None, field: str, max_len: int, required: bool = True) -> str:
    text = (value or "").strip()
    if required and not text:
        raise ValueError(f"{field} cannot be empty.")
    if len(text) > max_len:
        raise ValueError(f"{field} is too long (max {max_len} characters).")
    return text


def _get_or_init_session(visitor_id: str, case_id: str) -> dict | None:
    """Return mutable investigation session for (visitor_id, case_id), creating it if needed."""
    with STATE_LOCK:
        case = CASE_STORE.get(case_id)
        if not case:
            return None
        key = (visitor_id, case_id)
        if key not in SESSION_STORE:
            unlocked = [c["code"] for c in case["clues"] if c.get("unlockedByDefault")]
            SESSION_STORE[key] = {
                "caseId": case_id,
                "unlockedClues": unlocked,
                "suspicion": {s["id"]: 25 for s in case["suspects"]},
                "interrogations": {s["id"]: [] for s in case["suspects"]},
                "contradictions": [],
                "solved": False,
                "verdict": None,
            }
            while len(SESSION_STORE) > MAX_SESSIONS:
                SESSION_STORE.popitem(last=False)
        else:
            SESSION_STORE.move_to_end(key)
        return SESSION_STORE[key]


def _public_session_view(case: dict, session: dict) -> dict:
    """Build sanitized case + session payload safe to send to the browser."""
    safe_case = sanitize_case(case)
    unlocked_set = set(session["unlockedClues"])
    for clue in safe_case["clues"]:
        clue["unlocked"] = clue["code"] in unlocked_set
        if not clue["unlocked"]:
            clue["description"] = "Locked — press suspects or investigate to uncover this lead."
    return {
        "case": safe_case,
        "session": {
            "caseId": session["caseId"],
            "unlockedClues": list(session["unlockedClues"]),
            "suspicion": dict(session["suspicion"]),
            "interrogations": deepcopy(session["interrogations"]),
            "contradictions": deepcopy(session["contradictions"]),
            "solved": session["solved"],
            "verdict": deepcopy(session["verdict"]),
        },
    }


def _generate_case_with_ai(theme: str, setting: str) -> tuple[dict | None, str | None]:
    """Ask Gemini to generate a complete, logically consistent noir mystery case."""
    system_prompt = (
        "You are the Mystery Architect for Alibi, an interactive noir detective game. "
        "Generate an original, airtight, solvable mystery case in strict JSON. "
        "Every culprit MUST have a clear alibi claim that is directly contradicted by "
        "at least 2 unlocked clues using exact timestamps or physical facts."
    )
    user_prompt = f"""
Create a mystery case with theme "{theme}" set in "{setting}".
Return ONLY a JSON object matching this exact schema:
{{
  "title": "Short evocative noir title",
  "subtitle": "Case #... · Short tagline",
  "genre": "{theme}",
  "difficulty": "Standard",
  "location": "Specific crime scene location",
  "incidentTime": "HH:MM",
  "summary": "2-3 sentence briefing describing what happened and the 4 suspects.",
  "suspects": [
    {{
      "id": "lowercase_slug",
      "name": "Full Name",
      "role": "Job or role",
      "avatarInitials": "AB",
      "accentColor": "#f59e0b",
      "alibiClaim": "Exact claim with specific timestamps and location",
      "personality": "Voice and demeanor",
      "nervousTell": "Visible habit when lying or stressed",
      "secretTruth": "What really happened (only 1 suspect has isCulprit=true)",
      "isCulprit": false
    }}
  ],
  "clues": [
    {{
      "id": "clue-01",
      "code": "CLUE-01",
      "title": "Short clue name",
      "category": "Physical | Digital | Testimonial",
      "timestamp": "HH:MM",
      "description": "Concrete factual detail naming times, objects, or sightings.",
      "unlockedByDefault": true,
      "linkedSuspectIds": ["suspect_id"]
    }}
  ],
  "timeline": [
    {{"time": "HH:MM", "event": "Factual baseline event", "sourceCode": "CLUE-01"}}
  ],
  "solution": {{
    "culpritId": "exact id of the 1 culprit",
    "culpritName": "Full Name",
    "motive": "Clear motive",
    "howItHappened": "2-3 sentence factual explanation",
    "keyContradiction": "Exact explanation of how clues disprove culprit alibiClaim",
    "winningClueCodes": ["CLUE-01", "CLUE-02"]
  }}
}}
Requirements:
- Exactly 4 suspects; exactly 1 has isCulprit=true.
- Exactly 5 or 6 clues (CLUE-01 through CLUE-05/06); at least 4 have unlockedByDefault=true and 1-2 have unlockedByDefault=false.
- Use distinct accentColor hex codes (#f59e0b, #ec4899, #38bdf8, #10b981).
"""
    generated, err = call_gemini_json(system_prompt, user_prompt, temperature=0.85, timeout=50)
    if err or not isinstance(generated, dict):
        return None, err or "Invalid case payload"

    suspects = generated.get("suspects", [])
    clues = generated.get("clues", [])
    solution = generated.get("solution", {})
    if len(suspects) < 2 or len(clues) < 3 or not solution.get("culpritId"):
        return None, "Generated case missed required suspects, clues, or solution."

    case_id = f"case-ai-{uuid.uuid4().hex[:6]}"
    generated["id"] = case_id
    for idx, c in enumerate(clues, start=1):
        c.setdefault("id", f"clue-{idx:02d}")
        c.setdefault("code", f"CLUE-{idx:02d}")
        c.setdefault("unlockedByDefault", idx <= 4)
    return generated, None


def _interrogate_suspect(case: dict, session: dict, suspect_id: str, question: str, clue_code: str | None) -> dict:
    """Run an in-character interrogation turn + AI Detective Partner analysis."""
    suspect = next((s for s in case["suspects"] if s["id"] == suspect_id), None)
    if not suspect:
        raise ValueError("Unknown suspect")

    unlocked_clues = [c for c in case["clues"] if c["code"] in session["unlockedClues"]]
    locked_clues = [c for c in case["clues"] if c["code"] not in session["unlockedClues"]]
    presented_clue = next((c for c in unlocked_clues if c["code"] == clue_code), None) if clue_code else None
    history = session["interrogations"].get(suspect_id, [])[-6:]

    system_prompt = (
        "You run TWO synchronized voices for the detective game Alibi:\n"
        "1) The SUSPECT being interrogated: stay strictly in character based on their "
        "alibiClaim, personality, nervousTell, and secretTruth. Innocent suspects defend "
        "themselves honestly (though they may have harmless secrets); guilty suspects lie "
        "to protect their alibi unless directly cornered by hard evidence, in which case they "
        "sweat, deflect, or slip up.\n"
        "2) ALIBI PARTNER (the AI detective assistant): obey strict detective discipline — "
        "plan first, cite exact clue codes ([CLUE-01], etc.) and suspect quotes, NEVER guess, "
        "and explicitly list what is still unknown.\n"
        "Return strict JSON only."
    )
    user_prompt = json.dumps(
        {
            "caseSummary": case["summary"],
            "location": case["location"],
            "incidentTime": case["incidentTime"],
            "suspect": {
                "id": suspect["id"],
                "name": suspect["name"],
                "role": suspect["role"],
                "alibiClaim": suspect["alibiClaim"],
                "personality": suspect["personality"],
                "nervousTell": suspect["nervousTell"],
                "secretTruth": suspect["secretTruth"],
                "isCulprit": suspect["isCulprit"],
            },
            "recentTranscript": history,
            "playerQuestion": question,
            "presentedEvidence": presented_clue,
            "knownUnlockedClues": unlocked_clues,
            "lockedCluesAvailableToRevealIfRelevant": locked_clues,
            "outputSchema": {
                "inCharacterReply": "2-4 vivid sentences spoken directly by the suspect.",
                "demeanor": "Calm | Guarded | Defensive | Rattled | Cornered",
                "nervousCue": "Brief stage direction showing body language (or null)",
                "suspicionDelta": "integer between -10 and +25 based on evasiveness or exposure",
                "unlockClueCode": "Code of a locked clue ONLY if this interrogation naturally uncovers it, else null",
                "partnerAnalysis": {
                    "citedEvidence": ["CLUE-01 or quote reference actually used"],
                    "contradictionCaught": "Short contradiction statement if suspect's reply/alibi clashes with known evidence, else null",
                    "stillUnknown": ["1-2 specific gaps or unverified claims remaining"]
                }
            },
        },
        ensure_ascii=False,
    )

    ai_resp, err = call_gemini_json(system_prompt, user_prompt, temperature=0.65)
    if err or not isinstance(ai_resp, dict):
        ai_resp = {
            "inCharacterReply": (
                f"Look, I already told you: {suspect['alibiClaim']} "
                + (
                    f"Why are you waving {presented_clue['code']} in my face?"
                    if presented_clue
                    else "Ask someone else if you don't believe me."
                )
            ),
            "demeanor": "Guarded",
            "nervousCue": suspect.get("nervousTell"),
            "suspicionDelta": 5 if presented_clue else 0,
            "unlockClueCode": None,
            "partnerAnalysis": {
                "citedEvidence": [presented_clue["code"]] if presented_clue else [],
                "contradictionCaught": None,
                "stillUnknown": [
                    f"AI backend note: {err or 'unavailable'}; verify {suspect['name']}'s timeline manually."
                ],
            },
        }

    with STATE_LOCK:
        delta = int(ai_resp.get("suspicionDelta") or 0)
        delta = max(-15, min(30, delta))
        cur = session["suspicion"].get(suspect_id, 25)
        session["suspicion"][suspect_id] = max(0, min(100, cur + delta))

        unlock_code = ai_resp.get("unlockClueCode")
        valid_locked = {c["code"] for c in case["clues"] if c["code"] not in session["unlockedClues"]}
        newly_unlocked = None
        if unlock_code in valid_locked:
            session["unlockedClues"].append(unlock_code)
            newly_unlocked = next(c for c in case["clues"] if c["code"] == unlock_code)

        partner = ai_resp.get("partnerAnalysis") or {}
        contradiction = partner.get("contradictionCaught")
        if contradiction:
            entry = {
                "id": f"contra-{len(session['contradictions']) + 1}",
                "suspectId": suspect_id,
                "suspectName": suspect["name"],
                "summary": contradiction,
                "evidence": partner.get("citedEvidence", []),
            }
            if not any(c["summary"] == contradiction for c in session["contradictions"]):
                session["contradictions"].append(entry)

        turn_record = {
            "question": question,
            "presentedClueCode": presented_clue["code"] if presented_clue else None,
            "reply": ai_resp.get("inCharacterReply", ""),
            "demeanor": ai_resp.get("demeanor", "Guarded"),
            "nervousCue": ai_resp.get("nervousCue"),
            "partnerAnalysis": partner,
            "newlyUnlockedClue": newly_unlocked["code"] if newly_unlocked else None,
        }
        session["interrogations"].setdefault(suspect_id, []).append(turn_record)

    return turn_record


def _call_out_lie(case: dict, session: dict, suspect_id: str, claim: str, clue_code: str) -> dict:
    """Evaluate a player's 'Call Out a Lie!' confrontation pairing a claim and clue."""
    suspect = next((s for s in case["suspects"] if s["id"] == suspect_id), None)
    clue = next(
        (c for c in case["clues"] if c["code"] == clue_code and c["code"] in session["unlockedClues"]),
        None,
    )
    if not suspect or not clue:
        raise ValueError("Select a valid suspect and unlocked clue.")

    system_prompt = (
        "You are the impartial Case Referee AND the suspect in Alibi. "
        "The player is formally calling out a contradiction by confronting a suspect "
        "with a specific piece of evidence. Judge strictly from the facts whether the "
        "evidence genuinely contradicts the suspect's claim or alibi. Never fake a match."
    )
    user_prompt = json.dumps(
        {
            "suspect": {
                "id": suspect["id"],
                "name": suspect["name"],
                "alibiClaim": suspect["alibiClaim"],
                "secretTruth": suspect["secretTruth"],
                "isCulprit": suspect["isCulprit"],
                "personality": suspect["personality"],
            },
            "claimBeingChallenged": claim,
            "presentedClue": clue,
            "outputSchema": {
                "isValidContradiction": "boolean — true ONLY if clue directly contradicts the suspect's claim/alibi",
                "verdictBanner": "Short headline (e.g. 'ALIBI SHATTERED' or 'NO DIRECT CONTRADICTION')",
                "suspectReaction": "2-3 sentences in-character reaction from the suspect",
                "contradictionSummary": "1 concise sentence citing the suspect's claim vs the clue code",
                "stillUnknown": "1 sentence on what still needs proving even after this confrontation"
            },
        },
        ensure_ascii=False,
    )
    result, err = call_gemini_json(system_prompt, user_prompt, temperature=0.3)
    if err or not isinstance(result, dict):
        is_match = suspect_id in clue.get("linkedSuspectIds", []) and suspect["isCulprit"]
        result = {
            "isValidContradiction": is_match,
            "verdictBanner": "CONTRADICTION LOGGED" if is_match else "CLAIM UNREFUTED",
            "suspectReaction": (
                f"{suspect['name']} freezes for a beat before muttering about {clue['code']}."
                if is_match
                else f"{suspect['name']} shrugs: '{clue['code']} doesn't prove I lied.'"
            ),
            "contradictionSummary": (
                f"{suspect['name']}'s alibi clashes with {clue['code']} ({clue['title']})."
                if is_match
                else f"{clue['code']} does not directly disprove {suspect['name']}'s statement."
            ),
            "stillUnknown": "Check remaining unlocked leads and timestamps before making a final accusation.",
        }

    with STATE_LOCK:
        if result.get("isValidContradiction"):
            session["suspicion"][suspect_id] = min(100, session["suspicion"].get(suspect_id, 25) + 30)
            entry = {
                "id": f"contra-{len(session['contradictions']) + 1}",
                "suspectId": suspect_id,
                "suspectName": suspect["name"],
                "summary": result.get("contradictionSummary", ""),
                "evidence": [clue["code"]],
            }
            if not any(c["summary"] == entry["summary"] for c in session["contradictions"]):
                session["contradictions"].append(entry)

        session["interrogations"].setdefault(suspect_id, []).append(
            {
                "question": f"[CALL OUT LIE] Claim: \"{claim}\" vs {clue['code']}",
                "presentedClueCode": clue["code"],
                "reply": result.get("suspectReaction", ""),
                "demeanor": "Cornered" if result.get("isValidContradiction") else "Defensive",
                "nervousCue": result.get("verdictBanner"),
                "partnerAnalysis": {
                    "citedEvidence": [clue["code"]],
                    "contradictionCaught": result.get("contradictionSummary") if result.get("isValidContradiction") else None,
                    "stillUnknown": [result.get("stillUnknown", "")],
                },
                "newlyUnlockedClue": None,
            }
        )
    return result


def _partner_brief(case: dict, session: dict) -> dict:
    """Generate a structured detective partner briefing (Plan, Cite, Unknowns)."""
    unlocked_clues = [c for c in case["clues"] if c["code"] in session["unlockedClues"]]
    system_prompt = (
        "You are Alibi's AI Detective Partner. Follow the Great Detective discipline strictly:\n"
        "1) Plan first\n2) Cite exact evidence codes ([CLUE-01], etc.)\n"
        "3) Never guess or accuse without proof\n"
        "4) Clearly state what you still do not know.\n"
        "DO NOT spoil the secret culprit unless the unlocked evidence & contradictions already prove it."
    )
    user_prompt = json.dumps(
        {
            "caseTitle": case["title"],
            "summary": case["summary"],
            "suspectClaims": [{"name": s["name"], "role": s["role"], "alibiClaim": s["alibiClaim"]} for s in case["suspects"]],
            "unlockedClues": unlocked_clues,
            "lockedClueCount": len(case["clues"]) - len(unlocked_clues),
            "contradictionsFound": session["contradictions"],
            "interrogationCounts": {k: len(v) for k, v in session["interrogations"].items()},
            "outputSchema": {
                "investigationPlan": ["2-3 ordered next steps"],
                "reconstructedTimeline": [{"time": "HH:MM", "fact": "Event with [CLUE-XX] citation"}],
                "evidenceSummary": ["Key deduction strictly citing [CLUE-XX]"],
                "stillUnknown": ["2-3 specific unverified gaps or locked leads"],
                "recommendedNextMove": "One concrete suggestion for the player right now"
            },
        },
        ensure_ascii=False,
    )
    brief, err = call_gemini_json(system_prompt, user_prompt, temperature=0.3)
    if err or not isinstance(brief, dict):
        brief = {
            "investigationPlan": [
                "Cross-check each suspect's claimed location against timestamps in unlocked clues.",
                "Interrogate suspects with unverified alibis to uncover locked leads.",
                "Use 'Call Out a Lie' once a clue directly refutes a suspect's timestamp.",
            ],
            "reconstructedTimeline": [
                {"time": t["time"], "fact": f"{t['event']} [{t['sourceCode']}]"}
                for t in case.get("timeline", [])
            ],
            "evidenceSummary": [f"[{c['code']}] {c['title']}: {c['description']}" for c in unlocked_clues[:3]],
            "stillUnknown": [
                f"{len(case['clues']) - len(unlocked_clues)} hidden clue(s) have not been uncovered yet.",
                "Not all suspect statements have been stress-tested against physical evidence.",
            ],
            "recommendedNextMove": "Question the suspect whose timeline overlaps closest with the incident window.",
        }
    return brief


def _submit_accusation(case: dict, session: dict, suspect_id: str, motive: str, clue_codes: list[str]) -> dict:
    """Grade the player's final accusation against the hidden case solution."""
    solution = case["solution"]
    accused = next((s for s in case["suspects"] if s["id"] == suspect_id), None)
    if not accused:
        raise ValueError("Invalid suspect selected.")

    is_correct = suspect_id == solution["culpritId"]
    winning_set = set(solution.get("winningClueCodes", []))
    cited_set = set(clue_codes)
    evidence_overlap = len(winning_set & cited_set)

    score = 0
    if is_correct:
        score += 65
        score += min(25, evidence_overlap * 12)
        if len(motive.strip()) >= 8:
            score += 10
    else:
        score = min(30, evidence_overlap * 10)

    verdict = {
        "correct": is_correct,
        "score": score,
        "accusedName": accused["name"],
        "trueCulpritName": solution["culpritName"],
        "trueMotive": solution["motive"],
        "howItHappened": solution["howItHappened"],
        "keyContradiction": solution["keyContradiction"],
        "winningClueCodes": solution.get("winningClueCodes", []),
        "citedClueCodes": clue_codes,
    }
    with STATE_LOCK:
        session["solved"] = True
        session["verdict"] = verdict
    return verdict


class AlibiHandler(SimpleHTTPRequestHandler):
    """HTTP handler serving static UI files and Alibi JSON APIs."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        print(f"[alibi] {self._client_ip()} - {format % args}")

    def _client_ip(self) -> str:
        forwarded = self.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return self.client_address[0]

    def _visitor_id(self) -> str:
        return _sanitize_visitor_id(self.headers.get("X-Alibi-Session"))

    def _send_json(self, status: int, payload: dict, extra_headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > MAX_BODY_BYTES:
            raise OverflowError(f"Request body exceeds {MAX_BODY_BYTES} bytes.")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _enforce_rate_limit(self, bucket: str, rules: tuple[tuple[int, int], ...]) -> bool:
        allowed, retry_after = RATE_LIMITER.check(self._client_ip(), bucket, rules)
        if not allowed:
            self._send_json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": f"Rate limit reached. Try again in {retry_after}s."},
                {"Retry-After": str(retry_after)},
            )
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "app": "Alibi Detective Agent",
                    "apiKeyConfigured": bool(load_api_key()),
                    "caseCount": len(CASE_STORE),
                },
            )
            return

        if self.path == "/api/cases":
            visitor_id = self._visitor_id()
            cases_payload = []
            for cid in list(CASE_STORE.keys()):
                case = CASE_STORE.get(cid)
                if not case:
                    continue
                session = _get_or_init_session(visitor_id, cid)
                if session:
                    cases_payload.append(_public_session_view(case, session))
            self._send_json(HTTPStatus.OK, {"cases": cases_payload})
            return

        if self.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        try:
            body = self._read_json_body()
        except OverflowError as exc:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": str(exc)})
            return
        except Exception:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body"})
            return

        visitor_id = self._visitor_id()

        if self.path == "/api/case/generate":
            if not self._enforce_rate_limit("case_gen", CASE_GEN_LIMITS):
                return
            try:
                theme = _validate_text(body.get("theme") or "Classic Noir", "Theme", MAX_THEME_CHARS)
                setting = _validate_text(
                    body.get("setting") or "Rainy midnight art gallery",
                    "Crime scene setting",
                    MAX_SETTING_CHARS,
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            generated, err = _generate_case_with_ai(theme, setting)
            if err or not generated:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"error": err or "Case generation failed"})
                return
            with STATE_LOCK:
                CASE_STORE[generated["id"]] = generated
                # Evict oldest non-starter AI case if memory cap exceeded
                ai_ids = [cid for cid in CASE_STORE if cid not in STARTER_IDS]
                while len(ai_ids) > MAX_AI_CASES:
                    oldest_id = ai_ids.pop(0)
                    CASE_STORE.pop(oldest_id, None)
            session = _get_or_init_session(visitor_id, generated["id"])
            self._send_json(HTTPStatus.OK, _public_session_view(generated, session))
            return

        case_id = body.get("caseId")
        case = CASE_STORE.get(case_id)
        session = _get_or_init_session(visitor_id, case_id) if case else None
        if not case or not session:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Case not found"})
            return

        try:
            if self.path == "/api/interrogate":
                if not self._enforce_rate_limit("ai_turn", AI_TURN_LIMITS):
                    return
                suspect_id = body.get("suspectId", "")
                question = _validate_text(body.get("question"), "Question", MAX_QUESTION_CHARS)
                clue_code = body.get("clueCode") or None
                turn = _interrogate_suspect(case, session, suspect_id, question, clue_code)
                self._send_json(
                    HTTPStatus.OK,
                    {"turn": turn, "state": _public_session_view(case, session)},
                )
                return

            if self.path == "/api/call-out":
                if not self._enforce_rate_limit("ai_turn", AI_TURN_LIMITS):
                    return
                suspect_id = body.get("suspectId", "")
                claim = _validate_text(body.get("claim"), "Claim", MAX_CLAIM_CHARS)
                clue_code = _validate_text(body.get("clueCode"), "Clue", 32)
                result = _call_out_lie(case, session, suspect_id, claim, clue_code)
                self._send_json(
                    HTTPStatus.OK,
                    {"result": result, "state": _public_session_view(case, session)},
                )
                return

            if self.path == "/api/partner-brief":
                if not self._enforce_rate_limit("ai_turn", AI_TURN_LIMITS):
                    return
                brief = _partner_brief(case, session)
                self._send_json(HTTPStatus.OK, {"brief": brief})
                return

            if self.path == "/api/accuse":
                suspect_id = body.get("suspectId", "")
                motive = _validate_text(body.get("motive"), "Motive", MAX_MOTIVE_CHARS, required=False)
                clue_codes = body.get("clueCodes") or []
                if not isinstance(clue_codes, list) or len(clue_codes) > 20:
                    raise ValueError("Invalid clue selection.")
                verdict = _submit_accusation(case, session, suspect_id, motive, clue_codes)
                self._send_json(
                    HTTPStatus.OK,
                    {"verdict": verdict, "state": _public_session_view(case, session)},
                )
                return

            if self.path == "/api/case/reset":
                with STATE_LOCK:
                    SESSION_STORE.pop((visitor_id, case_id), None)
                fresh = _get_or_init_session(visitor_id, case_id)
                self._send_json(HTTPStatus.OK, _public_session_view(case, fresh))
                return
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown API endpoint"})


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), AlibiHandler)
    print(f"Alibi Detective Agent running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Alibi server.")
        server.server_close()


if __name__ == "__main__":
    main()
