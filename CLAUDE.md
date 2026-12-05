# Working rules for this assessment

This folder holds two assessments: `takeoff/` (Assessment A, JavaScript, run `npm test`
inside `takeoff/`) and `cad/` (Assessment B, Python, run `python3 run_tests.py` inside `cad/`).
The brief is `task-specification.md`. The final write-up follows `HANDOFF_TEMPLATE.md`.

## Process rules
- One finding at a time. Never fix several findings in one change.
- Before fixing, write a failing test that states the SPEC requirement (what the code is
  FOR), not what the code currently does. Run it and show it fails.
- Make the smallest correct fix. Then run the full suite for that assessment.
- Never edit or delete an existing test to make it pass without saying so explicitly and
  explaining why.
- Treat zero as a real value everywhere. Never let 0 fall back to a default.
- Do not run git commands; the human commits. One exception: after the human says they
  have committed, run `git log -1 --format=%h` (read-only) to fill in WORKLOG.md Commit
  lines. Never run `git add`, `git commit` or any other git command.
- When a decision is the human's to make (ambiguous spec), present 2-3 options with
  tradeoffs and wait.

## Logging (mandatory, after every fix)
After each finding is fixed and tests pass, append an entry to WORKLOG.md under the right
assessment heading:

### Finding <N>: <one-line title>
- **Behaviour:** what was wrong, as a user-visible effect with real numbers
- **How found:** reading code / spec comparison / experiment / failing test
- **How confirmed:** the failing test name + what it showed before and after the fix
- **Root cause:** the assumption that stopped holding (not "variable was wrong")
- **Fix:** what changed, which files, and why each file had to change
- **Alternatives considered:** what else could have been done and why not
- **Tests added:** test names and the contract each pins down
- **Regressions checked:** what could have broken and how it was cleared
- **Shares a cause with:** other finding numbers, if any
- **Commit:** (human fills in)

Also keep these sections of WORKLOG.md up to date:
- "Decisions": where the spec was ambiguous, what was chosen, and the alternative.
- "AI suggestions rejected": anything you proposed that the human rejected or changed.
- "Unresolved": what is still wrong, how we know, the next step, a time estimate.

## Writing style (WORKLOG.md and HANDOFF.md)
Audience: an engineer joining the team, or a technical manager. Semi-technical: they know
what a test, a function and a saved file are, but have not read this code.

- Lead with the effect a user would see, then the technical cause.
  Good: "A wall set to zero height was priced at the full room height (9 ft)."
  Bad: "wallHeightFt used || so falsy values fell through."
- One idea per sentence. Short sentences. No filler ("it is worth noting", "robust",
  "comprehensive", "seamless").
- Use real numbers from tests: "20 LF x 0 ft showed 180 SF; now shows 0 SF."
- Name code only when it helps the reader find it: file name plus function, in backticks.
- Explain a technical term the first time it appears, in a few words.
- Say each fact once; refer back elsewhere ("see Finding 3").
- Each finding entry: 4-6 lines in HANDOFF.md. Each section: as short as the content allows.
- Never claim something is fixed or tested unless a test or a check backs it.
- Say "not done" or "not checked" plainly wherever that is the truth.
