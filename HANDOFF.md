# Handoff

Folder names: the spec's `assessment_opentakeoff` is `takeoff/` here (Assessment A), and
`assessment_freecad` is `cad/` (Assessment B). Finding numbers match `WORKLOG.md`, which
has the full record of each one. "A3" means Assessment A, Finding 3.




## Summary

**Assessment A (takeoff).** I found the per-wall height feature half-built: a wall set to 0 ft was still priced at its condition's height, and saving, copying and the reports each lost or misread a wall's own height. While working through it I also found that recalibrating a sheet and importing a scale could give floor areas up to 4x wrong, which matters most because people order material from these numbers. I fixed ten findings, each with a test written to fail first, and the suite went from 98 to 143 tests, all passing. Six smaller items are left, and each is written up under Unresolved with a next step.

**Assessment B (cad).** The preview session didn't do what the spec asked: moves stacked instead of replacing each other, commit saved something different from what was shown, and undo went back to the preview rather than to before it. Arrays also kept stale copies in several cases. I fixed thirteen findings, each with a test, and documented one more (B13, two unused helpers) without changing it. The suite went from 75 to 140 tests, all passing. One item is left open on purpose: whether scaling an array should also scale the spacing between its copies is a product decision, so I've logged it rather than guessed.



## Findings

Grouped by assessment, worst damage to the numbers first. Each entry: what was wrong,
how it was found and confirmed, the cause, the fix, the proof and the commit. "Failing
test first" means the test was written from the spec, run, and seen to fail before the fix.

### Assessment A - takeoff

A **condition** is a finish such as "P-2 painted gypsum". Its walls take its height
unless they state their own. `height_source` is the field that says which.

**A1. A wall set to 0 ft was priced at its condition's height.** Commit 581c7cf.
- A 30 LF wall set to 0 ft showed 270 SF (30 x 9 ft). It should show 0 SF. Raising the condition to 14 ft took it to 420 SF.
- Found by reading code. Confirmed: 4 of 5 new tests failed first.
- Cause: "no height of its own" was spelled as 0, so a real 0 fell back to the condition.
- Fix: `wallHeightFt` in `pricing.js` follows `height_source`, so "override" uses `height_ft` exactly, 0 included. Clearing a height now removes `height_ft` instead of writing 0.
- Proof: `test/wall-height.test.js`.

**A2. Save and reload lost where a wall's height came from.** Commit 08800c7.
- A 12 ft wall reloaded without `height_source`. A condition change to 10 ft then moved it from 360 SF to 300 SF. Three walls totalling 630 SF came back as 900 SF after two save/load cycles.
- Found by reading code. Confirmed: 3 new tests failed first.
- Cause: the list of saved fields (`SHAPE_KEYS`) predates the feature and was never updated.
- Fix: added `height_source` to that list in `document.js`.
- Proof: `test/wall-height.test.js`, round trips through JSON text.

**A3. Recalibrating through the agent got floor areas and run lengths wrong.** Commit 88c9e05.
- Recalibrating is resetting a sheet's scale. Going from 0.1 to 0.2 ft/px doubles every length. A 20 x 10 ft floor went from 200 SF to 400 SF; it should be 800 SF. A run of 40 LF plus 10 ft of rise and drop showed 100 LF; it should be 90 LF.
- Found by reading code. Confirmed by script, then by 2 new tests failing first.
- Cause: a shortcut scaled every cached number by the length ratio. Areas grow with its square, and vertical legs do not grow at all.
- Fix: removed the shortcut in `recalibrate.js`. Every shape is re-priced from its geometry.
- Proof: `test/recalibrate.test.js`, every role compared with a fresh pricing.

**A4. A scale imported from a file's "1:R" header was twice the real scale.** Commit 6e9d1ba.
- A 10 m x 5 m room on a 1:50 plan measured 2152.78 SF via the import. Picked from the list, the same scale gives 538.20 SF (50 m2): the import gave 4x the area. The imported scale also read back as "1:100".
- Found by reading code. Confirmed by script, then by 5 new tests failing first.
- Cause: the import divided by paper points per inch (72), not image pixels per inch (144).
- Fix: `scaleFromRatio` in `scale.js` uses the same helper as the list of standard scales.
- Proof: `test/scale.test.js`. Projects saved with the bad scale are not corrected (see Unresolved).

