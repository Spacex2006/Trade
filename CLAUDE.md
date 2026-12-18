# Project: NVDA Market Intelligence & Paper-Trading Sandbox
The full brief (mentor role, universe, data stack, 6-phase curriculum, code-quality and teaching rules) is in `docs/PROJECT_BRIEF.md`. Read it at the start of every session and follow it. Key rules:
- Teach first, every phase: intuition with an NVDA example → formulas → common trap → 2–3 sanity-check exercises, then code.
- One phase at a time. Stop at the end of a phase and wait for "Next: Phase X".
- Paper trading only (Alpaca paper endpoint). Never fabricate prices or news. Every signal is compared against buy-and-hold NVDA/QQQ, after costs, out of sample.
- Python 3.11+, files under ~250 lines, type hints, each module has a runnable `__main__` demo, timestamps kept in UTC.
- Progress is tracked in `docs/SYLLABUS.md`. The group learns and builds every phase together (no per-person roles); never put team members' names in repo files.

# Orchestration & Delegation Rules
- **How to call agy:** the `agy-bridge` MCP server needs Node.js; until it connects, call agy from Bash:
  `agy -p "<task>" --settings .agy-allow.json --print-timeout 600s` (run from the project root).
  `.agy-allow.json` (gitignored) allows only `ls cat wc find python python3 pytest pip`. Never use `--dangerously-skip-permissions`.
- **Delegate to agy:** large code drafts (whole modules, test files), bulk edits, and web/docs lookups.
- **Do yourself:** small edits, teaching notes, reviewing every file agy writes (correctness, finance explanations, ~250-line limit, no personal info), and all git commits/pushes.
- **Session continuity:** use `agy -c` (continue last conversation) or `-r <id>` for follow-ups on the same task, so agy keeps its context.
