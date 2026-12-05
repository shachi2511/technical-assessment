# Worklog

Running record of findings, fixes and decisions. Source for HANDOFF.md.

## Assessment A - takeoff (per-wall height)

**Assessment A status: paused.** Fixed: Findings 1-10 (each with tests; suite 143 of 143). Left: Finding 11 (multiplier check), Finding 12 (a null measurement stops a file loading), `commit_measurement` height validation, a load note for own-height walls with a stale stored area, metric units in the canvas readout, and projects saved with a doubled imported scale (left as is by decision). Details under Unresolved.

### Findings list (from initial review)

Ordered by how much damage each does to quantities someone orders from. Status is "suspected" (found by reading code) unless stated.

1. **A wall set to 0 ft is priced at its condition's height.** `wallHeightFt` in `pricing.js` ignores `height_source` and treats 0 as "no height". Everything that prices a wall inherits this: the line-by-line breakdown, a condition height change, moving a wall to another condition, and recalibration. `clearWallHeight` has the same cause: it stores "no height" as `height_ft: 0`, so "no height of its own" and "a height of zero" cannot be told apart. Fix both together. **Fixed** (see Finding 1 below).
2. **Save and reload loses where a wall's height came from.** `height_source` is missing from the list of shape fields that are saved (`SHAPE_KEYS` in `document.js`). **Fixed** (see Finding 2 below).
3. **Recalibrating through the agent gets floor areas wrong.** The quick path in `repriceSheet` (`recalibrate.js`) multiplies area by the scale ratio when it should multiply by the ratio squared. The agent's `set_sheet_scale` always takes this path once a sheet has a scale. The same path also scales a run's vertical legs (the fixed rise and drop a run can carry), which do not change with scale. Confirmed. **Fixed** (see Finding 3 below).
   - **How confirmed:** throwaway script, sheet recalibrated from 0.1 to 0.2 ft/px. Floor 20 x 10 ft: before 200 SF, got 400 SF, should be 800 SF. Run of 40 LF plan + 10 ft legs: before 50 LF, got 100 LF, should be 90 LF; `plan_lf` got 40, should be 80. The script was throwaway; this finding gets a permanent test when it is fixed.
4. **A scale read from an imported file's "1:R" header is twice the real scale.** `scaleFromRatio` in `scale.js` divides by points per inch where it should divide by pixels per inch. Areas come out 4x. Confirmed. **Fixed** (see Finding 4 below).
   - **How confirmed:** throwaway script. `scaleFromRatio(50)` got 0.05787 ft/px; should be 0.02894 ft/px (the "1:50" list entry); ratio exactly 2. Read back as "1:100". A 100 x 100 px room got 33.49 SF, should be 8.37 SF. The script was throwaway; this finding gets a permanent test when it is fixed.
5. **Deleting a cut-out after a recalibration puts back the old-scale area.** A cut-out is a deduct merged into its parent floor area. It keeps a frozen copy of the parent's pre-cut numbers, and `repriceSheet` copies that snapshot without repricing it. Confirmed. **Fixed** (see Finding 5 below).
   - **How confirmed:** throwaway script, full re-measure path (so Finding 3 is not involved). Parent before the cut at 0.1 ft/px: 400 SF. Recalibrated to 0.2 ft/px, then the cut-out deleted: got 400 SF, should be 1600 SF. The script was throwaway; this finding gets a permanent test when it is fixed.
6. **A real 0 SF wall is repriced every time the project loads.** `needsMetrics` in `pricing.js` treats a wall with 0 area as never priced, so `healDocument` reprices it. Combined with Finding 1, it comes back at the condition's height. **Fixed** (see Finding 6 below).
7. **Copy, paste and duplicate drop a 0 ft wall height.** `copyShape` and `pasteShapes` in `editing.js` copy `height_ft` only when it is nonzero, and never copy `height_source`. **Made worse by the Finding 1 fix; confirmed.** A duplicated 12 ft wall now prices at the condition's 9 ft (see Finding 1, Regressions checked). **Fixed** (see Finding 7 below).
8. **Reports quote a different height from the one the area used.** The CSV wall schedule and the agent's `list_measurements` always show the condition's height. `measurementBreakdown` and `describeShape` each use their own fallback rule. None of them say whether the height came from the condition or the wall. **Fixed** (see Finding 8 below).
9. **The agent cannot set a wall to 0 ft.** `set_measurement_height` in `api.js` rejects 0. `commit_measurement` turns `height_ft: null` into an override. The metres-to-feet conversion is copied inline when it should use `units.js`. **Fixed** (see Finding 9 below).
10. **Older projects: what a wall with no `height_source` means is undecided.** The interpretation must keep every stored quantity unchanged on load. **Fixed** with Option 1 (see Finding 10 below and Decisions).
11. **The roll-up's `multiplier || 1` would bill a 0 multiplier at x1.** It is safe only if the load-time repair always runs first. Check only.
12. **A file with an empty (`null`) entry in its list of measurements cannot be opened.** Loading throws an error instead of dropping that entry with a note. Found while working on Finding 10; confirmed by throwaway script. Not related to wall height.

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
- **Commit:** 581c7cf

### Finding 2: Save and reload lost where a wall's height came from
- **Behaviour:** A wall set to 12 ft reloaded without its "own height" marker (`height_source`). The next condition change, to 10 ft, re-priced it from 360 SF to 300 SF. A 0 ft wall was worse: the load step re-priced it at the condition's 9 ft. Three walls totalling 630 SF came back as 900 SF after two save/load cycles.
- **How found:** Reading code (`SHAPE_KEYS` in `document.js` lists the shape fields that are saved and loaded; `height_source` was not in it). Made worse by the Finding 1 fix and confirmed by script there.
- **How confirmed:** Three tests in `test/wall-height.test.js` failed before the fix: the reloaded 12 ft wall had no `height_source`; after reload and a condition change to 10 ft it showed 300 SF (should be 360); two reloads turned the 630 SF total into 900 SF. All three pass after the fix.
- **Root cause:** The list of saved fields was written before the feature and was not updated when `height_source` was added to the record. Saving and loading both use the same list, so the field was dropped in both directions.
- **Fix:** `document.js`: added `height_source` to `SHAPE_KEYS`. That one list controls both saving and loading. Fields that are absent are still omitted, so a file with no wall heights is written exactly as before.
- **Alternatives considered:** Work out the marker on load from whether `height_ft` is present. Rejected: it cannot tell a cleared wall that kept a stray `height_ft` from an override, and that guess is the Finding 10 decision.
- **Tests added:** `test/wall-height.test.js`: save then load keeps `height_source` and `height_ft` for a 12 ft wall, a 0 ft wall and a cleared wall, and their areas (360, 0 with 30 LF, 270 SF); after reload, a condition change to 10 ft moves only the cleared wall (to 300 SF); save, load, save, load gives the same report, the same saved file and the same per-wall numbers. All go through JSON text, as a real file does.
- **Regressions checked:** Full suite: 106 of 106 pass. The demo project (no wall height fields) loads with no shape gaining `height_source` (checked by script). **New side effect, not fixed:** the load-time shape check rejects an unknown `height_source`. It never ran before because the field was stripped first. A file with `"height_source": "OVERRIDE"` now drops that wall with a note "Dropped a measurement" (checked by script: 8 of 9 shapes loaded). Before, the wall loaded and the bad value was ignored. See Unresolved.
- **Shares a cause with:** Finding 1 (made it visible), Finding 6 (the load step re-pricing a 0 SF wall), Finding 10.
- **Commit:** 08800c7

