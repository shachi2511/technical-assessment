# Worklog

Running record of findings, fixes and decisions. Source for HANDOFF.md.

## Assessment A - takeoff (per-wall height)

### Findings list (from initial review)

Ordered by how much damage each does to quantities someone orders from. Status is "suspected" (found by reading code) unless stated.

1. **A wall set to 0 ft is priced at its condition's height.** `wallHeightFt` in `pricing.js` ignores `height_source` and treats 0 as "no height". Everything that prices a wall inherits this: the line-by-line breakdown, a condition height change, moving a wall to another condition, and recalibration. `clearWallHeight` has the same cause: it stores "no height" as `height_ft: 0`, so "no height of its own" and "a height of zero" cannot be told apart. Fix both together. **Fixed** (see Finding 1 below).
2. **Save and reload loses where a wall's height came from.** `height_source` is missing from the list of shape fields that are saved (`SHAPE_KEYS` in `document.js`). **Made worse by the Finding 1 fix; confirmed.** A 12 ft wall reloads as a wall that follows its condition, so the next condition change re-prices it (see Finding 1, Regressions checked).
3. **Recalibrating through the agent gets floor areas wrong.** The quick path in `repriceSheet` (`recalibrate.js`) multiplies area by the scale ratio when it should multiply by the ratio squared. The agent's `set_sheet_scale` always takes this path once a sheet has a scale. The same path also scales a run's vertical legs (the fixed rise and drop a run can carry), which do not change with scale. Confirmed.
   - **How confirmed:** throwaway script, sheet recalibrated from 0.1 to 0.2 ft/px. Floor 20 x 10 ft: before 200 SF, got 400 SF, should be 800 SF. Run of 40 LF plan + 10 ft legs: before 50 LF, got 100 LF, should be 90 LF; `plan_lf` got 40, should be 80. The script was throwaway; this finding gets a permanent test when it is fixed.
4. **A scale read from an imported file's "1:R" header is twice the real scale.** `scaleFromRatio` in `scale.js` divides by points per inch where it should divide by pixels per inch. Areas come out 4x. Confirmed.
   - **How confirmed:** throwaway script. `scaleFromRatio(50)` got 0.05787 ft/px; should be 0.02894 ft/px (the "1:50" list entry); ratio exactly 2. Read back as "1:100". A 100 x 100 px room got 33.49 SF, should be 8.37 SF. The script was throwaway; this finding gets a permanent test when it is fixed.
5. **Deleting a cut-out after a recalibration puts back the old-scale area.** A cut-out is a deduct merged into its parent floor area. It keeps a frozen copy of the parent's pre-cut numbers, and `repriceSheet` copies that snapshot without repricing it. Confirmed.
   - **How confirmed:** throwaway script, full re-measure path (so Finding 3 is not involved). Parent before the cut at 0.1 ft/px: 400 SF. Recalibrated to 0.2 ft/px, then the cut-out deleted: got 400 SF, should be 1600 SF. The script was throwaway; this finding gets a permanent test when it is fixed.
6. **A real 0 SF wall is repriced every time the project loads.** `needsMetrics` in `pricing.js` treats a wall with 0 area as never priced, so `healDocument` reprices it. Combined with Finding 1, it comes back at the condition's height. Suspected.
7. **Copy, paste and duplicate drop a 0 ft wall height.** `copyShape` and `pasteShapes` in `editing.js` copy `height_ft` only when it is nonzero, and never copy `height_source`. **Made worse by the Finding 1 fix; confirmed.** A duplicated 12 ft wall now prices at the condition's 9 ft (see Finding 1, Regressions checked).
8. **Reports quote a different height from the one the area used.** The CSV wall schedule and the agent's `list_measurements` always show the condition's height. `measurementBreakdown` and `describeShape` each use their own fallback rule. None of them say whether the height came from the condition or the wall. Suspected.
9. **The agent cannot set a wall to 0 ft.** `set_measurement_height` in `api.js` rejects 0. `commit_measurement` turns `height_ft: null` into an override. The metres-to-feet conversion is copied inline when it should use `units.js`. Suspected.
10. **Older projects: what a wall with no `height_source` means is undecided.** The interpretation must keep every stored quantity unchanged on load. Needs a decision.
11. **The roll-up's `multiplier || 1` would bill a 0 multiplier at x1.** It is safe only if the load-time repair always runs first. Check only.