**A5. Deleting a cut-out after a recalibration put back the old-scale area.** Commit 7b8aaf3.
- A cut-out is a hole cut into a floor. It keeps a copy of the floor's pre-cut numbers so it can be undone. A 400 SF floor was recalibrated from 0.1 to 0.2 ft/px and its cut-out deleted. It came back at 400 SF; it should be 1600 SF.
- Found by reading code. Confirmed by script, then by 3 new tests failing first.
- Cause: the saved copy's geometry is fixed, but its quantities depend on the scale, and they were never re-priced.
- Fix: `repriceSheet` re-prices that copy from its own geometry at the new scale.
- Proof: `test/recalibrate.test.js`.

**A6. A wall priced at 0 SF was re-priced every time the project loaded.** Commit 60ab453.
- Before A2 was fixed, this turned a 0 ft wall into 270 SF on reload.
- Found by reading code. Confirmed: 2 new tests failed first (2 walls re-priced; should be 0).
- Cause: the load-time repair treated a 0 SF wall as never priced.
- Fix: `needsMetrics` in `pricing.js` re-prices a wall only when it has no stored area, as floors already did.
- Proof: `test/wall-height.test.js`.

**A7. Copy, paste and duplicate lost a wall's own height.** Commit f1607cf.
- A 12 ft wall pasted onto a sheet at twice the scale came out at 540 SF (60 LF x 9 ft). It should be 720 SF (60 LF x 12 ft). A duplicated 12 ft wall showed 270 SF instead of 360 SF.
- Found by reading code. Confirmed: 3 new tests failed first.
- Cause: copy carried `height_ft` only when nonzero, and never carried `height_source`.
- Fix: one helper in `editing.js`, used by copy and paste, carries both, 0 included. Length is still re-measured on paste.
- Proof: `test/wall-height.test.js`.

**A8. Reports quoted a different height from the one the area was priced at.** Commit b6b7ad6.
- A 30 LF wall at its own 0 ft showed "30, 9, 0" in the CSV wall schedule. The agent's `list_measurements` gave 9 ft for a 12 ft wall. No report said where a height came from.
- Found by reading code. Confirmed: 5 new tests failed first.
- Cause: each report kept its own copy of the old rule "a wall's height is its condition's".
- Fix: one function, `wallHeightUsed`, gives the priced height and its source ("wall" or "condition"). The readout, line-by-line breakdown, CSV and agent all read it.
- Proof: `test/wall-height.test.js` checks that length x height = area on each surface.

**A9. The agent could not set a wall to 0 ft, and accepted some bad heights.** Commit e3ed02b.
- `set_measurement_height` refused 0. A blank height was stored as 0 ft, and `true` as 1 ft.
- Found by reading code. Confirmed: 4 new tests failed first.
- Cause: the checks asked "is this truthy", which rejects 0 and lets `Number()` convert anything else.
- Fix: one input check in `api.js` refuses missing, blank, negative and non-numeric values with a clear error, and accepts 0. Metres go through `units.js`.
- Proof: `test/wall-height.test.js`.

**A10. Older files had no agreed reading for a wall's height.** Commit 6cedf59.
- A 12 ft wall from a half-built-build file loaded at 360 SF, then dropped to 300 SF at the next condition change. A misspelled marker dropped the whole wall on load.
- Found by comparing with the spec ("an older project loads without its numbers moving"). Confirmed: 4 new tests failed first.
- Cause: three kinds of file exist (pre-feature, half-built, current), and the loader read them all as current.
- Fix: `migrateWallHeight` in `document.js` reads each wall the way the build that wrote it priced it, and adds a note when something is off. See Assumptions.
- Proof: `test/wall-height.test.js`. The demo project re-saves byte-identical (script).

### Assessment B - cad

A **placement** is an object's position plus rotation. A **Draft Array** derives a list
of placements from a base object; `Count` and `PlacementList` are its **derived state**.
A **recompute** is the document's rebuild of changed objects. A **transaction** is one
undoable step; it takes a snapshot of the document when it opens.

