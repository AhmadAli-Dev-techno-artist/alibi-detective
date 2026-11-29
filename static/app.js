const state = {
  cases: [],
  activeCaseId: null,
  activeSuspectId: null,
  busy: false,
};

const el = (id) => document.getElementById(id);

function getActiveBundle() {
  return state.cases.find((c) => c.case.id === state.activeCaseId) || null;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getVisitorSessionId() {
  const key = "alibi_visitor_session";
  let sid = sessionStorage.getItem(key);
  if (!sid) {
    sid = (crypto?.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36));
    sessionStorage.setItem(key, sid);
  }
  return sid;
}

async function apiFetch(url, options = {}) {
  const resp = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Alibi-Session": getVisitorSessionId(),
      ...(options.headers || {}),
    },
  });
  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

function upsertBundle(bundle) {
  const idx = state.cases.findIndex((c) => c.case.id === bundle.case.id);
  if (idx >= 0) {
    state.cases[idx] = bundle;
  } else {
    state.cases.unshift(bundle);
  }
}

function renderCaseSelector() {
  const select = el("case-select");
  select.innerHTML = state.cases
    .map(
      (b) =>
        `<option value="${escapeHtml(b.case.id)}" ${
          b.case.id === state.activeCaseId ? "selected" : ""
        }>${escapeHtml(b.case.title)}</option>`
    )
    .join("");
}

function renderBanner(bundle) {
  const { case: c, session } = bundle;
  el("case-genre-tag").textContent = c.genre.toUpperCase();
  el("case-location-tag").textContent = c.location;
  el("case-time-tag").textContent = `INCIDENT ${c.incidentTime}`;
  el("case-title").textContent = c.title;
  el("case-summary").textContent = c.summary;

  const unlockedCount = c.clues.filter((cl) => cl.unlocked).length;
  el("stat-clues").textContent = `${unlockedCount}/${c.clues.length}`;
  el("stat-contradictions").textContent = String(session.contradictions.length);
}

function renderSuspects(bundle) {
  const { case: c, session } = bundle;
  const list = el("suspects-list");
  list.innerHTML = c.suspects
    .map((s) => {
      const susp = session.suspicion[s.id] ?? 25;
      const active = s.id === state.activeSuspectId ? "active" : "";
      return `
        <button class="suspect-card ${active}" data-suspect-id="${escapeHtml(s.id)}" type="button">
          <div class="suspect-card-top">
            <div class="avatar-circle" style="border: 1px solid ${escapeHtml(s.accentColor || "#f59e0b")}">${escapeHtml(s.avatarInitials)}</div>
            <div>
              <div class="suspect-name">${escapeHtml(s.name)}</div>
              <div class="suspect-role">${escapeHtml(s.role)}</div>
            </div>
          </div>
          <p class="suspect-alibi-preview">"${escapeHtml(s.alibiClaim)}"</p>
          <div class="suspicion-bar-wrap" title="Suspicion: ${susp}%">
            <div class="suspicion-bar-fill" style="width: ${susp}%"></div>
          </div>
        </button>
      `;
    })
    .join("");

  list.querySelectorAll(".suspect-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeSuspectId = btn.dataset.suspectId;
      renderAll();
    });
  });
}

