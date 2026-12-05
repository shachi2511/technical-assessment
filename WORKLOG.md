# Worklog

Running record of findings, fixes and decisions. Source for HANDOFF.md.

## Assessment A - takeoff (per-wall height)

### Findings list (from initial review)

Ordered by how much damage each does to quantities someone orders from. Status is "suspected" (found by reading code) unless stated.

1. **A wall set to 0 ft is priced at its condition's height.** `wallHeightFt` in `pricing.js` ignores `height_source` and treats 0 as "no height". Everything that prices a wall inherits this: the line-by-line breakdown, a condition height change, moving a wall to another condition, and recalibration. `clearWallHeight` has the same cause: it stores "no height" as `height_ft: 0`, so "no height of its own" and "a height of zero" cannot be told apart. Fix both together. Suspected.
2. **Save and reload loses where a wall's height came from.** `height_source` is missing from the list of shape fields that are saved (`SHAPE_KEYS` in `document.js`). Suspected.
3. **Recalibrating through the agent gets floor areas wrong.** The quick path in `repriceSheet` (`recalibrate.js`) multiplies area by the scale ratio when it should multiply by the ratio squared. The agent's `set_sheet_scale` always takes this path once a sheet has a scale. Confirmed by throwaway script: going from 0.1 to 0.2 ft/px, a 200 SF floor showed 400 SF; correct is 800 SF. The same path also scales a run's fixed vertical legs: a 40 LF run with 10 ft of legs showed 100 LF; correct is 90 LF. Its `plan_lf` stayed at 40 when it should be 80.
4. **A scale read from an imported file's "1:R" header is twice the real scale.** `scaleFromRatio` in `scale.js` divides by points per inch where it should divide by pixels per inch. Confirmed by throwaway script: imported "1:50" gave 0.05787 ft/px; picking "1:50" from the list gives 0.02894. The import is identified as "1:100". The same room measures 33.49 SF via the import and 8.37 SF via the list, 4x in area.
5. **Deleting a cut-out after a recalibration puts back the old-scale area.** A cut-out is a deduct merged into its parent floor area. It keeps a frozen copy of the parent's pre-cut numbers, and `repriceSheet` copies that snapshot without repricing it. Confirmed by throwaway script: a parent area was 400 SF at 0.1 ft/px and should be 1600 SF at 0.2. After recalibrating and deleting the cut-out, it showed 400 SF.
6. **A real 0 SF wall is repriced every time the project loads.** `needsMetrics` in `pricing.js` treats a wall with 0 area as never priced, so `healDocument` reprices it. Combined with Finding 1, it comes back at the condition's height. Suspected.
7. **Copy, paste and duplicate drop a 0 ft wall height.** `copyShape` and `pasteShapes` in `editing.js` copy `height_ft` only when it is nonzero, and never copy `height_source`. Suspected.
8. **Reports quote a different height from the one the area used.** The CSV wall schedule and the agent's `list_measurements` always show the condition's height. `measurementBreakdown` and `describeShape` each use their own fallback rule. None of them say whether the height came from the condition or the wall. Suspected.
9. **The agent cannot set a wall to 0 ft.** `set_measurement_height` in `api.js` rejects 0. `commit_measurement` turns `height_ft: null` into an override. The metres-to-feet conversion is copied inline when it should use `units.js`. Suspected.
10. **Older projects: what a wall with no `height_source` means is undecided.** The interpretation must keep every stored quantity unchanged on load. Needs a decision.
11. **The roll-up's `multiplier || 1` would bill a 0 multiplier at x1.** It is safe only if the load-time repair always runs first. Check only.

## Assessment B - cad (preview session)

### Findings list (from initial review)

## Decisions

## AI suggestions rejected

## Unresolved