**B2. Commit wrote a different result from the one shown.** Commit 9ecf081.
- A previewed move of 10 was committed as 20. A previewed 90° turn was committed as 180°.
- Found by reading code. Confirmed by script, then all 4 new tests failed first.
- Cause: commit applied the transformation again on top of the preview.
- Fix: commit writes no placement. It recomputes and closes the session's transaction (done with B3).
- Proof: `TestWhatIsCommittedIsWhatWasShown`, compared with no tolerance.

**B1. Each new preview was added on top of the last one.** Commit 24ba123.
- Two previewed moves of 10 showed a move of 20. A move of 10, then a move of 0, stayed at 10 instead of going back.
- Found by reading code. Confirmed by script, then all 4 new tests failed first.
- Cause: each new transformation was applied to the current placement, which already held the last preview.
- Fix: `set_transform` applies the transformation to the placement each object had when the session opened.
- Proof: `TestASessionHoldsOneTransformation`. A move of 0 gives back the original exactly.

**B12. Moving an array together with its base moved it twice.** Commit 8e5e8ef.
- With an array (copies 50 apart) and its base both selected, a move of 10 put the copies at (20,0,0) and (70,0,0); they should be at (10,0,0) and (60,0,0). A 90° rotation turned each copy 180°.
- Found and confirmed by script, then 7 new tests failed first.
- Cause: the move and rotate commands treated every selected object as independent, but an array's copies follow its base.
- Fix: `filter_objects` in `utils.py` drops an object when a selected array is built on it. Scale opts out (see Decisions).
- Proof: `TestAnArrayAndItsBaseSelectedTogether`, `TestAChainOfArraysSelectedTogether`, `TestPreviewOfAnArrayAndItsBase`.

**B10. A circular array was wrong when its base was off the origin or turned.** Commit f9f8b00.
- A circular array puts copies in rings around a centre. With the base at (100,0,0) and rings 50 apart, a ring 1 copy sat 61.97 from the axis; it should be 50. With the base turned 90° about X, a copy sat at z = −25 instead of 0.
- Found by reading code. Confirmed by script, then all 5 new tests failed first.
- Cause: each copy was turned in its own frame, with the centre only partly converted. This matched the world rule only for a base at the origin, not turned, which is the only case the supplied tests used.
- Fix: `circ_placements` turns each copy about `Center` and `Axis` in world coordinates, as upstream FreeCAD and `polar_placements` do.
- Proof: `TestCircularArrayTurnsInWorldCoordinates`. It covers an off-axis base, an off-origin centre, a turned base and an axis along X. It also shows one ring equals a polar array on the moved base.

**B7. An array moved in the same recompute as its base ignored the base's move.** Commit f49b41b.
- The array was moved right 100 and its base up 9. The copies showed at (100,0,0); they should be at (100,0,9).
- Found by reading code. Confirmed by script, then 2 new tests failed first.
- Cause: the array skips rebuilding when only its own placement changed, without noticing its base also changed.
- Fix: `Array.execute` skips only when its stored result still matches what its inputs give.
- Proof: `TestDerivedStateFollowsTheBase`.

**B8. After an abort or undo, an array ignored its base's next move.** Commit f49b41b (same fix as B7).
- After an aborted array move, the base was moved up 9. The copies stayed at z = 0; they should be at 9.
- Found and confirmed by script, then 3 new tests failed first.
- Cause: abort and undo restore properties, but not the array's list of pending changes. That stale list caused the same skip as B7.
- Fix: as B7. The skip now trusts the stored result, which undo does restore.
- Proof: `TestDerivedStateFollowsTheBase`.

**B6. An array changed to zero copies kept showing its old ones.** Commit d594e3e.
- An ortho array (a grid) of 2 x 2 set to `NumberX` 0 still showed `Count` 4 and 4 copies. Polar (copies around a centre) and circular (copies in rings) arrays with 0 showed 1.
- Found by reading code. Confirmed: 7 of 9 new tests failed first.
- Cause: an empty result was read as "nothing to do", so nothing was written.
- Fix: `buildShape` in `draftlink.py` always writes `Count`, `PlacementList` and the shape. Polar and circular return no copies for 0.
- Proof: `TestAComputedZeroIsAnAnswer`.