### Finding 1: A wall set to 0 ft was priced at its condition's height
- **Behaviour:** A 30 LF wall set to 0 ft showed 270 SF (30 LF x the condition's 9 ft); it should show 0 SF. Raising the condition to 14 ft took that wall to 420 SF. Clearing a wall's height left `height_ft: 0` on it, which looks the same as a stated 0 ft wall.
- **How found:** Reading code. `wallHeightFt` in `pricing.js` chose the height by whether `height_ft` was a nonzero number, and never read `height_source` (the field that says whether the wall has its own height).
- **How confirmed:** `test/wall-height.test.js`. Before the fix, 4 of 5 tests failed: 0 ft override priced at 270 SF (should be 0); a wall on its condition with a leftover `height_ft: 12` priced at 360 SF (should be 270); clearing left `height_ft: 0`; a condition change took a 0 ft override to 420 SF (should be 0). After the fix all 5 pass.
- **Root cause:** The code assumed "no height of its own" could be spelled as 0. Once 0 became a real height an estimator can state, the two states collided. The one function that decides the height fell back on 0 as if it were missing.
- **Fix:** `pricing.js` `wallHeightFt`: `height_source: "override"` uses `height_ft` exactly, 0 included; anything else uses the condition's height. Every wall price goes through this function, so condition changes, reassigning a wall and recalibrating all follow it without their own change. `editing.js` `clearWallHeight`: removes `height_ft` instead of writing 0, so a cleared wall cannot be read as a 0 ft wall.
- **Alternatives considered:** (a) Keep the old rule and only stop 0 falling through. Rejected: a wall on its condition carrying a stale `height_ft` would still be priced at it. (b) Clear by writing `height_ft: null`. It would work, but leaves a key with no meaning; removing it keeps saved files smaller and matches "omit when empty" in `document.js`. (c) Treat a record with `height_ft` but no `height_source` as an override, to protect copies and reloads. Rejected for now: it conflicts with the rule the human set, and it is the Finding 10 decision.
- **Tests added:** `test/wall-height.test.js`: a 0 ft override gives 0 SF and keeps its 30 LF length; a nonzero override ignores the condition; a wall with no override, or with a leftover `height_ft`, follows the condition; clearing a 0 ft override returns the wall to 270 SF and leaves no `height_ft`; a condition change to 14 ft re-prices a following wall to 420 SF and leaves a 0 ft wall at 0 SF and a 12 ft wall at 360 SF.
- **Regressions checked:** Full suite: 103 of 103 pass, including all 98 tests that existed before. The demo project has no wall height fields, so its numbers do not move. Reassigning a 12 ft wall to a 14 ft condition stays at 360 SF (checked by script). **Two regressions found, not fixed in this change** (one finding per change): (1) duplicating a 12 ft wall now gives 270 SF; before, it gave 360 SF only by accident, because `height_source` is never copied (Finding 7). (2) Saving and reloading a 12 ft wall loses `height_source`; the area stays 360 SF until something re-prices it, then a condition change to 10 ft gives 300 SF (Finding 2). Both checked by throwaway script. Both must be fixed before this ships.
- **Shares a cause with:** Findings 2, 6, 7, 8, 9 (0 treated as absence, or `height_source` not carried).
- **Commit:** (human fills in)

## Assessment B - cad (preview session)

### Findings list (from initial review)

## Decisions

- **Assessment A, wall height rule (decided by the human).** `height_source: "override"` means use `height_ft` exactly, 0 included. Anything else, including no `height_source`, means use the condition's height. Alternative: treat any `height_ft` as an override (the old behaviour), which cannot tell a cleared wall from a 0 ft wall.
- **Assessment A, how a wall is cleared.** `clearWallHeight` removes `height_ft`. Alternative: write `null`. Both are distinguishable from 0; removing matches the saved file's "omit when empty" rule.

## AI suggestions rejected

## Unresolved

- **Assessment A: wall overrides are lost on copy and on save/reload** (Findings 7 and 2, made worse by the Finding 1 fix). A duplicated 12 ft wall prices at 270 SF instead of 360 SF. A reloaded 12 ft wall re-prices to the condition's height on the next condition change. Known from throwaway scripts. Next step: fix Finding 2, then Finding 7. Estimate: 30-45 min together.