function renderInterrogationRoom(bundle) {
  const { case: c, session } = bundle;
  const suspect = c.suspects.find((s) => s.id === state.activeSuspectId) || c.suspects[0];
  if (!suspect) return;
  state.activeSuspectId = suspect.id;

  el("active-avatar").textContent = suspect.avatarInitials;
  el("active-suspect-name").textContent = suspect.name;
  el("active-suspect-role").textContent = suspect.role;
  el("active-alibi-text").textContent = `"${suspect.alibiClaim}"`;

  const susp = session.suspicion[suspect.id] ?? 25;
  el("active-suspicion").textContent = `Suspicion: ${susp}%`;

  const turns = session.interrogations[suspect.id] || [];
  const lastDemeanor = turns.length ? turns[turns.length - 1].demeanor : "Guarded";
  el("active-demeanor").textContent = lastDemeanor;

  const feed = el("transcript-feed");
  if (!turns.length) {
    feed.innerHTML = `
      <div class="empty-transcript">
        No questions asked to <strong>${escapeHtml(suspect.name)}</strong> yet.
        Pick a quick prompt below, ask your own question, or attach a clue to press their alibi.
      </div>
    `;
  } else {
    feed.innerHTML = turns
      .map((t) => {
        const clueTag = t.presentedClueCode
          ? `<span class="mono-tag">${escapeHtml(t.presentedClueCode)}</span> `
          : "";
        const cue = t.nervousCue
          ? `<div class="nervous-cue">[${escapeHtml(t.nervousCue)}]</div>`
          : "";
        const pa = t.partnerAnalysis || {};
        const cited = (pa.citedEvidence || []).length
          ? `<strong>Cited:</strong> ${escapeHtml(pa.citedEvidence.join(", "))}`
          : "<strong>Cited:</strong> No hard clue linked yet";
        const contra = pa.contradictionCaught
          ? `<div style="color:#fca5a5;margin-top:3px;"><strong>Contradiction:</strong> ${escapeHtml(pa.contradictionCaught)}</div>`
          : "";
        const unknown = (pa.stillUnknown || []).length
          ? `<div style="margin-top:3px;color:#94a3b8;"><strong>Still unknown:</strong> ${escapeHtml(pa.stillUnknown.join(" "))}</div>`
          : "";
        const unlockBanner = t.newlyUnlockedClue
          ? `<div style="color:#fcd34d;margin-top:3px;"><strong>New Lead Unlocked:</strong> ${escapeHtml(t.newlyUnlockedClue)}</div>`
          : "";

        return `
          <div class="msg-group">
            <div class="bubble bubble-player">${clueTag}${escapeHtml(t.question)}</div>
            <div class="bubble bubble-suspect">${cue}${escapeHtml(t.reply)}</div>
            <div class="partner-note ${pa.contradictionCaught ? "has-contradiction" : ""}">
              <div>${cited}</div>
              ${contra}
              ${unlockBanner}
              ${unknown}
            </div>
          </div>
        `;
      })
      .join("");
    feed.scrollTop = feed.scrollHeight;
  }

  // Quick prompts
  const prompts = [
    `Walk me through ${c.incidentTime} minute by minute.`,
    "Can anyone verify your whereabouts?",
    "Did you notice anyone near the scene?",
  ];
  el("quick-prompts").innerHTML = prompts
    .map((p) => `<button class="quick-chip" type="button">${escapeHtml(p)}</button>`)
    .join("");
  el("quick-prompts")
    .querySelectorAll(".quick-chip")
    .forEach((chip) => {
      chip.addEventListener("click", () => {
        el("ask-input").value = chip.textContent;
        el("ask-input").focus();
      });
    });

  // Clue selects
  const unlocked = c.clues.filter((cl) => cl.unlocked);
  el("ask-clue-select").innerHTML =
    `<option value="">No evidence attached (just ask)</option>` +
    unlocked
      .map((cl) => `<option value="${escapeHtml(cl.code)}">${escapeHtml(cl.code)} · ${escapeHtml(cl.title)}</option>`)
      .join("");

  el("callout-clue-select").innerHTML = unlocked
    .map((cl) => `<option value="${escapeHtml(cl.code)}">${escapeHtml(cl.code)} · ${escapeHtml(cl.title)}</option>`)
    .join("");

  if (!el("callout-claim").dataset.edited) {
    el("callout-claim").value = suspect.alibiClaim;
  }
}

function renderEvidenceBoard(bundle) {
  const { case: c, session } = bundle;

  el("board-clues").innerHTML = c.clues
    .map(
      (cl) => `
      <div class="clue-card ${cl.unlocked ? "" : "locked"}">
        <div class="clue-top">
          <span class="mono-tag">${escapeHtml(cl.code)}</span>
          <span class="mono-tag muted">${escapeHtml(cl.category)} · ${escapeHtml(cl.timestamp)}</span>
        </div>
        <div class="clue-title">${escapeHtml(cl.title)}</div>
        <div class="clue-desc">${escapeHtml(cl.description)}</div>
      </div>
    `
    )
    .join("");

  el("board-contradictions").innerHTML = session.contradictions.length
    ? session.contradictions
        .map(
          (ct) => `
          <div class="contradiction-card">
            <div style="margin-bottom:4px;"><strong>${escapeHtml(ct.suspectName)}</strong> · <span class="mono-tag">${escapeHtml((ct.evidence || []).join(", ") || "EVIDENCE")}</span></div>
            <div>${escapeHtml(ct.summary)}</div>
          </div>
        `
        )
        .join("")
    : `<div class="empty-transcript" style="padding:24px 8px;">No contradictions exposed yet. Interrogate suspects with clues or use <strong>Call Out a Lie!</strong></div>`;

  el("board-timeline").innerHTML = (c.timeline || [])
    .map(
      (t) => `
      <div class="timeline-item">
        <div class="timeline-time">${escapeHtml(t.time)}</div>
        <div>
          <div>${escapeHtml(t.event)}</div>
          <span class="mono-tag muted" style="margin-top:4px;display:inline-block;">${escapeHtml(t.sourceCode)}</span>
        </div>
      </div>
    `
    )
    .join("");
}