**B15. A negative polar or circular count showed the base alone.** Commit 059431f.
- Polar and circular with −1 showed `Count` 1. Ortho with −1 already showed 0.
- Found by script while checking B6. Confirmed: 5 checks failed first.
- Cause: the B6 check tested for exactly 0.
- Fix: `array.py` treats any count of 0 or below as no copies.
- Proof: `TestAComputedZeroIsAnAnswer`, including after save and reopen.

**B3. Undo after a commit returned to the preview, not to before the session.** Commit 9ecf081.
- After a committed move of 10, undo left the object at 10. It should be at 0.
- Found by reading code. Confirmed: 3 of 6 new tests failed first.
- Cause: the undo snapshot was taken at commit, after the preview had moved things.
- Fix: the session opens its transaction when it opens. Commit closes it and cancel aborts it. A session refuses to open while another transaction is open.
- Proof: `TestACommittedSessionIsOneUndoStep`.

**B4. Cancel left objects downstream of the preview wrong.** Fixed by 9ecf081; tests in 2aa6270.
- After a cancelled preview of a base, its array still listed copies at z = 9 until a later recompute.
- Found by reading code; confirmed by script.
- Cause: the old cancel wrote back only the previewed objects' placements, not their arrays.
- Fix: none needed in this step. Since B3, cancel aborts the transaction, which restores the whole document.
- Proof: `TestCancelRestoresTheDocumentExactly`. All 5 pass on the fixed code. With the old cancel put back, 2 of them fail. This shows the tests can catch the bug.

**B5. A group given alone did not preview its contents.** Commit c3258d6.
- Given a group alone, the preview moved the group's own placement and left its contents in place. Given `[group]`, it moved the contents and the group too.
- Found by reading code. Confirmed: 3 of 4 new tests failed first.
- Cause: only the list path expanded groups, and both paths moved groups themselves.
- Fix: `preview.py` wraps a single object into a list, then moves contents only, as Draft `move` does.
- Proof: `TestOneObjectIsASetOfOne`.

**B11. A polar array of one copy over less than a full turn crashed.** Commit f738b9e.
- One copy over 180° raised "float division by zero" when created or edited to 1.
- Found and confirmed by script, then 3 new tests failed first.
- Cause: the copies are spaced at angle / (number − 1), which divides by zero when there is one copy.
- Fix: `polar_placements` returns the base alone for one copy, as upstream FreeCAD does.
- Proof: `TestPolarArray`.

**B9. Reopening a file kept an array's pending changes from before the save.** Commit b20596b.
- After an aborted array move, save and reopen, the array still carried `['Placement']`. Since B8 this moves no number.
- Found by reading `array.py` against `base.py`. Confirmed: 1 new test failed first.
- Cause: `Array.onDocumentRestored` returned early without calling the base class, which clears the list.
- Fix: call the base class first, as upstream FreeCAD does.
- Side effect, fixed and tested: copying an object runs the same method, so a copied array now ends up with a change list of its own instead of sharing its original's. Pinned by "a copied array records its own changes, not its original's" (added in a33b4a4), which fails with the old code put back. What is left of the sharing is B16.
- Proof: `TestReopeningAFile`.

**B13. Two selection helpers are unused.** Commit a33b4a4.
- `is_modification_allowed` and `dependents_of` in `utils.py` have no callers. No user-visible effect.
- Fix: a comment on each says why it is unused. They are not deleted, by my decision: other upstream code may call them.
- The same commit adds a test that a copied array records its own changes ("a copied array records its own changes, not its original's"). It fails when the pre-B9 code is put back.

B14 (scale ignores spacing) and the remainder of B16 (copy shares a change list during the copy, and for wires for good) are not fixed; see Unresolved.



## Root causes

The one-line cause of each is in its entry above. Shared causes:

