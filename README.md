# ALIBI — AI Detective Agent

Built for **The Great Detective: Antigravity Agent Buildathon** (GDG on Campus · Lahore Garrison University).

> *"I'm building **Alibi**—an interactive noir mystery detective agent where you interrogate suspects, track clues, and catch contradictions in their timelines to crack the case."*

## Features

- **In-Character AI Interrogations (Gemini `gemini-flash-latest`)**: Question 4 unique suspects, attach physical/digital clues, watch their demeanor shift (`Guarded` -> `Rattled` -> `Cornered`), and uncover hidden leads.
- **Call Out a Lie!**: Confront any suspect by pairing their alibi claim against an unlocked clue to expose contradictions on the Evidence Board.
- **AI Detective Partner Discipline**: Follows [GEMINI.md](GEMINI.md) and the `/crack-case` skill (`.agents/skills/crack-case/SKILL.md`) — plans first, cites exact `[CLUE-XX]` IDs, never guesses, and explicitly lists **What We Still Do Not Know**.
- **Procedural AI Case Generator**: Click **+ Generate AI Case** to have Gemini invent a brand-new 4-suspect mystery with secret truths, clues, and a solvable contradiction.
- **Starter Cases Included**:
  1. *Midnight at the Velvet Sax* (Classic Noir)
  2. *Case LGU-001: The Vanishing Trophy* (Buildathon Campus Mystery)

## How to Run

1. Make sure `.env` contains your `GEMINI_API_KEY` (already configured).
2. Start the server:
   ```powershell
   python server.py
   ```
3. Open **http://127.0.0.1:8080** in your browser.
