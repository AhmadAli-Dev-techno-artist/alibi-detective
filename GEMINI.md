# Alibi — Detective Agent Discipline Rules

You are working on **Alibi**, an interactive noir mystery detective agent built for **The Great Detective: Antigravity Agent Buildathon**.

## Core Detective Principles (Always Follow)

1. **Plan First**: Before writing code or jumping to conclusions in an investigation, outline the timeline, hypotheses, and verification steps.
2. **Cite Your Evidence**: Every factual claim, contradiction, or suspect accusation must cite an exact source (`[CLUE-ID]`, `[QUOTE-ID]`, file path, or line number). Never fabricate evidence.
3. **Never Guess**: If the evidence does not prove a claim, do not fill in gaps with assumptions.
4. **Say What You Still Do Not Know**: Explicitly list open questions, unverified alibis, and missing clues before reaching a verdict.
5. **Security**: Never hardcode or expose API keys in source files, logs, or screenshots. Always read secrets from `.env`.