- **Zero read as "missing"** (A1, A6, A7, A9; B6, B15). The code assumed 0 could never be a real value. The spec makes 0 a real height, a real area and a real count.
- **A new field not carried everywhere** (A2, A7, A8). The record gained `height_source`, but saving, copying and reporting still worked from the old fields.
- **A second copy of a rule that drifted** (A3, A4, A8). A recalibration shortcut, a scale formula and four report fallbacks each copied logic from elsewhere and got it wrong. Each fix removed the copy.
- **Cached numbers not re-priced** (A3, A5). A quantity is a cache of geometry x scale. Recalibration missed the cut-out's saved copy.
- **Starting from the current state instead of the original** (B1, B2, B3). The preview applied, committed and snapshotted from wherever objects were at that moment.
- **Pending changes outliving the state they describe** (B4, B7, B8, B9). The array's rebuild check trusted a list that abort, undo and reopen do not reset.

Look alike, different cause: B7 and B12 both leave an array's copies in the wrong place
after a move. B7 is a skipped rebuild. B12 is the move reaching the copies twice.



## Feature implementation

**Assessment A - per-wall height**

- *In place:* walls had `height_ft` and `height_source`. Pricing ignored `height_source` and treated 0 as no height. `clearWallHeight` and the agent's `set_measurement_height` existed.
- *Implemented:* a stated height of 0 means 0 SF (A1). Clearing returns a wall to its condition (A1). Save and load (A2), copy and paste (A7), all reports (A8), the agent (A9) and older files (A10) all handle the wall's own height.
- *Parts reached:* pricing, which decides the height; save/load; editing (copy, paste, clear); four reports; the agent surface. Recalibration and condition changes needed no change of their own, because they go through pricing.
- *Not implemented:* height checks in `commit_measurement`. A note for own-height walls with a stale stored area. Metric units in the canvas readout, which is not in this repository. See Unresolved.

**Assessment B - previewable placement**

- *In place:* `PreviewSession` in `preview.py` with `set_transform`, `commit` and `cancel`, each part-built.
- *Implemented:* one transformation per session (B1). Commit is exactly what was shown (B2). One undo step back to before the session (B3). Cancel restores the document exactly (B4). One object behaves like a set of one, groups included (B5). An array and its base selected together move once (B12).
- *Parts reached:* `preview.py`; the stand-in kernel `FreeCAD.py`, to read whether a transaction is open; `utils.py` selection filtering (B12); `array.py`, so arrays downstream of a preview are right after it ends (B7, B8).
- *Not implemented:* nothing guarantees a session is ended, and objects created during a session are removed by cancel. See Unresolved.



## Changes made

Grouped by intent. Findings name the files.

- **One rule for a wall's height** (A1, A8): `pricing.js` decides it; every report reads it.
- **Carry the wall's own height everywhere** (A2, A7, A10): `document.js` save, load and older-file reading; `editing.js` copy and paste.
- **Zero is a value** (A6, A9, B6, B15): `pricing.js`, `api.js`, `draftlink.py`, `array.py`.
- **Re-price from geometry, one formula** (A3, A4, A5): `recalibrate.js`, `scale.js`.
- **Preview session** (B1-B5): `preview.py`, plus one read-only attribute in `FreeCAD.py`.
- **Array derived state** (B7, B8, B9, B10, B11): `array.py`.
- **Selection** (B12, B13): `utils.py`, `scale.py`.

Changed without being asked:
- `set_condition_height` now refuses the same bad values as wall heights (A9). Before, a blank set every following wall to 0 SF.
- In a metric project, the agent's readout text is now in metres for every shape (A8). Before, it was always SF and LF.
- `FreeCAD.py` gained `Document.HasPendingTransaction`. Real FreeCAD has the same attribute.
- Previewing `[group]` no longer moves the group's own placement (B5).
- With an array and its base both selected, move and rotate no longer touch the base (B12).



## Verification

**How to run:** `cd takeoff && npm test`; `cd cad && python3 run_tests.py`.

| Suite | At start | At end |
| --- | --- | --- |
| takeoff | 98 | 143, all pass |
| cad | 75 | 140, all pass |

Both end counts were re-run for this handoff. The start counts are what each suite
printed before any change ("Ran 75 tests" for cad).