function renderAll() {
  const bundle = getActiveBundle();
  if (!bundle) return;
  renderCaseSelector();
  renderBanner(bundle);
  renderSuspects(bundle);
  renderInterrogationRoom(bundle);
  renderEvidenceBoard(bundle);
}

function setBusy(busy, label = null) {
  state.busy = busy;
  el("btn-ask-submit").disabled = busy;
  el("btn-callout-submit").disabled = busy;
  el("btn-generate-submit").disabled = busy;
  if (label) {
    el("btn-ask-submit").textContent = label;
  } else {
    el("btn-ask-submit").textContent = "Question";
  }
}

async function init() {
  try {
    const health = await apiFetch("/api/health");
    const pill = el("api-status-pill");
    if (health.apiKeyConfigured) {
      pill.textContent = "GEMINI AI READY";
      pill.classList.remove("warn");
    } else {
      pill.textContent = "NO API KEY";
      pill.classList.add("warn");
    }
  } catch {
    el("api-status-pill").textContent = "OFFLINE";
    el("api-status-pill").classList.add("warn");
  }

  const data = await apiFetch("/api/cases");
  state.cases = data.cases || [];
  if (state.cases.length) {
    state.activeCaseId = state.cases[0].case.id;
    state.activeSuspectId = state.cases[0].case.suspects[0].id;
  }
  renderAll();
}

// Event Listeners
el("case-select").addEventListener("change", (e) => {
  state.activeCaseId = e.target.value;
  const bundle = getActiveBundle();
  state.activeSuspectId = bundle?.case.suspects[0]?.id || null;
  delete el("callout-claim").dataset.edited;
  renderAll();
});

el("tab-ask").addEventListener("click", () => {
  el("tab-ask").classList.add("active");
  el("tab-callout").classList.remove("active");
  el("form-ask").classList.remove("hidden");
  el("form-callout").classList.add("hidden");
});

el("tab-callout").addEventListener("click", () => {
  el("tab-callout").classList.add("active");
  el("tab-ask").classList.remove("active");
  el("form-callout").classList.remove("hidden");
  el("form-ask").classList.add("hidden");
});

el("callout-claim").addEventListener("input", () => {
  el("callout-claim").dataset.edited = "1";
});

document.querySelectorAll(".board-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".board-tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    ["clues", "contradictions", "timeline"].forEach((name) => {
      el(`board-${name}`).classList.toggle("hidden", name !== tab.dataset.board);
    });
  });
});

document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", () => {
    el(btn.dataset.close).classList.add("hidden");
  });
});

el("form-ask").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.busy) return;
  const question = el("ask-input").value.trim();
  if (!question) return;

  setBusy(true, "Asking...");
  try {
    const res = await apiFetch("/api/interrogate", {
      method: "POST",
      body: JSON.stringify({
        caseId: state.activeCaseId,
        suspectId: state.activeSuspectId,
        question,
        clueCode: el("ask-clue-select").value || null,
      }),
    });
    el("ask-input").value = "";
    upsertBundle(res.state);
    renderAll();
  } catch (err) {
    alert(err.message);
  } finally {
    setBusy(false);
  }
});

el("form-callout").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.busy) return;
  const claim = el("callout-claim").value.trim();
  const clueCode = el("callout-clue-select").value;
  if (!claim || !clueCode) return;

  setBusy(true, "Checking...");
  try {
    const res = await apiFetch("/api/call-out", {
      method: "POST",
      body: JSON.stringify({
        caseId: state.activeCaseId,
        suspectId: state.activeSuspectId,
        claim,
        clueCode,
      }),
    });
    upsertBundle(res.state);
    renderAll();
  } catch (err) {
    alert(err.message);
  } finally {
    setBusy(false);
  }
});

el("btn-new-case").addEventListener("click", () => {
  el("modal-generate").classList.remove("hidden");
});

