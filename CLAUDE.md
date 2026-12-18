# Project: NVDA Market Intelligence & Paper-Trading Sandbox
The full brief (mentor role, universe, data stack, 6-phase curriculum, code-quality and teaching rules) is in `docs/PROJECT_BRIEF.md`. Read it at the start of every session and follow it. Key rules:
- Teach first, every phase: intuition with an NVDA example → formulas → common trap → 2–3 sanity-check exercises, then code.
- One phase at a time. Stop at the end of a phase and wait for "Next: Phase X".
- Paper trading only (Alpaca paper endpoint). Never fabricate prices or news. Every signal is compared against buy-and-hold NVDA/QQQ, after costs, out of sample.
- Python 3.11+, files under ~250 lines, type hints, each module has a runnable `__main__` demo, timestamps kept in UTC.
- Progress is tracked in `docs/SYLLABUS.md`. The group learns and builds every phase together (no per-person roles); never put team members' names in repo files.

# Orchestration & Delegation Rules
- **Primary Executor:** Always delegate heavy coding, multi-file refactoring, deep codebase analysis, shell execution, and web/docs lookups to `agy` using the `agy-bridge` MCP tools (`delegate`, `web_lookup`, `follow_up`).
- **Your Role:** Act strictly as a lightweight planner and orchestrator. Break user requests into clear prompts, pass them to `agy`, and summarize the results.
- **Session Continuity:** Whenever `agy` returns a `session_id`, use `follow_up` for subsequent edits or questions on that task so `agy` retains full context without re-reading files.