- **Supplied tests:** they still all pass. They missed what the bugs depended on. No test passed the old scale to recalibration, so the faulty shortcut never ran (A3). Circular arrays were tested only with the base at the origin (B10). The preview's commit tests checked only that the session ended and what it selected, not the placements. Its cancel tests checked that objects went back, not their arrays.
- **Tests I added:** each finding's entry names its tests. Each was written from the spec and run before the fix. Guards that passed before and after are labelled as guards in the worklog.
- **Mutation checks:** the B4 cancel tests passed on arrival, because B3 had already fixed the cause. To show they can fail, the old cancel was put back in a throwaway runner: 2 of 5 failed. The copied-array test added in the B13 commit (it pins a B9 side effect) fails when the pre-B9 code is put back.
- **Manual experiments:** throwaway scripts confirmed A3, A4 and A5, and most of the B list before any change (2026-12-05; B9 and B13 were found by reading only). They were not kept. The A3 speed cost was timed: 20,000 shapes x 50 corners re-prices in 35.8 ms on this machine.
- **A test spec corrected by evidence (B10):** my first spec for the circular tests said every ring-k copy sits exactly k x `RadialDistance` from the axis, wherever the base is. A scratch check of the world rule showed upstream does not do that. With the base at (100,0,0) and radius 50, ring 2 sits at 0, not 100. The spec was corrected before any test was written. The tests now measure each ring against the base moved by k x radius.
- **Independent calculations:** expected numbers come from geometry worked by hand, not from the code: 20 x 10 ft at double scale = 800 SF; 10 m x 5 m = 50 m2 = 538.20 SF. The B10 rule and `HasPendingTransaction` were checked against upstream FreeCAD's source (`main` branch, fetched 2026-12-05, no commit pinned). Upstream's `onDocumentRestored` and `polar_placements` were also fetched and checked (`main` branch, 2026-12-05), for the B9 and B11 fixes.



## Regressions considered

Cleared:
- The demo project loads, prices and re-saves byte-identical after A1, A2 and A10.
- A wall drawn before its sheet had a scale (stored 0 SF) is no longer re-priced on load (A6). It is priced once the scale is set: 75 SF. Pinned by a test.
- A recalibration there and back gives the original numbers (A3).
- Floors gain no height fields on copy (A7).
- The cad demo scene's counts are unchanged (12, 6, 22) after B9. They also ran after B7.
- **The demo scene's rings changed with B10, as intended.** `Count` stays 22, the base stays at (1200,0,0) and the first ring copy stays at (300,0,0). Before, the other copies sat at scattered distances from the origin, from 300 to 3000. After, ring 1 copies are all 300 from the origin and ring 2 copies all 600.
- Scale with an array and its base gives the same result as before (B12). Pinned by `TestScaleWithAnArrayAndItsBase`.
- A base selected alone, and `copy=True`, behave as before (B12).
- Moving only an array still skips the rebuild (B7). Pinned by a test that counts rebuilds.

Real behaviour changes are listed under Changes made. Not checked:
- Rebuild cost after B7 (not timed).
- Real FreeCAD's undo behaviour for pending changes (B8).



## Unresolved