el("form-generate").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.busy) return;
  el("btn-generate-submit").textContent = "Generating...";
  setBusy(true);
  try {
    const bundle = await apiFetch("/api/case/generate", {
      method: "POST",
      body: JSON.stringify({
        theme: el("gen-theme").value,
        setting: el("gen-setting").value.trim(),
      }),
    });
    upsertBundle(bundle);
    state.activeCaseId = bundle.case.id;
    state.activeSuspectId = bundle.case.suspects[0].id;
    el("modal-generate").classList.add("hidden");
    renderAll();
  } catch (err) {
    alert(err.message);
  } finally {
    el("btn-generate-submit").textContent = "Generate Case";
    setBusy(false);
  }
});

el("btn-partner-brief").addEventListener("click", async () => {
  el("modal-brief").classList.remove("hidden");
  el("brief-body").innerHTML = "Reviewing evidence board and planning next steps...";
  try {
    const { brief } = await apiFetch("/api/partner-brief", {
      method: "POST",
      body: JSON.stringify({ caseId: state.activeCaseId }),
    });
    el("brief-body").innerHTML = `
      <div class="brief-section">
        <h4>1. Investigation Plan</h4>
        <ul>${(brief.investigationPlan || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
      </div>
      <div class="brief-section">
        <h4>2. Reconstructed Timeline</h4>
        <ul>${(brief.reconstructedTimeline || []).map((x) => `<li><strong>${escapeHtml(x.time)}</strong> — ${escapeHtml(x.fact)}</li>`).join("")}</ul>
      </div>
      <div class="brief-section">
        <h4>3. Evidence Cited</h4>
        <ul>${(brief.evidenceSummary || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
      </div>
      <div class="brief-section">
        <h4>4. What We Still Do Not Know</h4>
        <ul>${(brief.stillUnknown || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
      </div>
      <div class="brief-section">
        <h4>Recommended Next Move</h4>
        <div>${escapeHtml(brief.recommendedNextMove || "")}</div>
      </div>
    `;
  } catch (err) {
    el("brief-body").textContent = err.message;
  }
});

el("btn-accuse").addEventListener("click", () => {
  const bundle = getActiveBundle();
  if (!bundle) return;
  const { case: c, session } = bundle;
  el("accuse-suspect").innerHTML = c.suspects
    .map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.name)} (${escapeHtml(s.role)})</option>`)
    .join("");
  el("accuse-clues-checklist").innerHTML = c.clues
    .filter((cl) => cl.unlocked)
    .map(
      (cl) => `
      <label class="clue-check-item">
        <input type="checkbox" value="${escapeHtml(cl.code)}" />
        <span><strong>${escapeHtml(cl.code)}</strong> ${escapeHtml(cl.title)}</span>
      </label>
    `
    )
    .join("");
  el("verdict-result").classList.add("hidden");
  if (session.verdict) {
    showVerdict(session.verdict);
  }
  el("modal-accuse").classList.remove("hidden");
});

function showVerdict(v) {
  const box = el("verdict-result");
  box.classList.remove("hidden");
  box.innerHTML = `
    <h4 style="margin:0 0 6px;color:${v.correct ? "#10b981" : "#ef4444"};">
      ${v.correct ? "CASE CRACKED!" : "WRONG SUSPECT"} · Score: ${v.score}/100
    </h4>
    <p><strong>True Culprit:</strong> ${escapeHtml(v.trueCulpritName)}</p>
    <p><strong>Motive:</strong> ${escapeHtml(v.trueMotive)}</p>
    <p><strong>How It Happened:</strong> ${escapeHtml(v.howItHappened)}</p>
    <p><strong>Key Contradiction:</strong> ${escapeHtml(v.keyContradiction)}</p>
    <p><strong>Winning Evidence:</strong> ${escapeHtml((v.winningClueCodes || []).join(", "))}</p>
  `;
}

el("form-accuse").addEventListener("submit", async (e) => {
  e.preventDefault();
  const checked = Array.from(
    el("accuse-clues-checklist").querySelectorAll("input:checked")
  ).map((i) => i.value);
  try {
    const res = await apiFetch("/api/accuse", {
      method: "POST",
      body: JSON.stringify({
        caseId: state.activeCaseId,
        suspectId: el("accuse-suspect").value,
        motive: el("accuse-motive").value.trim(),
        clueCodes: checked,
      }),
    });
    upsertBundle(res.state);
    showVerdict(res.verdict);
    renderAll();
  } catch (err) {
    alert(err.message);
  }
});

el("btn-reset-case").addEventListener("click", async () => {
  const fresh = await apiFetch("/api/case/reset", {
    method: "POST",
    body: JSON.stringify({ caseId: state.activeCaseId }),
  });
  upsertBundle(fresh);
  delete el("callout-claim").dataset.edited;
  renderAll();
});

init();