### Finding 6: A wall priced at 0 SF was re-priced every time the project loaded
- **Behaviour:** Loading a project re-priced every wall stored at 0 SF, as if it had never been measured. Before Finding 2 was fixed, this turned a 0 ft wall into 270 SF on reload (see Finding 2). With Findings 1 and 2 fixed, re-pricing these walls happens to reproduce 0 SF. A 0 SF wall whose stored area disagrees with today's pricing rule would still move.
- **How found:** Reading code. `needsMetrics` in `pricing.js` decides which shapes the load step (`healDocument` in `document.js`) prices. For walls it asked "is the area zero or missing?" (`!c.area_sf`). For floors it already asked "is the area missing?".
- **How confirmed:** `test/wall-height.test.js`. Before the fix, "a wall priced at zero is not re-priced on load" and "a wall priced at zero keeps its numbers through a real load" failed: 2 walls re-priced, should be 0. After the fix both pass.
- **Root cause:** The heal was written when a wall's area could only be 0 if it had never been priced. A 0 ft wall and a 0 LF wall made 0 a real measured value, and the check still read it as "missing".
- **Fix:** `pricing.js` `needsMetrics`: a wall needs pricing only when it has no stored area at all (`area_sf == null`), the same rule floors already use. Only this file changed; the heal itself was correct once it was asked the right question.
- **Alternatives considered:** (a) Skip only walls marked as overrides. Rejected: a 0 LF wall and a wall following a 0 ft condition are also real zeros. (b) Check `perimeter_lf` as well. Not needed: no path stores a wall's length without its area.
- **Tests added:** `test/wall-height.test.js`: a 0 ft wall (30 LF, 0 SF) and a 0 LF wall are left exactly as stored by the heal; both keep their numbers through a real JSON load; a wall with no `computed`, or an empty one, is still priced on load (270 SF at 9 ft).
- **Regressions checked:** Full suite: 109 of 109 pass. A wall drawn before its sheet had a scale is stored as 0 SF / 0 LF and is no longer re-priced on load. This is safe: setting a sheet's scale re-prices everything on it (existing test "setting the scale on a fresh sheet prices the work already on it"), and the heal never priced shapes on an unscaled sheet anyway. Pinned after the commit by "a wall drawn before its sheet had a scale is not re-priced on load, and is priced once the scale is set" in `test/wall-height.test.js`: stored 0 SF / 0 LF, still 0 after load, 75 SF / 8.33 LF once the sheet is set to 1/4" = 1'-0" (passes; it guards the behaviour rather than reproducing a bug).
- **Shares a cause with:** Findings 1, 2 (0 treated as absence); Finding 10 (a stored area that disagrees with today's rule must not move on load).
- **Commit:** 60ab453

### Finding 10: Older files had no agreed reading for a wall's height
- **Behaviour:** Files saved by the half-built build lost the "own height" marker (`height_source`; see Finding 2). After Finding 1, a 12 ft wall from such a file loaded at 360 SF but followed its condition: changing the condition to 10 ft took it to 300 SF. A wall with `height_ft: 0` and no marker kept the stray 0, which reads as a 0 ft wall. A misspelled marker such as `"OVERRIDE"` dropped the whole wall on load. A wall whose stored area did not match its condition's height loaded silently and would move at the next re-price.
- **How found:** Spec comparison ("a project saved by an older build loads without its numbers moving"), Findings 1 and 2, and the side effect logged under Finding 2.
- **How confirmed:** `test/wall-height.test.js`. Before the fix, 4 tests failed: the 12 ft wall had no marker after load (should be "override"); the 0 ft wall kept `height_ft: 0`; the misspelled-marker wall was dropped (0 walls kept, should be 1); the stale-area wall raised no note (0 notes, should be 1). After the fix all pass. "Loading the demo project moves no number" and "(a) a wall with no height fields follows its condition" passed before and after; they guard the fix.
- **Root cause:** Three kinds of record were in circulation (pre-feature, half-built, current), and the loader treated them all as current. The half-built build priced any nonzero `height_ft` as the wall's own height and priced 0 at the condition's height. The marker that recorded that choice was then lost on save.
- **Fix:** `document.js`: a new `migrateWallHeight`, run on each wall in `parseTakeoffDocument` before the shape check. It reads each wall the way the build that wrote it priced it. A valid marker is kept. An unknown marker is read as absent, with a note. No marker and `height_ft` > 0 becomes "override". No marker and `height_ft` 0 or absent follows the condition, and a stray 0 is removed. Any wall that follows its condition and whose stored area differs from what the condition's height gives keeps its stored area, with a note naming the wall, the stored area and what it will re-price to. The pricing rule from Finding 1 is unchanged: the old reading is converted once, at load.
- **Alternatives considered:** Options 2 and 3 (see Decisions). Also: add `height_source: "condition"` to pre-feature walls on load. Rejected: it changes the saved file of a project nobody edited. Without it, the demo project re-saves identical (checked by script).
- **Tests added:** `test/wall-height.test.js`: the demo project loads with no note and every stored number unchanged; (a) no height fields follows the condition (270 SF, then 300 SF at 10 ft); (b) 12 ft with no marker loads as an override and stays 360 SF at 10 ft; (b) 0 ft with no marker follows the condition, loses the stray 0, 270 then 300 SF; a misspelled marker keeps the wall, raises one note naming the wall and the value, and reads as (b), staying at 360 SF; (c) a 30 LF wall stored at 300 SF on a 9 ft condition keeps 300 SF on load, raises a note naming the wall, 300 and 270, and follows the condition from the next re-price (360 SF at 12 ft).
- **Regressions checked:** Full suite: 116 of 116 pass. The demo project re-saves byte-identical (throwaway script). A null measurement in a file still makes loading throw, exactly as before; I removed a guard I had added for it, to keep this change to one finding (logged as Finding 12). The stale-area check applies to every wall that follows its condition, including current walls marked "condition"; such a wall should always match, so a note there points to real damage. Not checked: walls with their own height whose stored area differs from length x that height get no note (see Unresolved).
- **Shares a cause with:** Findings 1, 2, 6.
- **Commit:** 6cedf59

### Finding 7: Copy, paste and duplicate lost a wall's own height
- **Behaviour:** A 12 ft wall, copied and pasted onto a sheet at twice the scale, came out at 540 SF (60 LF x the condition's 9 ft); it should be 720 SF (60 LF x 12 ft). On the same sheet, a duplicated 12 ft wall priced at 270 SF instead of 360 SF (see Finding 1). A 0 ft wall lost its height on every copy.
- **How found:** Reading code (`copyShape` and `pasteShapes` in `editing.js` carried `height_ft` only when nonzero, and never `height_source`). Made worse by the Finding 1 fix and confirmed by script there.
- **How confirmed:** `test/wall-height.test.js`. Before the fix, 3 tests failed: the clipboard entry for a 12 ft wall and for a 0 ft wall had no `height_source`; the 12 ft wall pasted onto the 2x sheet priced at 540 SF (should be 720). After the fix all pass.
- **Root cause:** Copy was written when a wall's height lived only on its condition. The new fields were bolted on with a "nonzero means present" check, and the marker that now decides the price was never added.
- **Fix:** `editing.js`: one helper, `wallHeightFields`, used by both `copyShape` and `pasteShapes`. It carries `height_source` whenever present, and `height_ft` when the wall is marked as having its own height, 0 included. Both had to change: copy builds the clipboard entry and paste builds the new wall from it, and each picked fields with its own nonzero check. Length is still re-measured on paste, as before. Duplicate is copy then paste, so it needed no change.
- **Alternatives considered:** Copy `height_ft` whenever it is not null. Rejected: a wall marked "condition" may carry a leftover `height_ft` (allowed since Finding 1), and copying it spreads a number that means nothing. Carrying only what the marker says keeps the copy exactly as meaningful as the original.
- **Tests added:** `test/wall-height.test.js`: a 12 ft and a 0 ft wall keep `height_source` and `height_ft` through copy, paste on the same sheet, paste on another sheet and duplicate, and each copy's area is its length x its own height; a wall following its condition stays following after copy, paste and duplicate (30 LF re-flows to 300 SF at 10 ft); a 12 ft wall pasted onto a sheet at twice the scale measures 60 LF and 720 SF; reassigning a 12 ft and a 0 ft wall to a 14 ft condition keeps 360 SF and 0 SF. The following-wall and reassign tests passed before the fix; they guard it.
- **Regressions checked:** Full suite: 121 of 121 pass. Floors and other non-wall shapes gain no height fields on copy (existing copy tests pass). A wall held in memory with `height_ft` and no marker loses that `height_ft` on copy. It was already priced at its condition's height (Finding 1 rule), and a loaded file never holds such a wall (Finding 10), so no number moves.
- **Shares a cause with:** Findings 1, 2 (`height_source` not carried), 9 (0 treated as absent).
- **Commit:** f1607cf

### Finding 8: Reports quoted a different height from the one the area was priced at
- **Behaviour:** Three 30 LF walls on a 9 ft condition: one at its own 12 ft (360 SF), one at its own 0 ft (0 SF), one following the condition (270 SF). The CSV wall schedule showed "30, 9, 360" and "30, 9, 0". The agent's `list_measurements` gave `height_ft: 9` for all three. The line-by-line breakdown showed 9 ft beside 0 SF for the 0 ft wall. No surface said where a height came from. Now every surface shows 12 / 0 / 9 and "wall" / "wall" / "condition".
- **How found:** Reading code. Each surface had its own rule for a wall's height, and none of them used the rule that priced it (`wallHeightFt` in `pricing.js`).
- **How confirmed:** `test/wall-height.test.js`. Before the fix, 5 tests failed: the readout named no source; the breakdown had no source; the CSV gave the 12 ft wall 9; the API gave the 12 ft wall 9; the metric CSV gave the 12 ft wall 2.74 m, should be 3.66 m. A script captured the 0 ft wall before the fix: CSV height 9, breakdown height 9, area 0. After the fix all pass.
- **Root cause:** Reports were written when every wall took its condition's height, so reading the condition's height directly was correct. Per-wall heights moved the deciding rule into the pricer, and the reports kept their own copies of the old rule.
- **Fix:** `pricing.js`: new `wallHeightUsed`, which returns the height `wallHeightFt` prices at and its source, "wall" (marked as its own) or "condition". The four reports now read it. `describeShape` (readout text, `pricing.js`) adds ", height from wall/condition" and takes a `units` option, so a metric line is all metres. `measurementBreakdown` (`rollup.js`) adds `source` to each wall row. `wallScheduleToCsv` (`exportCsv.js`) uses the priced height and appends a "Height source" column; existing columns keep their names and order. `list_measurements` (`api.js`) returns the priced `height_ft` and `height_source`, and passes the project's units to the readout. Each file had to change because each held its own copy of the height rule.
- **Alternatives considered:** (a) Fix each surface's own fallback in place. Rejected: four copies of one rule is how they drifted apart. (b) Report the source as "override"/"condition", the stored values. Rejected at the human's request: "wall" reads correctly to an estimator. (c) Make `describeShape` metric for walls only. Rejected: one project's readouts would mix SF and m2.
- **Tests added:** `test/wall-height.test.js`: for the 12 ft, 0 ft and following walls, the readout, the breakdown, the CSV and `list_measurements` each show the priced height, the right source, and length x height = the area that surface shows; the CSV and readout show 0 for the 0 ft wall; the CSV's first six columns are unchanged; in a metric project the CSV and the readout give length, height and area all in metres (12 ft shows as 3.66 m) and still multiply out.
- **Regressions checked:** Full suite: 127 of 127 pass, including the existing readout test (floor "200.00 SF") and breakdown test (9 ft from a condition). Imperial readouts for non-wall shapes use the same text as before. **Behaviour change:** in a metric project, the agent's `describe` now shows m and m2 for every shape; before, it always showed SF and LF. `computed` and `height_ft` stay in feet, as before. Not checked: the canvas readout outside this engine must pass `units` to `describeShape` to get metric; no UI code is in this repository.
- **Shares a cause with:** Finding 1 (one rule for a wall's height).
- **Commit:** b6b7ad6

### Finding 9: The agent could not set a wall to 0 ft, and some bad heights were quietly accepted
- **Behaviour:** On a 30 LF wall on a 9 ft condition, the agent's `set_measurement_height` refused a height of 0 ("Provide a wall height"). A blank height ("   ") was accepted as 0 ft (0 SF), and `true` as 1 ft (30 SF). A negative, a non-numeric or an infinite height failed with an internal error rather than one naming what to change. `commit_measurement` with `height_ft: null` made a wall marked as having its own height, with no height.
- **How found:** Reading code (`api.js`: `if (!height)` treats 0 as missing; `Number(height)` turns blank to 0 and `true` to 1; `height_ft !== undefined` lets `null` through).
- **How confirmed:** `test/wall-height.test.js`. Before the fix, 4 tests failed: setting 0 was refused; a negative height threw a plain error, not a `UserError` (the error type the agent surface promises); setting 0 in a metric project was refused; `height_ft: null` gave `height_source: "override"`. A script captured every bad input before the fix: negative, "abc" and Infinity threw plain errors; blank was accepted as 0 ft and `true` as 1 ft. After the fix all pass.
- **Root cause:** The checks were written as "is this truthy" when a height of 0 could not exist. Once 0 became a height, the truthy check refused it, and `Number()` was left to turn anything else into a number.
- **Fix:** `api.js` only. A new `heightArgToFeet` reads a height the agent typed. Missing, `null` and blank are refused with "Provide a wall height in feet/metres". Non-numeric, non-finite, negative and non-number types are refused with a message quoting the value. 0 and numeric text pass. Metres become feet through `heightInputToFeet` in `units.js`, in place of the inline 0.3048. `set_measurement_height` and `set_condition_height` both use it. `commit_measurement` treats `height_ft: null` as not given.
- **Alternatives considered:** (a) Change only `!height` to `height == null`. Rejected: blank would still become 0 ft and `true` 1 ft. (b) Refuse numeric text such as "12". Rejected: the old code accepted it, and agents often send numbers as text. (c) Leave `set_condition_height` as it was. Rejected: it shared the inline conversion, and the spec asks for the `units.js` helper.
- **Tests added:** `test/wall-height.test.js`: setting 0 gives 0 SF and keeps 30 LF; negative, empty, blank, "abc", NaN, Infinity, `null`, `true` and missing are each refused with a `UserError` naming the height, and the wall is unchanged; in a metric project 3.6576 m stores 12 ft (360 SF), 0 m stores 0, and a condition set to 3.048 m stores 10 ft and re-prices its following wall to 300 SF; `commit_measurement` with `height_ft: 0` makes a 0 ft wall (0 SF, 30 LF), and omitted or `null` follows the condition (270 SF).
- **Regressions checked:** Full suite: 131 of 131 pass. No inline 0.3048 remains outside `units.js` (searched). **Behaviour change:** `set_condition_height` now refuses the same bad values. Before, a blank value set the condition to 0 ft, so every wall following it would price at 0 SF. Found by reading; not run before the fix.
- **Shares a cause with:** Findings 1, 6, 7 (0 treated as absent).
- **Commit:** e3ed02b

### Finding 3: Recalibrating a sheet through the agent got floor areas and run lengths wrong
- **Behaviour:** The sheet was recalibrated from 0.1 to 0.2 ft/px, so every length doubles. Through the agent's `set_sheet_scale`, a 20 x 10 ft floor went from 200 SF to 400 SF; it should be 800 SF. A floor with a void showed 368 SF instead of 736. A deduct showed 200 SF instead of 400. A run of 40 LF plus 10 ft of rise and drop showed 100 LF instead of 90, and its plan length stayed at 40 instead of 80. Walls and counts came out right.
- **How found:** Reading code (`repriceSheet` in `recalibrate.js`); confirmed earlier by a throwaway script (see the findings list).
- **How confirmed:** `test/recalibrate.test.js`. Before the fix, "repriceSheet, told the old scale, gives every role the numbers a fresh pricing gives" and "the agent's set_sheet_scale gives every role the numbers a fresh pricing gives" failed: floor 400 SF, should be 800. A script listed every role before the fix: floor, voided floor, deduct and run wrong; walls (following, 12 ft, 0 ft) and count right. After the fix all pass.
- **Root cause:** A shortcut multiplied every cached area and length by the scale ratio. That holds only for numbers that grow in step with the scale. Floor areas grow with its square, and a run's vertical legs do not grow at all. The existing tests never passed the old scale, so they never ran the shortcut. The agent always passed it.
- **Fix:** `recalibrate.js`: removed the shortcut. Every dimensional shape is now re-priced from its geometry by `priceShape`, the one pricer. Removed the now-unused "previous scale" argument. `api.js`: stopped passing that argument; it still reads the old scale for its "same scale, nothing to do" check.
- **Alternatives considered:** Keep the shortcut with a rule per role (ratio squared for areas, plan length only for runs, and so on). Rejected, as the human preferred: it is a second copy of the pricer's rules, and a new role or field would drift from it, which is how this bug happened. Speed is not a reason to keep it (see Decisions).
- **Tests added:** `test/recalibrate.test.js`: at 0.1 to 0.2 ft/px, through `repriceSheet` (with and without the old scale) and through `set_sheet_scale`, every role matches a fresh pricing and these numbers: floor 800 SF / 120 LF; voided floor 736 SF / 152 LF; deduct 400 SF; wall following 9 ft 540 SF / 60 LF; 12 ft wall 720 SF / 60 LF; 0 ft wall 0 SF / 60 LF; run 90 LF with `plan_lf` 80 and `vertical_lf` 10; count unchanged; geometry and wall heights unchanged. Recalibrating there and back returns the original numbers, both ways. That test passed before the fix too: the shortcut's error cancels out on the return trip, so it is a guard, not evidence of the bug.
- **Regressions checked:** Full suite: 134 of 134 pass; existing recalibration tests unchanged. Speed measured by script (see Decisions). The cut-out snapshot is still copied without repricing; that is Finding 5, untouched here.
- **Shares a cause with:** Finding 5 (recalibration not re-pricing everything it holds).
- **Commit:** 88c9e05

### Finding 4: A scale imported from a file's "1:R" header was twice the real scale
- **Behaviour:** A 10 m x 5 m room on a 1:50 plan measured 538.20 SF (50 m2) when the estimator picked "1:50" from the list, and 2152.78 SF when the scale came from the file's "1:50" header: 4x the area, 2x every length. The imported scale also read back as "1:100".
- **How found:** Reading code (`scaleFromRatio` in `scale.js`); confirmed earlier by a throwaway script (see the findings list).
- **How confirmed:** `test/scale.test.js`. Before the fix, all 5 new tests failed: imported 1:20, 1:50, 1:100 and 1:200 were each exactly twice the listed scale (1:50: 0.05787 vs 0.02894 ft/px), and the room measured 2152.78 SF via the import against 538.20 SF via the label. After the fix all pass.
- **Root cause:** A sheet's scale is feet per IMAGE pixel, and the image is drawn at twice the paper's resolution (`RENDER_SCALE` 2). The import divided by paper points per inch (72) instead of image pixels per inch (144). The list of standard scales already used the right figure, through its own `ratio` helper.
- **Fix:** `scale.js` only: `scaleFromRatio` now uses that same `ratio` helper. The two doors share one formula, so they agree exactly, not just closely.
- **Alternatives considered:** Change 72 to 144 in place. Rejected: two copies of the formula is how they disagreed.
- **Tests added:** `test/scale.test.js`: for 1:20, 1:50, 1:100 and 1:200, the imported scale equals the picked label exactly and reads back as the same label; a 10 m x 5 m room on a 1:50 plan measures 538.20 SF whether its scale was picked, imported, or calibrated on the room's 10 m side.
- **Regressions checked:** Full suite: 139 of 139 pass. **Not fixed:** projects that already imported a "1:R" scale saved the doubled value on the sheet. Loading does not re-read the scale, so they keep it and their quantities stay 4x. See Unresolved.
- **Shares a cause with:** none.
- **Commit:** 6e9d1ba

### Finding 5: Deleting a cut-out after a recalibration put back the parent's old-scale area
- **Behaviour:** A 20 x 20 ft floor (400 SF at 0.1 ft/px) had a 25 SF void cut into it, leaving 375 SF. The sheet was recalibrated to 0.2 ft/px and the cut-out deleted. The floor came back as 400 SF / 80 LF; uncut at the new scale it is 1600 SF / 160 LF. After a second recalibration, to 0.05 ft/px, it still came back as 400 SF instead of 100 SF.
- **How found:** Reading code (`repriceSheet` in `recalibrate.js` copied the snapshot unchanged); confirmed earlier by a throwaway script (see the findings list).
- **How confirmed:** `test/recalibrate.test.js`. Before the fix, 3 tests failed: after one recalibration the restored floor was 400 SF / 80 LF (should be 1600 / 160), through `repriceSheet` and through the agent's `set_sheet_scale`; after two it was 400 SF (should be 100). After the fix all pass.
- **Root cause:** A cut-out is a deduct merged into its parent floor as a void (a hole in the floor's geometry). It keeps a frozen copy of the parent's pre-cut state, geometry and quantities, so it can be undone. The code treated that copy as frozen in every way. Its geometry is frozen, but its quantities are a cache priced against the scale, like every other quantity, and they went stale on recalibration.
- **Fix:** `recalibrate.js` only. When `repriceSheet` meets a cut-out, it re-prices the snapshot with `priceShape`, from the snapshot's own frozen geometry and the parent's role and condition, at the new scale. The snapshot's geometry is untouched.
- **Alternatives considered:** (a) Re-price the parent when the cut-out is deleted (`deleteCutout` in `editing.js`), and drop the stored quantities from the snapshot. Rejected: `deleteCutout` has no sheet or scale to price with, so its signature and every caller would change. (b) Scale the snapshot's numbers by the scale change. Rejected: that is the per-role shortcut removed in Finding 3.
- **Tests added:** `test/recalibrate.test.js`: deleting a cut-out after 0.1 to 0.2 ft/px restores the uncut floor exactly as a fresh pricing at 0.2 gives it (1600 SF / 160 LF), with its outline restored and no void, through `repriceSheet` and through the agent; with no recalibration it restores exactly 400 SF (passed before the fix; a guard); after 0.1 to 0.2 to 0.05 ft/px it restores 100 SF.
- **Regressions checked:** Full suite: 143 of 143 pass, including the existing `deleteCutout` tests. If the parent is not on the sheet being recalibrated, the snapshot is left as it was, as before; a cut-out is always on its parent's sheet, so this should not arise. Not checked: other ways a parent's worth could change while cut. Its condition does not affect a floor's area, and nothing in this engine moves a floor's corners.
- **Shares a cause with:** Finding 3 (recalibration not re-pricing everything it holds from geometry).
- **Commit:** 7b8aaf3

## Assessment B - cad (preview session)

### Findings list (from initial review)

Ordered as the human set it: first the owed preview feature, then the array's derived state, then the rest. Numbers come from two throwaway scripts run on 2026-12-05, before any change. The scripts were not kept; each finding gets a permanent test when it is fixed. A **placement** is an object's position plus rotation. **Derived state** is what the document computes rather than the user setting, such as an array's `Count` and `PlacementList` (one placement per copy). **`props_changed`** is the list an object keeps of properties changed since its last rebuild. When that list holds only `Placement`, the rebuild is skipped.

1. **A preview stacks each new transformation on the last one.** Previewing a move of 10, then a move of 10, shows the object at x = 20; it should show 10. A later move of 0 leaves it at 20; it should go back to 0. `set_transform` in `preview.py` applies the new transformation to the current placement, not to the placement the object had when the session opened. Confirmed. **Fixed** (see Finding 1 below).
2. **Commit writes a different result from the one shown.** A previewed move of 10 is committed as 20. A previewed 90° rotation is committed as 180°. `commit` applies the transformation again on top of the preview. Confirmed. **Fixed** (see Finding 2 below).
3. **Undo after a commit returns to the preview, not to the state before the session.** After committing a move of 10, undo leaves the object at x = 10; it should be at 0. `commit` takes the undo snapshot (a copy of the document taken when a transaction opens) after the preview has already moved the objects. Confirmed. **Fixed** (see Finding 3 below).
4. **Cancel leaves objects downstream of the preview wrong.** These are objects built from the previewed ones, such as an array built on a previewed base.
   - Base previewed up 9, then cancelled: the base is back at z = 0, but its array still lists its copies at z = 9. They correct only at some later recompute (the document's rebuild of changed objects).
   - Array previewed, then cancelled: the array keeps `Placement` in `props_changed`. Its base is then moved up 9 and the document recomputed. The array stays at z = 0; it should be at 9. The array skips the rebuild (see Finding 8).
   - `cancel` restores placements but does not recompute, and does not clear `props_changed`. Confirmed.
   - **Fixed** by the Finding 3 change (commit 9ecf081); pinned by tests (see Finding 4 below). The remaining case, with recomputes frozen, was fixed by Finding 8.
5. **A single group behaves differently from a list holding that group.** Previewing a move of 5 on a group given alone moves nothing: the group's child stays at z = 0. Given as `[group]`, the child moves to 5. Only the list path expands groups into their contents. Confirmed. **Fixed** (see Finding 5 below).
   - Checked and correct, so not findings: a cancelled session leaves the undo stack empty. A 0° rotation commits as the identity placement (unchanged) with one undo step.
6. **An array changed to zero copies keeps showing its old copies.** An ortho array (a grid of copies) is 2 x 1 x 1; its 3 x 2 x 1 version holds 6 copies. Setting `NumberX` to 0 still shows `Count` 6, 6 placements and 6 copies; it should show 0. `buildShape` in `draftlink.py` writes nothing when the derived list is empty. Confirmed. **Fixed** (see Finding 6 below).
   - A polar array (copies around a centre) with `NumberPolar` 0 gives `Count` 1, the base alone. Decided: it should give 0 (see Decisions). Upstream FreeCAD (the original open-source code this is taken from) returns 1.
7. **An array moved in the same recompute as its base ignores the base's move.** The base moves up 9 and the array moves right 100, then the document recomputes. `PlacementList` stays at z = 0 and the copies show at (100,0,0) and (150,0,0). They should be at (100,0,9) and (150,0,9). Moving the base alone works (z = 9). `Array.execute` skips the rebuild whenever only its own `Placement` changed. It does not notice that its base changed too. Confirmed. **Fixed** (see Finding 7 below).
8. **After an abort or an undo, an array ignores its base's next move.** The array is moved inside a transaction, which is then aborted (or committed and undone). The array keeps `props_changed = ['Placement']`. The base is then moved up 9 and the document recomputed: the array stays at z = 0; it should be at 9. Undo restores properties but not the state the object's Python handler keeps. That handler is called the proxy; it is not copied into the snapshot. Wires keep the same leftover, but nothing upstream triggers their rebuild, so no wrong number was seen for them. Confirmed. **Fixed** (see Finding 8 below).
9. **Reopening a file does not clear `props_changed` for an array.** `Array.onDocumentRestored` returns early without calling the base class, which is what clears the list. `base.py` says every path must call it. The likely effect is the same as Finding 8 after a reopen. Upstream FreeCAD calls the base class first, before the early return. Suspected from reading; not run. **Fixed** (see Finding 9 below).
10. **A circular array is wrong when its base is away from the origin or turned.** A circular array places copies in rings around a centre. Test: centre at the origin, one ring at radius 50, 4 copies.
    - Base at (100,0,0): the copies sit at 50 and at 132.3 from the axis; all should sit at 50.
    - Base at the origin, turned 90° about X: the copies sit at 25 and 50 from the axis, at heights -43.3, 0 and 43.3; all should sit at 50, height 0.
    - With the base at the origin and not turned, the result is correct. That is the only case the tests use.
    - `circ_placements` turns each copy in its own frame. It converts the centre to that frame using only the ring offset: it leaves out the base's position, and the axis is not converted. Confirmed.
    - Rule for the "should" numbers, now justified (see Decisions): the base is shifted by the ring radius, then turned about the world centre and axis. That is what upstream FreeCAD does.
    - **Fixed** (see Finding 10 below).
    - **Commit record correction.** Commit e91fb46 is titled "array: circular copies turn about the centre in world coordinates", but it does not contain that fix. Checked with `git show e91fb46`: it changes one line of `WORKLOG.md`, filling in Finding 11's commit hash (f738b9e). No code or test changed. After e91fb46, `circ_placements` still turns each copy in its own frame. The real fix follows in a later commit.
11. **A polar array of one copy over less than 360° crashes.** `NumberPolar` 1 with an angle of 180 raises "float division by zero" when the array is created. It also raises when an existing array is changed from 3 to 1. It should give `Count` 1, the base alone. The step angle is `angle / (number - 1)`. Upstream FreeCAD returns early when the number is 1 or less. Confirmed. **Fixed** (see Finding 11 below).
12. **Moving an array together with its base moves the array twice.** `move([array, base], 10 in X)` first shows the copies moved by 10. Finding 7 hides the double move: the rebuild is skipped. At the next full rebuild (any parameter change), the copies jump to a move of 20: (20,0,0) and (70,0,0). They should be at (10,0,0) and (60,0,0). Confirmed. Since the Findings 7+8 fix, the double move shows at once: (20,0,0) and (70,0,0) right after the move.
    - Decided: drop the base when its array is also selected (see Decisions). **Fixed** (see Finding 12 below).
13. **Selection filtering does not do what its description says; two helpers are unused.** `filter_objects` in `utils.py` only removes duplicates. It ignores its `copy` argument and does not drop array copies or bases as its description says. `is_modification_allowed` and `dependents_of` are defined but nothing calls them. Needs confirming: what should be filtered is tied to Finding 12's decision.
    - Since Finding 12: `filter_objects` drops an array's base and uses its `copy` argument. **Documented, not changed** (see Finding 13 below).
14. **Scaling an array never scales the spacing between its copies.** Not to be fixed now (human's decision); details under Unresolved.
15. **A negative polar or circular count gave the base alone.** Found with Finding 6. Polar −1 and circular −1 gave `Count` 1; ortho −1 gave 0. **Fixed** (see Finding 15 below).
16. **Copying an object shares its Python handler's list of recorded changes with the original.** Found while pinning the Finding 9 side effect. Not fixed; see Unresolved.

### Finding 5: A group given alone did not preview its contents; a group in a list moved the group itself
- **Behaviour:** The test scene has a group holding a rectangle at (7,0,0) and a nested group with another rectangle. The preview is a move of (3,4,0) with a 30° turn.
  - Given the group alone, the session held only the group. It moved the group's own placement to (3,4,0), and its contents stayed where they were.
  - Given `[group]`, the contents moved (the rectangle to (9.06,7.5,0)). The group and the nested group were moved as well.
  - Draft `move` moves only the contents.
- **How found:** Reading `PreviewSession.__init__` in `preview.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_preview.py`, class `TestOneObjectIsASetOfOne`.
  - Before the fix, 3 of its 4 tests failed. Group alone: the session held `['Group']`. `[group]`: it held `['Group', 'Inner', 'Wire002', 'Wire003']`. The group alone showed `Group` at (3,4,0) and `Wire002` still at (7,0,0); Draft move gives `Group` (0,0,0) and `Wire002` (10,4,0).
  - After the fix, all 4 pass.
- **Root cause:** The session assumed a single object needs no expansion. That holds for a plain object but not for a group, which stands for its contents. It also assumed every object in the selection should be transformed. Draft `move` treats a group as a container and leaves its own placement alone.
- **Fix:** `preview.py` only.
  - A non-list is wrapped into a list first, so one object and a list of one take the same path: group expansion, then duplicate removal.
  - The session keeps groups in its object list (they are part of the selection, and commit selects them). It transforms and restores only the non-group objects (`_targets`).
- **Alternatives considered:** (a) Expand only the single-object path and keep moving groups' own placements. Rejected: a previewed group would then commit differently from Draft `move`. (b) Drop groups from the object list altogether. Rejected: commit's selection would lose the group the user picked.
- **Tests added:** `TestOneObjectIsASetOfOne`:
  - "one object and a list of one show the same thing": already passed; it guards the plain-object case.
  - "a group and a list holding it show the same thing": same session contents and same placements for every object.
  - "a group given alone shows the transformation on all its contents": nested contents included, each at transform × original.
  - "a previewed group shows what Draft move does": for both forms, every placement in the document matches `move()`.
  - The scene starts objects off the origin and turned, so a wrong-frame transform would show.
- **Regressions checked:** Full suite: 79 of 79 pass, including the existing selection test (`[a, b]` after commit). **Behaviour change:** previewing `[group]` no longer moves the group's own placement. Nothing in the tests relied on it, and Draft `move` never did it.
- **Shares a cause with:** none.
- **Commit:** c3258d6

### Finding 1: Each new preview was added on top of the last one
- **Behaviour:** An object starts at (5,2,0), turned 15°.
  - Two previewed moves of 10 showed it at x = 25; it should be 15.
  - A move of 10 followed by a move of 0 left it at 15; it should go back to 5.
  - A move followed by a 90° rotation showed (−2,15,0); it should be (−2,5,0): the rotation alone.
  - An array (2 copies, 50 apart) on a previewed base showed its copies at 20 and 70 after the second move; they should be at 10 and 60.
  - Dragging a handle back and forth drifted further with every step.
- **How found:** Reading `set_transform` in `preview.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_preview.py`, class `TestASessionHoldsOneTransformation`. Before the fix, all 4 tests failed with the numbers above. After the fix all 4 pass.
- **Root cause:** `set_transform` was written as if it would be called once per session. Each call applied the new transformation to the object's current placement. That placement already held the previous preview. The spec says a session holds one transformation, so a new one must replace the old.
- **Fix:** `preview.py`, `set_transform` only. Each object's placement is now the new transformation applied to the placement it had when the session opened. It is applied in world coordinates (`T * original`). The document then recomputes, so arrays and other downstream objects follow. `commit` still applies the transformation a second time; that is Finding 2, not touched here.
- **Alternatives considered:** Undo the previous transformation first (apply the inverse of the old T, then the new T). Rejected: each step adds rounding error, so after many drags the result would no longer equal the original exactly. Computing from the stored original is exact. A move of 0 gives back the original bit for bit; the test checks with exact equality.
- **Tests added:** `TestASessionHoldsOneTransformation`:
  - "move 10 then move 10 shows a move of 10".
  - "move 10 then move 0 shows the original placement exactly": every coordinate and the rotation compared without tolerance.
  - "move then rotate shows only the rotation": compared with the 90° turn applied to the original.
  - "an array on a previewed base shows only the latest transform": the copies after each step: (10,0,0) and (60,0,0), the same again, then (0,0,0) and (50,0,0) turned 90°. `Count` stays 2.
- **Regressions checked:** Full suite: 83 of 83 pass. Commit behaves as before: it still applies the transformation twice (Finding 2). Its existing tests check only that the session ends and what it selects. Not checked: commit's numbers, which Finding 2 covers.
- **Shares a cause with:** Finding 2 (both treat the current placement as the starting point).
- **Commit:** 24ba123

### Finding 2: Commit wrote a different result from the one shown
- **Behaviour:** An object starts at (5,2,0), turned 15°.
  - A previewed move of 10 showed x = 15 and was committed as x = 25.
  - A previewed 90° turn about the origin showed (−2,5,0) and was committed as (−5,−2,0), a 180° turn.
  - An array on a previewed base showed its copies at x = 10 and 60 and committed them at 20 and 70.
- **How found:** Reading `commit` in `preview.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_preview.py`, class `TestWhatIsCommittedIsWhatWasShown`. Before the fix, all 4 tests failed with the numbers above. After the fix, all 4 pass. Committed placements equal the shown ones with no tolerance.
- **Root cause:** `commit` assumed the document still held the pre-session placements and had to be given the transformation. The preview had already written it. So commit applied it a second time.
- **Fix:** `preview.py`, `commit`: no placement is written. Commit recomputes and closes the session's transaction (see Finding 3). Done in the same change as Finding 3. With the second write removed alone, commit was right, but undo did nothing: 10 stayed 10, where today it at least moves 20 back to 10. A throwaway script that patched out the write showed it. The human set the rule: no regression to undo.
- **Alternatives considered:** Restore the originals, then write `T * original` inside the transaction. Rejected: the snapshot would then be taken from the restored state, which costs two extra recomputes, and it is not "exactly what was shown" if anything downstream recomputes differently.
- **Tests added:** `TestWhatIsCommittedIsWhatWasShown`:
  - "a committed move is exactly the move shown": x = 15.
  - "a committed quarter turn turns the object by 90 degrees not 180".
  - "move then rotate commits what was shown".
  - "an array on a previewed base commits the copies shown": `Count` 2, copies at (10,0,2) and (60,0,2).
- **Regressions checked:** See Finding 3; both were checked in one run.
- **Shares a cause with:** Finding 1 (the current placement treated as the starting point).
- **Commit:** 9ecf081

### Finding 3: Undo after a commit went back to the preview, not to before the session
- **Behaviour:** After a committed move of 10, undo left the object at x = 10; it should be at 0. An array's copies did the same.
- **How found:** Reading `commit` in `preview.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_preview.py`, class `TestACommittedSessionIsOneUndoStep`.
  - Before the fix, 3 of its 6 tests failed. Undo restored the previewed placements and copies, not the pre-session ones. Opening a session inside an open transaction was not refused. Nor was a second session on the same document.
  - The other 3 passed already and are kept as guards: zero move, zero rotation, and "a new session can open after commit or cancel".
  - After the fix, all 6 pass.
- **Root cause:** The undo snapshot was taken when commit ran. By then the document already showed the preview. A transaction's snapshot records the state when it opens, so it has to open before anything is shown.
- **Fix:**
  - `preview.py`: the session opens its transaction when it opens. Commit closes it (one undo step, named after the session's label). Cancel aborts it, which restores the whole document as it was at open and leaves the undo stack untouched. The old cancel wrote the originals back; that loop is gone.
  - Before opening, the session checks for an open transaction and refuses with `RuntimeError`. The document holds only one, and opening a second would silently replace the first.
  - `FreeCAD.py` (the stand-in kernel): added a read-only `Document.HasPendingTransaction`. Real FreeCAD has the same attribute (`src/App/Document.pyi`, branch `main`, checked 2026-12-05). It is the public way to ask; the alternative was reading the stand-in's private `_open`.
- **Alternatives considered:** Open the transaction at commit, after restoring the originals. Rejected: it needs restore, recompute, reapply and recompute again, and cancel would then rebuild derived state, not restore it exactly.
- **Tests added:** `TestACommittedSessionIsOneUndoStep`:
  - "undo after commit restores placements and the array's derived state": exact, with no recompute between undo and the check. Exactly one undo step, with the session's label.
  - "a zero move commits as one undo step that changes nothing".
  - "a zero rotation commits as one undo step that changes nothing" (0° about (3,3,0)).
  - "opening a session while a transaction is open is refused": the open transaction is left intact, and aborting it still restores the object.
  - "a second session on the same document is refused while one is open".
  - "a session can be opened after the last one committed or cancelled".
- **Regressions checked:** Full suite: 93 of 93 pass, including the existing cancel tests: cancel puts objects back, cancel twice is safe, cancel ends the session. The throwaway preview script was re-run: Findings 1, 2, 3 and 5 no longer reproduce, and both Finding 4 symptoms are gone (see the findings list). **Behaviour changes:**
  - A session now holds the document's transaction from open to commit or cancel. Any other edit made meanwhile is folded into the commit's undo step, or rolled back by cancel.
  - A session that is never ended leaves the transaction open (see Unresolved).
- **Shares a cause with:** Finding 2 (fixed in the same change).
- **Commit:** 9ecf081

### Finding 4: Cancel left objects downstream of the preview wrong
- **Behaviour:** Before commit 9ecf081:
  - A base was previewed up 9, then cancelled. The base went back to z = 0, but its array still listed its copies at z = 9 until some later recompute.
  - An array was previewed, then cancelled. It kept a pending `Placement` change. A real move of its base up 9 was then ignored: the copies stayed at z = 0.
- **How found:** Reading `cancel` in `preview.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_preview.py`, class `TestCancelRestoresTheDocumentExactly`.
  - All 5 tests pass on the current code with no change to it.
  - To show they can fail, a throwaway runner put the pre-9ecf081 `cancel` back: write the originals back, no transaction. 2 of the 5 then failed: "restores its array exactly without a recompute" and "leaves no pending changes".
  - The other 3 pass under both versions. They pin behaviour the old code already had.
- **Root cause:** The old cancel rebuilt the pre-session state by writing placements back. That fixed only the objects it wrote to. The arrays built on them kept the preview's copies until a recompute. Each write was also recorded as a pending change, and the array's rebuild check reads a pending `Placement` alone as "no rebuild needed" (see Finding 8).
- **Fix:** No code change in this step. Fixed by the Finding 3 change (commit 9ecf081): cancel aborts the session's transaction. That restores every property from the snapshot taken at open, downstream objects included. It does not notify the objects' Python handlers, so nothing is recorded as pending. The planned explicit clear of `props_changed` was **not** added, as the human asked: no test needs it.
- **What would make the clear necessary:**
  - A pending change made after the session's last recompute. Recomputes frozen during a session did this; the throwaway script showed it. Since Finding 8, such a leftover can no longer block a rebuild.
  - Also if the stand-in's undo and abort were changed to notify the objects' handlers when they restore a property, as a fix for Finding 8 might do. Not checked against real FreeCAD.
- **Alternatives considered:** Add the clear anyway as a safeguard. Rejected by the human: code with no failing test to justify it.
- **Tests added:** `TestCancelRestoresTheDocumentExactly`:
  - "cancel after previewing a base restores its array exactly without a recompute": placement, `Count`, `PlacementList` and every shape point, compared with no tolerance. It also checks that the preview had reached the array.
  - "after cancelling a previewed base, a real base move still rebuilds the array": copies at z = 9.
  - "cancel after previewing the array leaves no pending changes": nothing pending on the array or its base, and a later base move still rebuilds the array.
  - "cancel with no transform set changes nothing": placements, the array and the undo stack.
  - "cancel twice changes nothing the first cancel did not".
- **Regressions checked:** Full suite: 98 of 98 pass. No code changed in this step.
- **Shares a cause with:** Finding 3 (fixed by it); Finding 8 (the pending-change check that the old cancel tripped).
- **Commit:** 2aa6270

### Finding 7: An array moved in the same recompute as its base ignored the base's move
- **Behaviour:** The array (2 copies, 50 apart) was moved right 100 and its base moved up 9, then the document recomputed.
  - The copies showed at (100,0,0) and (150,0,0); they should be at (100,0,9) and (150,0,9). `PlacementList` stayed at z = 0.
  - In the same way, an array moved while its base's outline was enlarged from 4 x 4 to 8 x 8 kept showing an area of 32; it should be 128.
- **How found:** Reading `Array.execute` in `array.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_array.py`, class `TestDerivedStateFollowsTheBase`. Before the fix, "array and base moved before one recompute shows both moves" and "array moved and base reshaped before one recompute shows the new shape" failed with the numbers above. After the fix both pass.
- **Root cause:** The array skips its rebuild when its own `Placement` is the only change it has recorded. The shortcut assumed that the array's own changes are the only reason it gets rebuilt. It is also rebuilt when its base changes, and that change is never recorded on the array.
- **Fix:** `array.py` only.
  - `Array.execute` now works out its placements first. These are cheap; no shapes are copied. That code moved into its own `derive_placements`, unchanged.
  - The shortcut is taken only when the stored result is still exactly what the inputs give. The new `shows` checks three things: `Count` and every stored placement equal the derived ones, with no tolerance, and the first stamped copy has the base's current geometry.
  - Otherwise the array rebuilds.
  - Every copy is the base's shape at one placement, so checking the first copy is enough.
- **Alternatives considered:**
  - (a) Let the kernel tell the array that a dependency changed. Upstream FreeCAD uses a "link touched" signal; the stand-in has none. Rejected: it would change `FreeCAD.py`, and the human preferred a fix in `array.py`.
  - (b) Remember on the array's Python handler what the base looked like at the last build. Rejected: undo and abort do not restore that handler. After an undo the memory would describe a state the document no longer holds, and the shortcut could wrongly skip.
  - (c) Drop the shortcut. Rejected: the human asked to keep it, and a test pins it.
- **Tests added:** `TestDerivedStateFollowsTheBase`:
  - "array and base moved before one recompute shows both moves": `PlacementList` at z = 9, copies at (100,0,9) and (150,0,9), `Count` 2.
  - "array moved and base reshaped before one recompute shows the new shape": area 128.
  - "moving only the array still skips the rebuild": a counter wrapped around `buildShape` stays at 0, `Count` and `PlacementList` are unchanged, and the copies still show at (100,0,0) and (150,0,0). It passed before the fix too; it guards the shortcut.
  - "a parameter change still rebuilds": one build, `Count` 3.
- **Regressions checked:**
  - Full suite: 105 of 105 pass. The demo scene runs, and its counts are as before.
  - **Expected change:** `move([array, base], 10 in X)` now shows the copies moved by 20 at once: (20,0,0) and (70,0,0). Before, the skipped rebuild hid it until a later rebuild. That is Finding 12, next; it is not worked around here.
  - **Cost:** the shortcut now derives the placements and compares one copy's points. That is cheaper than a rebuild, but more than before. Not timed.
  - **Small change:** a polar array whose parameters cannot be derived (Finding 11) now raises on a placement-only move as well. Before, the shortcut skipped it. Such an array cannot be created today, so no test covers it.
- **Shares a cause with:** Finding 8 (same shortcut).
- **Commit:** f49b41b

### Finding 8: After an abort or an undo, an array ignored its base's next move
- **Behaviour:** The array was moved inside a transaction, which was then aborted, or committed and undone. The base was then moved up 9 and the document recomputed. The array stayed at z = 0; it should be at 9. A preview cancelled while recomputes were frozen gave the same result (moved by 100, cancelled, base up 9: z = 0, should be 9).
- **How found:** Throwaway script (see the findings list). The frozen-recompute case was found while checking Finding 4.
- **How confirmed:** `tests/test_array.py`, class `TestDerivedStateFollowsTheBase`. Before the fix, the abort, undo and frozen-recompute tests each failed: z = 0, should be 9. After the fix all pass.
- **Root cause:** The same shortcut as Finding 7. Abort and undo restore the document's properties, but not the Python handler's list of pending changes. A pending `Placement` therefore outlived the state it described. The next rebuild that the base triggered read it as "only my placement changed".
- **Fix:** The same change as Finding 7. The shortcut now trusts the stored result, which abort and undo do restore, not the pending list. The leftover entry is still there after an abort or undo (the throwaway script shows `['Placement']`), but it can no longer stop a rebuild the inputs need.
- **Alternatives considered:**
  - (a) Clear pending changes on cancel. Rejected by the human: it fixes only the preview path (see Decisions).
  - (b) Make the stand-in's abort and undo clear or replay each handler's pending list. Rejected: it changes `FreeCAD.py`, and real FreeCAD's undo behaviour here was not checked.
- **Tests added:** `TestDerivedStateFollowsTheBase`: "after an aborted array move, a base move still rebuilds the array"; "after an undone array move, ..."; "after a preview cancelled with recomputes frozen, a base move still rebuilds". Each checks `PlacementList` at z = 9 and the copies shown at (0,0,9) and (50,0,9).
- **Regressions checked:** See Finding 7. Not checked: Finding 9 (reopen) probably no longer gives a wrong number, because a leftover is now harmless, but no test covers it. Finding 9 stays open for the missing call to the base class.
- **Shares a cause with:** Finding 7 (same fix). It also closes the Finding 4 gap with recomputes frozen.
- **Commit:** f49b41b

### Finding 12: Moving or rotating an array together with its base applied the change twice
- **Behaviour:** An array has 2 copies, 50 apart, built on a 4 x 4 rectangle at the origin.
  - `move([array, base], 10 in X)` put the copies at (20,0,0) and (70,0,0); they should be at (10,0,0) and (60,0,0). The same happened in either order and for a group holding both.
  - Rotating both 90° turned each copy 180°.
  - A chain (array2 built on array1 built on the rectangle) with all three selected moved array2's copies by 30; it should be 10.
  - Previewing `[array, base]` showed and committed the same doubled result.
- **How found:** Throwaway script (see the findings list). Since Findings 7+8 it shows at once, not only after a later rebuild.
- **How confirmed:** Before the fix, 7 new tests failed:
  - In `tests/test_modification.py`, `TestAnArrayAndItsBaseSelectedTogether`: both orders, the group, and the rotate (180° instead of 90°).
  - In `TestAChainOfArraysSelectedTogether`: the whole chain (moved by 30) and array2 plus the base without array1 (moved by 20).
  - In `tests/test_preview.py`, `TestPreviewOfAnArrayAndItsBase`: the copies' derived placements at (10,0,0) and (60,0,0), not (0,0,0) and (50,0,0).
  - After the fix all pass.
- **Root cause:** The modifiers treated every selected object as independent. An array's copies are derived from its base, so changing both reaches each copy twice. Through a chain it reaches them once per level.
- **Fix:**
  - `utils.py`, `filter_objects`, the helper move, rotate, scale and the preview all call. An object is dropped when any selected array is built on it, directly or through other arrays. The rule is skipped when `copy` is set. A new `keep_array_bases` argument turns it off.
  - `scale.py` passes `keep_array_bases=True`, so scale behaves exactly as before. A throwaway script showed scale does not apply anything twice; see Alternatives.
  - `move.py`, `rotate.py` and `preview.py` needed no change: they already call the helper.
- **Alternatives considered:**
  - (a) Drop the array's own move instead of the base. Rejected by the human: rotating the base turns each copy in place, while the pattern stays on the world axes (see Decisions).
  - (b) Apply the rule to scale too. Rejected on evidence. Scale moves an array's position but resizes its base's geometry, so each contributes a different part. Before this change, both selected and scaled x2 gave copies at x = 200 and 250, 8 wide. The array alone gave 200 and 250, 4 wide; the base alone gave 100 and 150, 8 wide. Dropping the base would lose the resize. The spacing that scale misses is Finding 14.
  - (c) Use `is_modification_allowed`. Rejected: it refuses every base, even one selected without its array, which the decision keeps movable.
- **Tests added:**
  - `TestAnArrayAndItsBaseSelectedTogether`:
    - "moving array and base moves the copies once": (10,0,0) and (60,0,0), base unchanged. The same in the other order and for a group holding both.
    - "a base selected alone still moves and its copies follow".
    - "rotating array and base turns the pattern rigidly". Rigidly means every copy's world placement, position and orientation, equals the 90° turn applied to where it was. So the copies go from (0,0,0) and (50,0,0), unturned, to (0,0,0) and (0,50,0), each turned 90°.
    - "copying array and base is unchanged": two new objects, the new copies at (10,0,0) and (60,0,0).
  - `TestAChainOfArraysSelectedTogether`: "selecting the whole chain moves only the last array". All 16 of array2's shown points move by exactly 10; array1 and the base do not move. "A base further down the chain is dropped even without the middle array".
  - `TestScaleWithAnArrayAndItsBase` pins scale's unchanged result: (200, width 8) and (250, width 8).
  - `TestPreviewOfAnArrayAndItsBase`: the preview shows and commits exactly what `move()` gives: placements, derived state and every shape point. Undo restores both.
- **Regressions checked:** Full suite: 115 of 115 pass.
  - The guards for a base alone, `copy=True` and scale passed before and after.
  - **Behaviour change:** with an array and its base both selected, move, rotate and the preview no longer touch the base, and commit selects only the array.
  - **Helpers:** `is_modification_allowed` and `dependents_of` are still unused. The first contradicts the decision: it would refuse a base selected alone. The second was meant for clearing on cancel, which was not needed (Finding 4). Both could be removed. Not done in this change, as the human asked.
- **Shares a cause with:** Finding 13 (the helper that did not filter).
- **Commit:** 8e5e8ef

### Finding 6: An array that derived no copies kept showing its old ones
- **Behaviour:**
  - An ortho array (a grid of copies) of 2 x 2 changed to `NumberX` 0 still showed `Count` 4, 4 placements and 4 copies. The same for `NumberY` or `NumberZ` 0; it should show 0.
  - Created with 0, it had no shape at all.
  - A polar array (copies around a centre) with 0 copies, and a circular array with 0 circles, each showed 1: the base.
- **How found:** Reading `buildShape` in `draftlink.py`; confirmed by throwaway script (see the findings list).
- **How confirmed:** `tests/test_array.py`, class `TestAComputedZeroIsAnAnswer`.
  - Before the fix, 7 of its 9 tests failed (10 failing checks, counting the cases inside each test). Ortho stayed at 4; created with 0, its shape was `None`; polar and circular gave 1. The undo, save/reopen and "move a zero-count array" tests also failed: their arrays never reached 0.
  - "Back from zero" and "one circle is the base alone" passed before and after.
  - After the fix all pass.
- **Root cause:** The code read "no placements" as "nothing to do" and published nothing. The spec says an empty result is an answer. Polar and circular also turned 0 into "the base alone".
- **Fix:**
  - `draftlink.py`, `buildShape`: `Count`, `PlacementList` and the shape are always written, even when empty. An empty result gives an empty shape, not none.
  - `array.py`: `polar_placements` returns no placements for 0 copies (the human's decision), and `circ_placements` for 0 circles (see Decisions).
  - Polar and circular each needed their own line, because they started their list with the base before looking at the count.
- **Alternatives considered:**
  - (a) Write empty values only in `Array.execute`, leaving `buildShape` as it was. Rejected: `buildShape` is the one place that publishes, and other array kinds built on it would keep the same hole.
  - (b) Treat any count below 1 as 0 for polar and circular. Not done: that changes negative counts, which is the human's call (see Unresolved).
- **Tests added:** `TestAComputedZeroIsAnAnswer`. "Shows nothing" means `Count` 0, an empty `PlacementList`, a shape with no copies, and an area of 0.
  - Each of `NumberX`, `NumberY` and `NumberZ` set to 0 shows nothing. Created with 0, it shows nothing.
  - Back from 0 to 2: 4 copies at the right places.
  - Polar with 0 shows nothing, at 360° and at 90°.
  - Circular with 1 circle is the base alone; with 0 circles it shows nothing.
  - Moving a zero-count array does not crash and still shows nothing. The rebuild shortcut from Finding 7 has no first copy to compare, and it takes the empty case as matching.
  - Undoing the change to 0 brings back `Count` 4, its placements and 4 copies.
  - 0 survives save and reopen, and a recompute after reopening.
- **Regressions checked:** Full suite: 124 of 124 pass. The throwaway script was re-run on zero and negative counts.
  - **Behaviour change:** an ortho count below 0 now gives `Count` 0. Before, an array created that way had no shape, and an edited one kept its old count.
  - Polar and circular counts below 0 are unchanged: they still give the base alone (`Count` 1). So polar gives 0 for 0 but 1 for −1 (see Unresolved).
  - Not changed: an array whose base has no shape (a wire with fewer than 2 points) reports `Count` N while showing no copies. That predates this change and was not tested.
- **Shares a cause with:** none.
- **Commit:** d594e3e

### Finding 15: A negative polar or circular count showed the base alone
- **Behaviour:** A polar array with −1 copies, at 360° or 90°, showed `Count` 1: the base. A circular array with −1 circles did the same. The same numbers came back after save and reopen. An ortho array with −1 already showed 0 (since Finding 6). So 0 gave 0 copies, but −1 gave 1.
- **How found:** Throwaway script while checking Finding 6 (see Decisions, negative array counts).
- **How confirmed:** `tests/test_array.py`, class `TestAComputedZeroIsAnAnswer`. Before the fix, 5 checks failed with `Count` 1 instead of 0:
  - polar at 360° and at 90°;
  - circular;
  - polar and circular after save and reopen.
  The ortho checks passed before and after. After the fix all pass.
- **Root cause:** The empty-result check added in Finding 6 tested for exactly 0. A negative count slipped past it, into code that starts its list with the base and then adds no further copies.
- **Fix:** `array.py`: `polar_placements` and `circ_placements` return no placements for any count of 0 or below, as decided. Ortho needed no change: a negative count already gives an empty grid.
- **Alternatives considered:** Refuse a negative count when it is set (option (b), rejected; see Decisions).
- **Tests added:** `TestAComputedZeroIsAnAnswer`:
  - "a negative polar count derives no copies" (360° and 90°).
  - "a negative circle count derives no copies".
  - "a negative ortho count derives no copies" (each of `NumberX`, `NumberY`, `NumberZ`; a guard).
  - "a negative count survives save and reopen as no copies": all three kinds, also after a forced recompute.
- **Regressions checked:** Full suite: 128 of 128 pass. The throwaway script was re-run: every negative count now gives 0. `Symmetry` −2 still gives 13 copies, unchanged by decision.
- **Shares a cause with:** Finding 6.
- **Commit:** 059431f

### Finding 9: Reopening a file kept an array's recorded changes from before the save
- **Behaviour:**
  - An array was moved inside a transaction that was then aborted. That left a recorded change, `['Placement']`, on the array's Python handler (its proxy). The document was saved and reopened, and the array still carried `['Placement']`; it should carry nothing.
  - Since Finding 8 this no longer gives a wrong number, so the test checks the recorded list directly.
- **How found:** Reading `Array.onDocumentRestored` in `array.py` against `base.py`, which says every subclass must call the base class on every path. Upstream FreeCAD calls it first.
- **How confirmed:** `tests/test_array.py`, class `TestReopeningAFile`. Before the fix, "reopening drops the changes recorded before the save" failed: `['Placement']` was still there. After the fix it passes.
- **Root cause:** The method returned early for any file that already had `Count` and `PlacementList`, which is every current file. It assumed the base class had nothing to do. But the base class is what clears the recorded changes.
- **Fix:** `array.py`, `Array.onDocumentRestored`: call the base class first, before the early return, as upstream does.
- **Alternatives considered:** Clear the list in the early-return branch only. Rejected: any later path that returns early would have to remember to do the same. Calling the base class first covers every path.
- **Tests added:** `TestReopeningAFile`:
  - "reopening drops the changes recorded before the save".
  - "a file from an older build gets Count and PlacementList filled in": a saved array with both properties removed is reopened. `Count` comes back as 2, the placements at (0,0) and (50,0). `Count` is read-only again. Both migration messages are logged ("v0.21 ... added property 'Count'" and "v1.1 ... added hidden property 'PlacementList'"), and nothing is left recorded. This test passed before and after; it guards the migration path.
- **Regressions checked:** Full suite: 130 of 130 pass. The demo scene's counts are unchanged (12, 6, 22).
  - **Side effect:** copying an object calls the same method through `attach`. Before the fix, a copied array's handler kept sharing its original's list of recorded changes, the same list object (22 entries in the script). Now the copy ends up with an empty list of its own. Pinned later by "a copied array records its own changes, not its original's" (see Finding 13's change); that test fails against the old early return.
  - **Correction (found while writing that test):** this entry first said the copy no longer shares anything. Not quite. While the copy sets up its properties, they are still appended to the original's list, and only afterwards does the copy get its own. See Finding 16.
- **Shares a cause with:** Finding 8 (recorded changes outliving the state they describe).
- **Commit:** b20596b

### Finding 11: A polar array of one copy over less than a full turn crashed
- **Behaviour:** A polar array (copies around a centre) with 1 copy over 180° failed with "float division by zero" when it was created. It failed the same way when an existing 3-copy array was changed to 1. It should show the base alone, `Count` 1. One copy over a full 360° already worked.
- **How found:** Throwaway script (see the findings list); upstream FreeCAD returns early for 1 or fewer.
- **How confirmed:** `tests/test_array.py`, class `TestPolarArray`.
  - Before the fix, 3 tests raised "float division by zero": "one copy over part of a turn is the base alone", "editing three copies down to one leaves the base alone", and "moving a one-copy partial array does not raise". The last one raised while creating the array, so before the fix it never reached the move.
  - After the fix all pass.
- **Root cause:** Over less than a full turn, copies are spaced at angle / (number − 1), so the first and last copies sit at the two ends. The code assumed there are always at least two copies to space. With one copy the divisor is 0.
- **Fix:** `array.py`, `polar_placements`: one copy returns the base alone, right after the 0-or-below rule (Findings 6 and 15) and before any spacing is worked out. Upstream returns at the same point for 1 or fewer. Here 0 and below are already handled just above, with their own decided answer (no copies).
- **Alternatives considered:** Guard only the division (for example, treat a 0 divisor as a 0 step). Rejected: it would still run the loop machinery for a case with nothing to space, and it hides the reason.
- **Tests added:** `TestPolarArray`:
  - "one copy over part of a turn is the base alone": `Count` 1, the placement exactly the base's, one copy shown.
  - "editing three copies down to one leaves the base alone".
  - "one copy over a full turn is the base alone": passed before and after; a guard.
  - "moving a one-copy partial array does not raise": the copy shows at the new height, z = 7. This covers the placement-only shortcut from Finding 7, which now works out the placements first.
- **Regressions checked:** Full suite: 134 of 134 pass.
- **Shares a cause with:** none.
- **Commit:** f738b9e

### Finding 13: Two selection helpers are unused - documented, not changed
- **Behaviour:** Nothing a user sees. `is_modification_allowed` and `dependents_of` in `utils.py` are defined, but move, rotate, scale and the preview never call them.
- **How found:** Reading code (initial review); searched for callers.
- **How confirmed:** A search of `draftkit/` finds no caller of either.
- **Root cause:** Both look written for the preview feature. The design went another way:
  - Finding 12's narrower rule replaced `is_modification_allowed`, which refuses every array base, even one selected alone.
  - Aborting the session's transaction replaced `dependents_of` (Finding 4).
- **Fix:** `utils.py`: a one-line comment on each saying it is unused by move, rotate, scale and the preview, and why. Not deleted, by the human's decision: `draftkit` is upstream code, and callers outside this subset may exist.
- **Alternatives considered:**
  - Delete both. Rejected by the human: possible upstream callers.
  - Make `is_modification_allowed` follow the Finding 12 rule. Not done: nothing calls it, so the change could not be tested through real use.
- **Tests added:** none for the helpers. In the same change: `tests/test_array.py`, `TestReopeningAFile`, "a copied array records its own changes, not its original's". It pins the Finding 9 side effect. The copy starts with no recorded changes; a change on the original does not reach the copy; a change on the copy does not reach the original. It passes now and fails when the pre-Finding-9 early return is put back (throwaway runner).
- **Regressions checked:** cad suite: 135 of 135 pass. takeoff suite (`npm test`): 143 of 143 pass.
- **Shares a cause with:** Finding 12 (the selection rule that replaced one helper).
- **Commit:** (human fills in)

### Finding 10: A circular array was wrong when its base was away from the origin or turned
- **Behaviour:** A circular array places copies in rings around a centre. The base is a 10 x 5 rectangle; rings are 50 apart (`RadialDistance`), copies 25 apart.
  - Base at (100,0,0): ring 1 copies sat at scattered distances from the axis (61.97 for one); all should sit at 50.
  - Centre at (30,40,0), same base: a ring 1 copy sat 90.24 from that centre; all should sit 44.72 from it.
  - Base at the origin, turned 90° about X: a ring 1 copy sat at z = -25; all should keep the base's z = 0.
  - Axis along X, base at (7,0,0) turned 30° about Z: a copy sat at x = 19.5; all should stay at x = 7.
  - With the base at the origin and not turned, the result was already correct. That is the only case the supplied tests use.
- **How found:** Reading `circ_placements` in `array.py`; confirmed by throwaway script (see the findings list). The rule was checked against upstream FreeCAD's source (see Decisions).
- **How confirmed:** `tests/test_array.py`, class `TestCircularArrayTurnsInWorldCoordinates`. Before the fix, all 5 tests failed with the numbers above. The one-ring test also failed: its copies did not match a polar array built on the moved base. After the fix all 5 pass.
- **Root cause:** The code turned each copy in the copy's own frame. It converted `Center` into that frame using only the ring offset, leaving out the base's position, and it did not convert the axis at all. That matches the world rule only when the base's frame is the world's, i.e. at the origin and not turned.
- **Fix:** `array.py`, `circ_placements`: each copy is the base moved by k x `RadialDistance`, then turned about `Center` and `Axis` in world coordinates (`npl.rotate(center, axis, angle, comp=True)`). That is how upstream FreeCAD and the local `polar_placements` read the same properties.
- **Alternatives considered:**
  - (2) Rings at exactly k x `RadialDistance` about `Center`, wherever the base is. Rejected by the human: a product change that departs from upstream.
  - (3) `Center` as an offset from the base. Rejected earlier (see Decisions): no comment or upstream code supports it.
- **Tests added:** `TestCircularArrayTurnsInWorldCoordinates`. Expected values come from distances to the axis and `Placement` products, not from the array code.
  - "an off-axis base rings at the moved base distance from the axis": base at (100,0,0), 3 circles. Every ring-k copy is exactly as far from the axis as the base moved by k x 50: 50 for ring 1, 0 for ring 2. All at z = 0.
  - "an off-origin centre is measured from that centre": centre (30,40,0). Ring 1 copies are 44.72 from it, ring 2 copies 50.
  - "a turned base keeps its height and each copy turns by its ring angle": base turned 90° about X. Every copy keeps z = 0, sits k x 50 from the axis, and its orientation is a turn of y x 360/n about Z applied to the base's.
  - "an axis along X keeps every copy in a plane across X": every copy at x = 7 and k x 50 from the X axis.
  - "one ring equals a polar array on the moved base": centre (30,40,0), base turned 30°. The ring's 12 copies equal, placement for placement, a 12-copy polar array whose base sits at (50,0,0) with the same turn.
- **Regressions checked:** Full suite: 140 of 140 pass. The four identity-base tests in `TestCircularArray`, and the zero and negative circle-count tests, pass unchanged.
  - Demo scene (`fixtures/demo_scene.py`), run before and after. Grid (`Count` 12) and fan (`Count` 6) are unchanged.
  - **Rings changed.** `Count` stays 22, the base stays at (1200,0,0), and the first ring copy stays at (300,0,0). Before, the other copies sat at scattered distances from the origin (13 distinct values from 300 to 3000; copy [2] at (638.859, -703.648, 0)). After, every ring 1 copy is 300 from the origin and every ring 2 copy 600 (copy [2] at (187.047, 234.549, 0)). The demo's base is off the axis, so its rings are 300 and 600, not 900 and 1800 (see Unresolved, ring collapse).
- **Shares a cause with:** none. The same frame mistake was already avoided in `polar_placements`.
- **Commit:** (human fills in)

## Decisions

- **Assessment A, wall height rule (decided by the human).** `height_source: "override"` means use `height_ft` exactly, 0 included. Anything else, including no `height_source`, means use the condition's height. Alternative: treat any `height_ft` as an override (the old behaviour), which cannot tell a cleared wall from a 0 ft wall.
- **Assessment A, the Finding 1 rule partly decides Finding 10; resolved by the Finding 10 decision below.** The Finding 1 rule stays as it is; older records are converted at load instead. The Finding 1 rule prices a wall with no `height_source` at its condition's height, even if it carries a `height_ft`. Files saved by the current half-built build hold exactly that record: they keep `height_ft` but lost `height_source` on save (Finding 2). How to read those files is the Finding 10 decision. Correction to an earlier wording of this note: the Finding 1 test with a leftover `height_ft` pins a wall explicitly marked `height_source: "condition"`, not one with no marker. That test stands whatever Finding 10 decides; only the "no marker" case is open.
- **Assessment A, how to read older wall records (Finding 10; Option 1 chosen by the human).** Read each wall the way the build that wrote it priced it. No height fields: follows the condition. `height_ft` > 0 with no marker: its own height. `height_ft` 0 with no marker: follows the condition. Unknown marker: read as absent, wall kept, with a note. Stored area that does not match the condition's height: kept, follows the condition, with a note naming what it will re-price to. Why: every number the estimator last saw stays, now and at the next re-price, for every record the half-built build could write, and no height is invented. Cost: a wall someone set to 0 in the half-built build comes back following its condition; its stored area was never 0, so no number moves.
  - Option 2 rejected (work out the height from stored area / stored length): it invents a "stated" height nobody typed, such as 8.73 ft from an old condition height, and that wall silently stops following its condition. Stored areas are rounded to 2 decimals, so it needs a tolerance, and a 0 LF wall has no answer.
  - Option 3 rejected (no marker always follows the condition, with a note): every 12 ft wall from the half-built build drops to its condition's height at the next re-price (360 SF to 300 SF at 10 ft). A note does not stop wrong material being ordered.
- **Assessment A, how reports name a height's source (Finding 8; set by the human).** Reports say "wall" or "condition". Stored records keep "override" / "condition". Alternative: report the stored value, which reads as jargon on a wall schedule.
- **Assessment A, units in the agent's measurement list (Finding 8).** `computed` and `height_ft` stay in feet, so the numbers an agent computes with keep one unit. `describe` follows the project's units, like the CSV. Alternative: convert every field, which changes what existing agent callers receive.
- **Assessment A, recalibration always re-prices from geometry (Finding 3; preferred by the human).** The shortcut that rescaled cached numbers is gone. Speed cost, measured on this development machine by throwaway script: 1,000 shapes x 20 corners, 1.3 ms per recalibration; 5,000 x 50, 9.1 ms; 20,000 x 50, 35.8 ms. That is below what a person notices, on sheets far denser than the demo project. Alternative: a per-role shortcut, rejected because it duplicates the pricer. Not checked: slower machines or the browser.
- **Assessment A, saved projects with a doubled imported scale (Finding 4; option (a) chosen by the human).** Leave them as saved and document it; the estimator re-sets the scale (see Unresolved). Option (b), flag them on load, rejected: detection is ambiguous. A correctly imported 1:100 is exactly twice 1:50, so "twice a standard ratio" flags good sheets as well as bad ones. Option (c), correct them on load, rejected: loading must never move a stored quantity.
- **Assessment B, an array and its base selected together (Finding 12; decided by the human).** Drop the base; the array's own move stays. Why: moving the array's own placement moves the whole pattern as one piece. Rotating the base alone turns each copy in place while the pattern stays on the world axes. The rule is narrow: a base is dropped only when its array is also in the selection. Previewing or moving a base alone stays allowed. Alternative: drop the array's own move. Rejected: a rotation would then turn each copy in place, not the pattern.
- **Assessment B, a polar array with 0 copies (Finding 6; decided by the human; assumption to confirm).** `NumberPolar` 0 derives no elements: `Count` 0, empty `PlacementList`, empty shape. This follows the spec: "an array that derives no elements has derived an answer". Alternative: 0 means "just the base", as upstream FreeCAD returns. To confirm with whoever owns the product.
- **Assessment B, where a circular array's centre and axis live (Finding 10; requested by the human, decided on evidence).** Rule: each copy is the base shifted by the ring radius, then turned about `Center` and `Axis` read in world coordinates. Evidence:
  - Upstream FreeCAD's `circ_placements` turns each copy with `rotate(center, axis, angle, comp=True)`, which reads the centre in world coordinates. That is the same call style as its `polar_placements`. Source: `https://raw.githubusercontent.com/FreeCAD/FreeCAD/main/src/Mod/Draft/draftobjects/array.py`, branch `main`, fetched 2026-12-05. A branch moves over time, so no commit was pinned; not checked against a tagged release.
  - Both array types share one `Center` property: "The 'Axis' passes through this point". Here `polar_placements` reads it in world coordinates (its own comment says so).
  - `AxisReference` supplies the centre and axis from another object's placement, in world coordinates.
  - The local code instead turns each copy in its own frame, after a hand-made frame conversion. A throwaway script showed it matches no single rule: world, centre-as-offset-from-base, or the whole pattern carried by the base placement. It matches the world rule only when the base is not turned about X or Y and sits at the origin.
  - Alternative: treat `Center` as an offset from the base. Rejected: no comment or upstream code supports it, and `polar_placements` does not read it that way.
- **Assessment B, a pending change left after a frozen-recompute cancel (decided by the human).** Option (b): fix the cause in the array's rebuild check (Findings 7 and 8), so no path can leave a pending `Placement` that blocks a needed rebuild. Done in Finding 8, and pinned by its frozen-recompute test, so the item has left Unresolved. Option (a) rejected: clearing pending changes on cancel fixes only the preview path, and abort, undo and reopen would keep the same hole.
- **Assessment B, chains of arrays (Finding 12; rule set by me, matches the human's expectation).** An object is dropped when any selected array is built on it, directly or through other arrays. With array2 on array1 on base, all three selected, only array2 is changed. Selected array2 plus base (array1 not selected) also drops the base: moving it would reach array2's copies through array1. Alternative: only direct bases. Rejected: array2 plus base would still be moved twice.
- **Assessment B, Finding 10: option (1), the world rule (chosen by the human).** Each ring-k copy is the base moved by k x `RadialDistance`, then turned about `Center` and `Axis` in world coordinates, as upstream does. **The human's first test spec was wrong, and was corrected before any test was written.** It assumed every ring-k copy sits exactly k x `RadialDistance` from the axis through `Center`, wherever the base is. A scratch check of the world rule showed upstream does not do that: with the base at (100,0,0) and R = 50, ring 1 sits at 50 but ring 2 sits at 0, not 100. The centre at (30,40,0) case had the same error (ring 1 at 44.72, not 50). The restated tests measure each ring against the base moved by k x R. Option (2), rings at exactly k x R about `Center`, rejected: a product change away from upstream.
- **Assessment B, `copy=True` keeps both (Finding 12; my choice, confirmed by the human).** When copying, the rule is not applied. The new array is still built on the original base, so nothing is applied twice, and the result is as before: a moved array copy and a moved base copy. Alternative: drop the base when copying too. Not chosen: it changes what a copy produces, and no double-apply calls for it.
- **Assessment B, scale keeps an array's base (Finding 12; on evidence, confirmed by the human).** See Finding 12, Alternatives (b). Alternative: one rule for every modifier. Rejected: it makes scale's result worse (the resize is lost).
- **Assessment B, a circular array of 0 or 1 circles (Finding 6; my reading, to confirm).** The property says "Number of concentric circles. The 'Base' object counts as one circle." So 1 circle is the base alone (`Count` 1). 0 circles is not even the base: `Count` 0, consistent with the polar decision above. Alternative: 0 also means "the base alone", as before and as upstream returns.
- **Assessment B, negative array counts (found with Finding 6; option (a) chosen by the human).** Any count below 0 is treated as 0: no elements, `Count` 0. This covers ortho `NumberX`/`NumberY`/`NumberZ`, polar `NumberPolar` and circular `NumberCircles`. Before, a throwaway script showed ortho −1 giving 0, but polar −1 and circular −1 giving 1, the base alone. Option (b) rejected: refusing a negative count when it is set would mean a check in `onChanged`, because the stand-in has no constrained integer property, and it would refuse values already stored in files. `Symmetry` is left as it is: a value below 1 is read as 1 (−2 gives 13 copies on the test array), which is upstream FreeCAD's `max(1, symmetry)`.
- **Assessment A, how a wall is cleared.** `clearWallHeight` removes `height_ft`. Alternative: write `null`. Both are distinguishable from 0; removing matches the saved file's "omit when empty" rule.

## AI suggestions rejected

- **Order of fixes after Finding 1.** Proposed: Finding 2, then Finding 7, then back to the damage order. Human changed it to Finding 2, then 6, then 10, then 7, so that older files are read correctly before copy is fixed, and the load step stops re-pricing zeros first.
- **Saved projects with a doubled imported scale (Finding 4).** Recommended option (b): flag on load any sheet marked "imported" whose scale is exactly twice a standard 1:R. Human chose (a), leave and document, because the detection gives false positives: a correct 1:100 is exactly twice 1:50. My recommendation had claimed such sheets "can be recognised"; that was wrong.
- **Assessment B, clearing pending changes on cancel (Finding 4).** The preview design I proposed had cancel always clear `props_changed` on the previewed objects and their dependents, as a safeguard. Human ruled: add it only if a test fails without it. No test failed, so it was not added. The frozen-recompute case that would have needed it was fixed at its cause instead (Finding 8).

## Unresolved

- **Assessment B: copying an object shares its Python handler's list of recorded changes with the original (Finding 16).**
  - The stand-in kernel's `copyObject` makes a shallow copy of the handler, so both handlers point at one list.
  - Copied Wire: they keep sharing it for good. After `copy.Closed = True`, the original's list reads `['Placement', 'Points', 'Closed', 'Closed']`.
  - Copied array: the copy's property set-up (about 21 entries) is appended to the original's list, if the original had one at copy time. Then the copy gets its own (Finding 9).
  - Effect found: extra rebuilds only. I traced the cases and found none where a needed rebuild is skipped, but not every case was tested.
  - Found by throwaway script while writing the Finding 13 test.
  - Next step, for the human to choose: (a) `copyObject` in `FreeCAD.py` gives the copy an independent handler. Real FreeCAD rebuilds a copy's handler from saved state, so it shares nothing; not checked in the C++. (b) Each Draft object's `attach` drops the inherited list before setting up properties. That covers Draft objects only.
  - Estimate: 20 min with tests.
- **Assessment B: a circular ring can collapse onto the axis when the base is off-axis. Known upstream behaviour; not a bug to fix (human's decision).** Under the world rule (Finding 10), ring k sits at the distance from the axis of the base moved by k x `RadialDistance`. That is k x `RadialDistance` only when the base sits on the axis. With the base at (100,0,0) and R = 50, the move goes toward the axis, so ring 2 lands on it: all its copies stack at (0,0,0), each turned differently. Pinned by "an off-axis base rings at the moved base distance from the axis". Next step: none in code. If the product wants rings measured from `Center` regardless of the base, that is option (2) in Decisions. Estimate: n/a.
- **Assessment B: scaling an array never scales the spacing between its copies (Finding 14).** An array has 2 copies, 50 apart, and its own placement at x = 100. It is scaled x2 about the origin, together with its base. The copies end at x = 200 and 250, each 8 wide; a true x2 would put them at 200 and 300. `scale` scales the array's position and the base's geometry, but never the array's intervals. Shown by a throwaway script on 2026-12-05. `TestScaleWithAnArrayAndItsBase` pins today's result. Not fixed, by the human's decision. It predates the preview feature. Whether scaling an array should scale its intervals (and its radial and tangential distances) is a product decision for the product owner. Next step: get that decision. If yes, scale the interval vectors and distances by the factor (uniform factors only), and update the pinning test. Estimate: 1 h including tests.
- **Assessment B: a preview session that is never committed or cancelled keeps the document's transaction open.** Every later session on that document is then refused. A plain `openTransaction` elsewhere would silently replace it. Known from the Finding 3 design; not tested. Next step: decide with the human whether the interactive tool guarantees an end (for example `try/finally`), or whether the session should offer a context manager. Estimate: 20 min.
- **Assessment B: objects created during an open session are removed by cancel.** Abort restores the document as it was at open. The preview itself creates nothing, so this matters only if other code adds objects mid-session. Known by reading `Document._restore`; not tested. Next step: confirm with the human that a session is modal. Estimate: 5 min.

- **Assessment A: the roll-up's `multiplier || 1` (Finding 11).** A 0 multiplier would bill at x1 if it ever reached the roll-up. Today the load-time repair stops it; not checked whether every other way a multiplier is set (the agent, editing) goes through the same guard. Next step: search every place a multiplier is written, and add a test if one bypasses the guard. Estimate: 20 min.

- **Assessment A: saved projects that imported a "1:R" scale before the Finding 4 fix still carry the doubled scale.** Their areas stay 4x and lengths 2x. Left as is by decision (see Decisions). They cannot be told apart reliably from correct sheets: a correct 1:100 is exactly twice 1:50. **What an estimator should do:** on any sheet whose scale was imported from a 1:R header before this fix, set the scale again (pick the label, import again, or calibrate). Re-setting re-prices the sheet from its geometry (Finding 3). Next step: say this in the release notes. Estimate: 10 min.

- **Assessment A: `commit_measurement` does not check the `height_ft` value.** A negative or non-numeric `height_ft` is stored as the wall's own height and priced at 0 ft, a quietly substituted number. It also marks a floor or a count with a height if given one. Known by reading `api.js`; not tested. Next step: run `height_ft` through the same check as `set_measurement_height` (it is in feet, so without the unit conversion), and refuse it on non-wall roles. Estimate: 20 min.

- **Assessment A: the canvas readout in metric.** `describeShape` now takes the project's units; the canvas (not in this repository) must pass them. Not checked. Next step: whoever owns the canvas passes `{ units }`. Estimate: 5 min there.

- **Assessment A: wall overrides were lost on copy.** Resolved by Finding 7.
- **Assessment A: a misspelled `height_source` in a file dropped the whole wall on load.** Resolved by Finding 10: the wall is kept, the value is read as absent, and a note names it. Test: "a misspelled height marker no longer drops the wall; it is read as no marker, with a note".
- **Assessment A: a wall with its own height whose stored area differs from length x that height loads with no note.** Example: a 12 ft wall stored at 300 SF instead of 360 SF would move at its next re-price without warning. Known by reading `migrateWallHeight`; not tested. Next step: extend the stale-area note to override walls, if the human wants it. Estimate: 15 min.
- **Assessment A: a null measurement in a file stops the project loading** (Finding 12). Known from a throwaway script. Next step: drop it with a note, like other malformed measurements. Estimate: 15 min.