| Item | How we know | Next step | Estimate |
| --- | --- | --- | --- |
| A circular ring can collapse onto the axis when the base is off-axis. Base at (100,0,0), radius 50: all of ring 2 stacks at (0,0,0). | Known upstream behaviour under the world rule (B10); pinned by a test. Not a bug to fix, by my decision. | None in code. Rings measured from `Center` whatever the base would be a product change. | n/a |
| **B14.** Scaling an array x2 does not scale its spacing: copies end at x = 200 and 250, not 200 and 300. | Script; today's result is pinned by `TestScaleWithAnArrayAndItsBase`. | A product decision. If yes, scale spacing for uniform factors and update that test. | 1 h |
| **B16 (remainder).** A copied array now gets its own change list (see B9). Still shared: while an array is copied, about 21 set-up entries are added to the original's list; a copied wire shares its original's list for good (after `copy.Closed = True` the original reads `['Placement', 'Points', 'Closed', 'Closed']`). | Script, re-run on the current code for this handoff. Only extra rebuilds seen; not every case tested. | Choose: copy the handler independently in `FreeCAD.py`, or reset the list in each `attach`. | 20 min |
| A preview session never ended keeps the transaction open; later sessions are refused. | Design of B3; not tested. | Decide: `try/finally` in the tool, or a context manager on the session. | 20 min |
| Objects created during an open session are removed by cancel. | Reading `Document._restore`; not tested. | Confirm a session is modal. | 5 min |
| **A11.** A 0 multiplier would be billed at x1 if it reached the roll-up (`multiplier \|\| 1`). | Reading. Load-time repair stops it; other write paths not checked. | Search every place a multiplier is set; test any that skip the guard. | 20 min |
| **A12.** A file with a `null` measurement cannot be opened. | Script. | Drop the entry with a note. | 15 min |
| `commit_measurement` stores a negative or non-numeric `height_ft` as 0 ft, and puts heights on floors. | Reading `api.js`; not tested. | Reuse the A9 check; refuse heights on non-walls. | 20 min |
| An own-height wall whose stored area does not match length x height loads with no note. | Reading `migrateWallHeight`; not tested. | Extend the A10 note, if wanted. | 15 min |
| Projects saved with a doubled imported scale (A4) stay 4x. | By decision (see Assumptions). | Release note: re-set the scale on those sheets. | 10 min |
| Canvas readout in metric needs the canvas to pass `{ units }`. | Not in this repository; not checked. | Canvas owner passes it. | 5 min |



## Assumptions

Decided where the spec was silent. Who decided is in brackets.

