"""Built-in starter mystery cases and sanitization helpers for Alibi."""

from copy import deepcopy


STARTER_CASES = [
    {
        "id": "case-velvet-sax",
        "title": "Midnight at the Velvet Sax",
        "subtitle": "Case #001 · Theft of the 1958 Gold Master Tape",
        "genre": "Classic Noir",
        "difficulty": "Standard",
        "location": "The Velvet Sax Jazz Lounge, Sound Booth B",
        "incidentTime": "23:42",
        "summary": (
            "During the rain-soaked finale at The Velvet Sax, someone slipped into "
            "the locked Sound Booth B and vanished with the priceless 1958 Gold Master "
            "Tape. Four insiders were in the building between 23:00 and midnight. "
            "Interrogate their alibis, match timestamps against physical clues, and "
            "catch the lie before the midnight train leaves town."
        ),
        "suspects": [
            {
                "id": "marcus",
                "name": "Marcus Vance",
                "role": "Club Sound Engineer",
                "avatarInitials": "MV",
                "accentColor": "#f59e0b",
                "alibiClaim": (
                    "I locked Sound Booth B at 23:15 right after the soundcheck, walked "
                    "down to the basement breaker room, and stayed there fixing a hum "
                    "until 23:55."
                ),
                "personality": (
                    "Exhausted, technical, chain-drinks espresso, speaks in clipped "
                    "audio-engineering jargon and hates being blamed for gear failure."
                ),
                "nervousTell": "Taps his brass booth key against his coffee mug when pressed on timing.",
                "secretTruth": (
                    "Marcus is innocent of the theft, though he left the booth window "
                    "latched loosely because the exhaust fan broke. He really was in the "
                    "basement from 23:20 to 23:55, which the power spike log confirms—he "
                    "just doesn't want the owner to fire him for the broken fan."
                ),
                "isCulprit": False,
            },
            {
                "id": "claire",
                "name": "Claire Moreau",
                "role": "Headline Jazz Vocalist",
                "avatarInitials": "CM",
                "accentColor": "#ec4899",
                "alibiClaim": (
                    "I was in Dressing Room 2 warming up my voice from 23:10 straight "
                    "through 23:50. I never went near the back corridor or Sound Booth B."
                ),
                "personality": (
                    "Poised, velvet-voiced, theatrical, deflects hard questions with "
                    "charm and old-Hollywood elegance."
                ),
                "nervousTell": "Adjusts her left satin glove whenever someone mentions velvet dust or ink.",
                "secretTruth": (
                    "Claire IS the culprit. Desperate to pay off gambling debts, she "
                    "slipped out of Dressing Room 2 at 23:36 while the band covered the "
                    "noise, used a copied key she lifted from the manager's desk at 23:05, "
                    "grabbed the Gold Master Tape at 23:42, and accidentally brushed "
                    "fresh crimson stage-paint on the back stairs AND left a silver "
                    "sequin inside Sound Booth B. Her claim that she never entered the "
                    "back corridor is directly false."
                ),
                "isCulprit": True,
            },
            {
                "id": "julian",
                "name": "Julian Cross",
                "role": "Rival Record Producer",
                "avatarInitials": "JC",
                "accentColor": "#38bdf8",
                "alibiClaim": (
                    "I was sitting at Table 4 sipping bourbon from 23:15 until the lights "
                    "went up at 23:55. Ask the bartender—he poured me two doubles."
                ),
                "personality": (
                    "Slick, arrogant, wealthy, treats the detective like a nuisance and "
                    "drops lawyer threats when cornered."
                ),
                "nervousTell": "Checks his gold pocket watch and scoffs loudly.",
                "secretTruth": (
                    "Julian wanted to BUY the tape legally, not steal it. He stepped "
                    "outside to the alley payphone at 23:30 to call his financier, which "
                    "is why he wasn't at Table 4 for 8 minutes—he lies about leaving "
                    "Table 4 because he was making an illegal side-deal offer, not "
                    "stealing the tape."
                ),
                "isCulprit": False,
            },
            {
                "id": "eddie",
                "name": "Eddie 'Specs' Navarro",
                "role": "Night Bartender",
                "avatarInitials": "EN",
                "accentColor": "#10b981",
                "alibiClaim": (
                    "I was behind the main bar the whole hour. Wait—I did step into the "
                    "ice alley for a smoke around 23:35, but I saw nobody go near the booth."
                ),
                "personality": (
                    "Observant, street-smart, fidgets with a bar towel, wants to help "
                    "but is scared of crossing big-shot guests."
                ),
                "nervousTell": "Polishes the same glass twice when holding back gossip.",
                "secretTruth": (
                    "Eddie saw Julian at the alley payphone at 23:33 and heard heels "
                    "clicking rapidly down the back corridor toward Sound Booth B around "
                    "23:40, but hasn't volunteered it yet unless pressed politely."
                ),
                "isCulprit": False,
            },
        ],
        "clues": [
            {
                "id": "clue-01",
                "code": "CLUE-01",
                "title": "Sequins by the Tape Vault",
                "category": "Physical",
                "timestamp": "23:58",
                "description": (
                    "Forensic sweep of Sound Booth B recovered a single silver tear-drop "
                    "sequin wedged under the tape vault hinge—identical to the trim on "
                    "Claire Moreau's stage gown."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["claire"],
            },
            {
                "id": "clue-02",
                "code": "CLUE-02",
                "title": "Basement Power Spike Log",
                "category": "Digital",
                "timestamp": "23:38",
                "description": (
                    "Automatic circuit log shows Basement Breaker Panel C tripped and was "
                    "manually reset at 23:38 and 23:44—requiring a technician on-site in "
                    "the basement."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["marcus"],
            },
            {
                "id": "clue-03",
                "code": "CLUE-03",
                "title": "Wet Crimson Paint Smudge",
                "category": "Physical",
                "timestamp": "23:45",
                "description": (
                    "A fresh smear of crimson backstage railing paint (applied at 22:30) "
                    "was found on the back-corridor door handle leading to Sound Booth B, "
                    "along with faint jasmine perfume."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["claire"],
            },
            {
                "id": "clue-04",
                "code": "CLUE-04",
                "title": "Alley Payphone Receipt",
                "category": "Digital",
                "timestamp": "23:33",
                "description": (
                    "Coin-box log from the alley payphone records an outgoing 6-minute "
                    "call to a Manhattan brokerage line starting at 23:33."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["julian"],
            },
            {
                "id": "clue-05",
                "code": "CLUE-05",
                "title": "Eddie's Back-Corridor Observation",
                "category": "Testimonial",
                "timestamp": "23:40",
                "description": (
                    "Witness statement: While stepping back from the ice alley at 23:40, "
                    "Eddie heard brisk high-heeled footsteps heading down the back "
                    "corridor toward Sound Booth B—NOT toward Dressing Room 2."
                ),
                "unlockedByDefault": False,
                "linkedSuspectIds": ["claire", "eddie"],
            },
            {
                "id": "clue-06",
                "code": "CLUE-06",
                "title": "Spare Key Missing from Desk",
                "category": "Physical",
                "timestamp": "23:05",
                "description": (
                    "Manager's log notes the spare brass key for Sound Booth B vanished "
                    "from the green-room desk shortly after 23:00, right when Claire "
                    "stopped by to ask about stage lighting."
                ),
                "unlockedByDefault": False,
                "linkedSuspectIds": ["claire"],
            },
        ],
        "timeline": [
            {"time": "23:05", "event": "Claire visits manager's green-room desk; spare booth key goes missing afterward.", "sourceCode": "CLUE-06"},
            {"time": "23:15", "event": "Marcus locks Sound Booth B after soundcheck.", "sourceCode": "CLUE-01"},
            {"time": "23:33", "event": "Alley payphone places a 6-minute Manhattan call.", "sourceCode": "CLUE-04"},
            {"time": "23:38", "event": "Basement breaker manually reset twice (23:38 & 23:44).", "sourceCode": "CLUE-02"},
            {"time": "23:42", "event": "1958 Gold Master Tape stolen from Sound Booth B.", "sourceCode": "CLUE-01"},
        ],
        "solution": {
            "culpritId": "claire",
            "culpritName": "Claire Moreau",
            "motive": "Crushing gambling debts drove her to steal the priceless master tape for black-market sale.",
            "howItHappened": (
                "Claire lifted the spare booth key around 23:05, slipped out of Dressing "
                "Room 2 at 23:36 while the band played loudly, entered Sound Booth B via "
                "the freshly painted back corridor, snagged a sequin on the vault hinge, "
                "and returned before the 23:50 curtain call."
            ),
            "keyContradiction": (
                "Claire claimed she stayed inside Dressing Room 2 from 23:10 to 23:50 and "
                "never entered the back corridor, yet CLUE-01 (silver gown sequin inside "
                "Sound Booth B) and CLUE-03 (jasmine perfume + wet crimson corridor paint) "
                "prove she was inside the booth."
            ),
            "winningClueCodes": ["CLUE-01", "CLUE-03", "CLUE-05", "CLUE-06"],
        },
    },
    {
        "id": "case-lgu-001",
        "title": "Case LGU-001: The Vanishing Trophy",
        "subtitle": "GDG Campus Mystery · Lab 3 Lockdown Breach",
        "genre": "Campus Investigation",
        "difficulty": "Quick Demo",
        "location": "Lahore Garrison University · Lab 3",
        "incidentTime": "21:15",
        "summary": (
            "The Antigravity Buildathon Champion Trophy was locked inside Lab 3 at "
            "17:31. By morning, the display pedestal was empty. Four people are on the "
            "shortlist, two card swipes hit the door overnight, and one suspect's story "
            "does not hold water. Interrogate all four, cite the swipe logs, and crack the case."
        ),
        "suspects": [
            {
                "id": "bilal",
                "name": "Bilal",
                "role": "Runner-Up Team Lead",
                "avatarInitials": "BI",
                "accentColor": "#f59e0b",
                "alibiClaim": (
                    "Yeah I joked in the group chat about 'liberating' the trophy, "
                    "but I left campus with my teammates at 18:10 and never swiped near Lab 3."
                ),
                "personality": "Competitive, sarcastic, defensive about his joke, speaks fast.",
                "nervousTell": "Pulls up his phone chat history to prove it was a meme.",
                "secretTruth": (
                    "Bilal really did leave at 18:10—the gate exit log and ride-share receipt "
                    "back him up. His joke was just trash talk."
                ),
                "isCulprit": False,
            },
            {
                "id": "sana",
                "name": "Sana",
                "role": "Student Lab Assistant",
                "avatarInitials": "SA",
                "accentColor": "#10b981",
                "alibiClaim": (
                    "I swiped into Lab 3 at 21:15 for two minutes ONLY to grab my forgotten "
                    "charger. The trophy case was already empty—wait, or covered—I rushed out."
                ),
                "personality": "Careful, anxious about losing her lab job, detail-oriented.",
                "nervousTell": "Clutches her lanyard and checks her watch.",
                "secretTruth": (
                    "Sana truly entered at 21:15 to grab her charger (her card swipe is "
                    "logged at 21:15–21:17, and campus CCTV shows her carrying only a phone "
                    "cable, no heavy trophy box). She actually noticed the pedestal cloth "
                    "was crooked at 21:15."
                ),
                "isCulprit": False,
            },
            {
                "id": "hamza",
                "name": "Hamza",
                "role": "Event Volunteer",
                "avatarInitials": "HA",
                "accentColor": "#ef4444",
                "alibiClaim": (
                    "I wrapped up setup and went straight home by 18:30. I didn't swipe "
                    "into Lab 3 at all that evening—someone must have cloned my badge!"
                ),
                "personality": "Overly calm at first, quick to blame 'system glitches', sweats under specifics.",
                "nervousTell": "Avoids looking at the door-access printout and shifts weight.",
                "secretTruth": (
                    "Hamza IS the culprit. His badge swiped into Lab 3 at 19:42, AND CCTV at "
                    "the East Stairwell shows him carrying a large cardboard equipment box at "
                    "19:48—proving his badge wasn't cloned and he had NOT gone home at 18:30."
                ),
                "isCulprit": True,
            },
            {
                "id": "zara",
                "name": "Zara",
                "role": "Event Photographer",
                "avatarInitials": "ZA",
                "accentColor": "#a855f7",
                "alibiClaim": (
                    "I asked to borrow the trophy for a night promo shoot, got told no, "
                    "so I packed my tripod and took a cab home at 19:00."
                ),
                "personality": "Creative, blunt, annoyed at being suspected just for asking.",
                "nervousTell": "Taps her camera lens cap rhythmically.",
                "secretTruth": (
                    "Zara is innocent. Her cab receipt and photo timestamps confirm she left "
                    "at 19:00 and never swiped into Lab 3 after 17:31."
                ),
                "isCulprit": False,
            },
        ],
        "clues": [
            {
                "id": "lgu-01",
                "code": "CLUE-01",
                "title": "Lab 3 Badge Access Log",
                "category": "Digital",
                "timestamp": "19:42",
                "description": (
                    "Electronic door log shows exactly two post-lockup entries into Lab 3: "
                    "Hamza's ID at 19:42 (duration 6 mins) and Sana's ID at 21:15 (duration 2 mins)."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["hamza", "sana"],
            },
            {
                "id": "lgu-02",
                "code": "CLUE-02",
                "title": "East Stairwell CCTV Frame",
                "category": "Digital",
                "timestamp": "19:48",
                "description": (
                    "Low-light stairwell camera captured a volunteer jacket matching Hamza's "
                    "hoodie carrying a trophy-sized cardboard box out at 19:48."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["hamza"],
            },
            {
                "id": "lgu-03",
                "code": "CLUE-03",
                "title": "Group Chat Screenshot",
                "category": "Testimonial",
                "timestamp": "18:05",
                "description": (
                    "Bilal joked 'someone liberate that trophy lol' at 18:05, followed by "
                    "his ride-share dropoff timestamp at home at 18:34."
                ),
                "unlockedByDefault": True,
                "linkedSuspectIds": ["bilal"],
            },
            {
                "id": "lgu-04",
                "code": "CLUE-04",
                "title": "Sana's Hallway Footage",
                "category": "Digital",
                "timestamp": "21:17",
                "description": (
                    "Hallway camera confirms Sana exited Lab 3 empty-handed except for a "
                    "white USB-C charger at 21:17, locking the door behind her."
                ),
                "unlockedByDefault": False,
                "linkedSuspectIds": ["sana"],
            },
        ],
        "timeline": [
            {"time": "17:31", "event": "Trophy locked inside Lab 3.", "sourceCode": "CLUE-01"},
            {"time": "18:34", "event": "Bilal's ride-share arrives at his home.", "sourceCode": "CLUE-03"},
            {"time": "19:42", "event": "Hamza's badge unlocks Lab 3 for 6 minutes.", "sourceCode": "CLUE-01"},
            {"time": "19:48", "event": "East Stairwell CCTV shows figure in volunteer hoodie with box.", "sourceCode": "CLUE-02"},
            {"time": "21:15", "event": "Sana swipes in for 2 minutes to retrieve her charger.", "sourceCode": "CLUE-01"},
        ],
        "solution": {
            "culpritId": "hamza",
            "culpritName": "Hamza",
            "motive": "Wanted to hold the trophy as a prank/ransom until the closing ceremony.",
            "howItHappened": (
                "Hamza lied about going home at 18:30. He used his volunteer badge to enter "
                "Lab 3 at 19:42, boxed the trophy, and exited via the East Stairwell at 19:48."
            ),
            "keyContradiction": (
                "Hamza claimed he went home by 18:30 and his badge must have been cloned, "
                "but CLUE-01 (19:42 badge entry) paired with CLUE-02 (19:48 East Stairwell "
                "CCTV of him carrying a box) directly falsifies his alibi."
            ),
            "winningClueCodes": ["CLUE-01", "CLUE-02"],
        },
    },
]


def sanitize_case(case: dict) -> dict:
    """Return a player-safe copy of a case without hidden culprit secrets."""
    safe = deepcopy(case)
    safe.pop("solution", None)
    for suspect in safe.get("suspects", []):
        suspect.pop("secretTruth", None)
        suspect.pop("isCulprit", None)
    return safe