- **A, wall height rule** (me): `height_source: "override"` uses `height_ft` exactly, 0 included; anything else follows the condition. Alternative: any `height_ft` is an override, which cannot tell a cleared wall from a 0 ft wall.
- **A, older files (A10)** (me, option 1 of 3): read each wall the way the build that wrote it priced it. No marker and `height_ft` > 0 means an override; 0 or no `height_ft` means it follows the condition. A stale area is kept, with a note. Option 2, work out the height from area / length, was rejected: it invents a height nobody typed. Option 3, always follow the condition, was rejected: 12 ft walls drop to 300 SF at the next change. **Confirm before shipping.**
- **A, report wording** (me): reports say "wall" / "condition"; files keep "override" / "condition".
- **A, agent units** (Claude proposed; I accepted): `computed` and `height_ft` stay in feet; the readout text follows the project's units.
- **A, recalibration** (me): always re-price from geometry; speed measured (see Verification).
- **A, doubled imported scales** (me, option a): leave saved projects as they are and document it. Flagging them on load was rejected: a correct 1:100 is exactly twice 1:50, so good sheets would be flagged too. Correcting them on load was rejected: loading must not move a stored quantity.
- **B, array and base selected together** (me): drop the base, keep the array's move, so a rotation turns the pattern as one piece. Chains drop every base below a selected array (Claude, matched my expectation). `copy=True` keeps both (Claude, confirmed by me). Scale keeps the base, on evidence: dropping it loses the resize (confirmed by me).
- **B, zero and negative counts** (me): any polar, ortho or circular count of 0 or below derives no copies, `Count` 0. **This differs from upstream FreeCAD on purpose.** Upstream returns the base alone (`Count` 1) for polar 0 and circular 0. The spec says "an array that derives no elements has derived an answer", so 0 copies is 0. Treating negatives as 0 keeps −1 and 0 consistent; refusing them on entry would reject values already in saved files. `Symmetry` below 1 still reads as 1, as upstream. **Confirm with the product owner.**
- **B, circular 1 circle** (Claude's reading, to confirm): "The 'Base' object counts as one circle", so 1 circle is the base alone and 0 circles is nothing.
- **B, pending changes after cancel** (me): fix the cause in the array's rebuild check (B8), not by clearing the list on cancel, which would fix only the preview path.
- **B10, circular frame** (me, option 1; Claude recommended it): copies turn about `Center` and `Axis` in world coordinates, as upstream does. Rejected: (2) rings at exactly k x radius about `Center` wherever the base is, a product change; (3) `Center` as an offset from the base, which nothing in the code or upstream supports. This moves the demo scene's rings (see Regressions considered).



## Confidence

| Claim | Confidence | Why |
| --- | --- | --- |
| A 0 ft wall prices at 0 SF on every path (price, save, load, copy, report, agent) | High | Each path has a test that failed first. |
| Older files load without their numbers moving | Moderate | Holds for every record the half-built build could write that we listed. Own-height walls with a stale area get no note. |
| Recalibration and imported scales are correct | High | Checked against hand calculations and a fresh pricing for every role. Old projects with a doubled scale are not corrected. |
| Preview: one transform, exact commit, one undo step, exact cancel | High | Exact comparisons, no tolerance. The cancel tests were shown to catch the old code. |
| Arrays rebuild whenever their inputs need it | Moderate | Tested for move, reshape, abort, undo, frozen recompute and reopen. Real FreeCAD's undo was not checked. The rest of B16 may cause extra rebuilds. |
| Zero/negative counts give 0 copies | High that the code does it; the rule itself needs product sign-off | Differs from upstream on purpose. |
| Circular arrays follow the world rule | High | Tested with an off-axis base, an off-origin centre, a turned base and an X axis, and against a polar array. Checked against upstream source, not against a running FreeCAD. |


## AI and tools

I used Claude Code (in VS Code) for most of the hands-on work, and Claude in a separate chat to plan the approach, review its output and write its prompts. I set the working rules in `CLAUDE.md`: one finding at a time, a failing test before any fix, no editing existing tests without saying why, treat zero as a real value, and log everything in `WORKLOG.md`. I ran every commit myself.

**What I used it for.** Reading both codebases and explaining them to me (placements, `comp=True` vs `comp=False`, how undo and recompute work). Writing throwaway scripts to confirm each suspected bug with real numbers before touching code. Writing the failing tests, then the fixes, then running the full suites. Keeping the worklog that this handoff is built from.

**Where it was a clear win.**
- Before fixing B2 (commit wrote twice), it tested the fix alone in a scratch script and showed undo would then do nothing at all, which is worse than before. So B2 and B3 went in together instead of shipping a regression.
- When the B4 cancel tests passed on the first run, it put the old cancel code back to prove the tests could actually fail. Two of five did.
- It checked behaviour against upstream FreeCAD's source instead of guessing (B9, B10, B11, and `HasPendingTransaction`).

**What I rejected or changed.**
- It proposed clearing pending changes on every cancel as a safeguard. I said only if a test fails without it. None did, and the real cause was fixed properly in B8 instead.
- For old projects with a doubled imported scale, it recommended flagging them on load. I rejected that because a correct 1:100 is exactly twice 1:50, so the flag would hit good sheets too.
- I made the product calls myself: the wall-height rule, how to read older files, 0 and negative array counts meaning no copies (different from upstream), and dropping the base when an array and its base are both selected.
- **One mistake of mine it caught:** my test spec for B10 assumed circular rings always sit at k x the radius from the centre. Its scratch check showed upstream FreeCAD doesn't work that way. I corrected the spec before any test was written.

**What I verified independently.** Every code fix started from a test that failed for the right reason (B4's tests passed on arrival because B3 had already fixed it; they were mutation-checked instead), with before and after numbers in the worklog. Expected values in the tests were worked out by hand or by a second method (geometry, placement products), not read back from the code. I re-ran both suites after every change and checked that each commit actually contained what its message said. The mislabelled commit e91fb46 was caught when this handoff was checked against the code; the real fix is f9f8b00.

This handoff was drafted with Claude from WORKLOG.md and the git history; I reviewed and edited it, and checked its claims against the worklog and tests.


## Anything else

- **Commit e91fb46's title is misleading.** It reads "circular copies turn about the centre in world coordinates". It only filled in a commit hash in `WORKLOG.md` (Finding 11's). The real B10 fix is f9f8b00. `WORKLOG.md` records this under B Finding 10.
- **Known upstream behaviour, documented, not changed:** a circular ring can collapse onto the axis when the base is off-axis (see Unresolved).
- `cad/` mixes real upstream FreeCAD code with pure-Python stand-ins; `cad/README.md` says which is which. `FreeCAD.py` is a stand-in, so behaviour that depends on it (undo, copy) may differ from real FreeCAD.
- A question for the team: should scaling an array scale its spacing (B14)? Also, can a preview session be left open, or is it always modal?
