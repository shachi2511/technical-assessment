// Per-wall height (the feature). The rule:
//   height_source "override"  -> the wall is priced at its own height_ft,
//                                exactly, 0 included.
//   anything else             -> the wall is priced at its condition's height
//                                (this includes a record with no height_source).
// "No height of its own" and "a height of zero" are different states.

import test from "node:test";
import assert from "node:assert/strict";
import { priceShape, wallHeightFt } from "../src/pricing.js";
import { setWallHeight, clearWallHeight, changeConditionHeight } from "../src/editing.js";

const sheet = { sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 };
const cond = { id: "c-wall", finish_tag: "P-2", height_ft: 9 };

// 300 px at 0.1 ft/px = 30 LF. At the condition's 9 ft that is 270 SF.
const wall = (over = {}) => {
  const s = {
    id: "w", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], ...over,
  };
  return { ...s, computed: priceShape(s, sheet.dims, sheet.feet_per_px, cond) };
};

test("a wall overridden to 0 ft has 0 SF of wall but keeps its full length", () => {
  const w = setWallHeight(wall(), 0, sheet, cond);
  assert.equal(w.height_source, "override");
  assert.equal(w.computed.area_sf, 0, "a stated 0 ft must not fall back to the condition's 9 ft");
  assert.equal(w.computed.perimeter_lf, 30, "the length still counts, for the base along it");
  assert.equal(wallHeightFt(w, cond), 0);
});

test("a wall overridden to a nonzero height ignores its condition's height", () => {
  const w = setWallHeight(wall(), 12, sheet, cond);
  assert.equal(w.computed.area_sf, 360); // 30 LF x 12 ft, not x 9 ft
  assert.equal(wallHeightFt(w, { ...cond, height_ft: 20 }), 12);
});

test("a wall with no override follows its condition's height", () => {
  // a record from before the feature: no height fields at all
  assert.equal(wall().computed.area_sf, 270);
  // a wall on the condition that still carries a leftover height_ft
  const onCond = wall({ height_source: "condition", height_ft: 12 });
  assert.equal(onCond.computed.area_sf, 270, "height_ft is not meaningful unless height_source is override");
  assert.equal(wallHeightFt(onCond, cond), 9);
});

test("clearing a 0 ft override puts the wall back on its condition's height", () => {
  const zero = setWallHeight(wall(), 0, sheet, cond);
  const cleared = clearWallHeight(zero, sheet, cond);
  assert.equal(cleared.height_source, "condition");
  assert.equal(cleared.height_ft == null, true,
    `a cleared wall must not carry a height that reads like a 0 ft override (got ${cleared.height_ft})`);
  assert.equal(cleared.computed.area_sf, 270);
});

test("changing the condition's height re-prices following walls and leaves overrides alone", () => {
  const following = { ...wall(), id: "follow" };
  const zero = { ...setWallHeight(wall(), 0, sheet, cond), id: "zero" };
  const twelve = { ...setWallHeight(wall(), 12, sheet, cond), id: "twelve" };

  const res = changeConditionHeight([cond], [following, zero, twelve], "c-wall", 14, [sheet]);
  const byId = Object.fromEntries(res.shapes.map((s) => [s.id, s]));

  assert.equal(byId.follow.computed.area_sf, 420, "30 LF x the new 14 ft");
  assert.equal(byId.zero.computed.area_sf, 0, "a 0 ft override stays at 0 SF");
  assert.equal(byId.twelve.computed.area_sf, 360, "a 12 ft override stays at 30 LF x 12 ft");
});

// ---------------------------------------------------------------------------
// Save and reload (Finding 2). A saved file is the project: a wall's own
// height, and whether it has one, must survive the trip to disk.
// ---------------------------------------------------------------------------

import { Session } from "../src/api.js";
import { toJson } from "../src/document.js";

// Build a session with three walls, each 30 LF, on a 9 ft condition:
//   twelve  - its own 12 ft         -> 360 SF
//   zero    - its own 0 ft          -> 0 SF, still 30 LF
//   follows - cleared back to the condition after being 12 ft -> 270 SF
const threeWalls = () => {
  const s = new Session({
    sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
    conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
    shapes: [],
  });
  const add = (height_ft) => s.commit_measurement({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], ...(height_ft !== undefined ? { height_ft } : {}),
  }).id;
  const ids = { twelve: add(12), zero: add(0), follows: add(12) };
  s.clear_measurement_height({ shape_id: ids.follows });
  return { s, ids };
};

// What lands on disk is JSON text, so go through it.
const reload = (s) => Session.load(JSON.parse(toJson(s.save()))).session;

test("save then load keeps each wall's height source and height", () => {
  const { s, ids } = threeWalls();
  const back = reload(s);

  assert.equal(back.shape(ids.twelve).height_source, "override");
  assert.equal(back.shape(ids.twelve).height_ft, 12);
  assert.equal(back.shape(ids.zero).height_source, "override");
  assert.equal(back.shape(ids.zero).height_ft, 0, "a 0 ft wall reloads as 0 ft, not as absent");
  assert.notEqual(back.shape(ids.follows).height_source, "override");
  assert.equal(back.shape(ids.follows).height_ft == null, true);

  assert.equal(back.shape(ids.twelve).computed.area_sf, 360);
  assert.equal(back.shape(ids.zero).computed.area_sf, 0);
  assert.equal(back.shape(ids.zero).computed.perimeter_lf, 30);
  assert.equal(back.shape(ids.follows).computed.area_sf, 270);
});

test("after save and load, a condition height change re-prices only the following wall", () => {
  const { s, ids } = threeWalls();
  const back = reload(s);
  back.set_condition_height({ condition_id: "c-wall", height: 10 });

  assert.equal(back.shape(ids.follows).computed.area_sf, 300, "30 LF x the new 10 ft");
  assert.equal(back.shape(ids.twelve).computed.area_sf, 360, "its own 12 ft, not the condition's 10 ft");
  assert.equal(back.shape(ids.zero).computed.area_sf, 0, "its own 0 ft, not the condition's 10 ft");
});

test("save, load, save, load gives identical numbers and an identical file", () => {
  const { s } = threeWalls();
  const once = reload(s);
  const twice = reload(once);

  assert.deepEqual(twice.report(), s.report());
  assert.deepEqual(twice.save(), once.save());
  assert.deepEqual(
    twice.shapes.map((x) => [x.id, x.height_source, x.height_ft, x.computed]),
    s.shapes.map((x) => [x.id, x.height_source, x.height_ft, x.computed]),
  );
});

// ---------------------------------------------------------------------------
// Load-time heal (Finding 6). Loading prices a measurement that was NEVER
// priced. A wall priced at zero was priced: zero is a number, not a gap.
// ---------------------------------------------------------------------------

import { healDocument } from "../src/document.js";
import { needsMetrics } from "../src/pricing.js";

const zeroWalls = () => ({
  sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
  conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
  shapes: [
    // a real 0 ft override: 30 LF of base runs along it, 0 SF of wall
    { id: "zero-height", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
      verts_norm: [[0.1, 0.1], [0.4, 0.1]], height_ft: 0, height_source: "override",
      computed: { area_sf: 0, perimeter_lf: 30 } },
    // a real measured 0 length: both ends on the same point
    { id: "zero-length", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
      verts_norm: [[0.2, 0.2], [0.2, 0.2]],
      computed: { area_sf: 0, perimeter_lf: 0 } },
  ],
});

test("a wall priced at zero is not re-priced on load", () => {
  const doc = zeroWalls();
  const { shapes, healed } = healDocument(doc);
  assert.equal(healed, 0, "neither wall is missing its numbers");
  assert.equal(shapes[0], doc.shapes[0], "the 0 ft wall is left exactly as stored");
  assert.equal(shapes[1], doc.shapes[1], "the 0 LF wall is left exactly as stored");
  assert.equal(needsMetrics(doc.shapes[0]), false);
  assert.equal(needsMetrics(doc.shapes[1]), false);
});

test("a wall priced at zero keeps its numbers through a real load", () => {
  const raw = { schema: "takeoff.canvas.v1", project_name: "", ...zeroWalls() };
  const { session, healed } = Session.load(JSON.parse(JSON.stringify(raw)));
  assert.equal(healed, 0);
  assert.deepEqual(session.shape("zero-height").computed, { area_sf: 0, perimeter_lf: 30 });
  assert.deepEqual(session.shape("zero-length").computed, { area_sf: 0, perimeter_lf: 0 });
});

test("a wall that was never priced is still priced on load", () => {
  const doc = zeroWalls();
  const neverA = { ...doc.shapes[0], id: "no-computed", height_source: undefined, height_ft: undefined };
  delete neverA.computed;
  const neverB = { ...neverA, id: "empty-computed", computed: {} };
  const { shapes, healed } = healDocument({ ...doc, shapes: [neverA, neverB] });
  assert.equal(healed, 2);
  assert.deepEqual(shapes[0].computed, { area_sf: 270, perimeter_lf: 30 });
  assert.deepEqual(shapes[1].computed, { area_sf: 270, perimeter_lf: 30 });
});

test("a wall drawn before its sheet had a scale is not re-priced on load, and is priced once the scale is set", () => {
  const s = new Session({
    sheets: [{ sheet_id: "A201", dims: { w: 1000, h: 1000 }, feet_per_px: null }],
    conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
    shapes: [],
  });
  const { id } = s.commit_measurement({
    sheet_id: "A201", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]],
  });
  assert.deepEqual(s.shape(id).computed, { area_sf: 0, perimeter_lf: 0 }, "no scale yet, so nothing to measure in feet");

  const { session: back, healed } = Session.load(JSON.parse(toJson(s.save())));
  assert.equal(healed, 0);
  assert.deepEqual(back.shape(id).computed, { area_sf: 0, perimeter_lf: 0 });

  // 1/4" = 1'-0" is 4/144 ft per px: 300 px = 8.33 LF, x 9 ft = 75 SF
  back.set_sheet_scale({ sheet_id: "A201", label: '1/4" = 1\'-0"' });
  assert.deepEqual(back.shape(id).computed, { area_sf: 75, perimeter_lf: 8.33 });
});

// ---------------------------------------------------------------------------
// Older files (Finding 10). Decision: read each wall the way the build that
// wrote it priced it, and never move a stored quantity on load.
//   (a) no height fields                      -> follows the condition
//   (b) height_ft > 0, no height_source        -> its own height (override)
//       height_ft 0, no height_source          -> follows the condition
//   unknown height_source                      -> read as no marker, kept, noted
//   (c) stored area != what the condition's height gives
//                                              -> stored area kept, follows the
//                                                 condition, noted
// ---------------------------------------------------------------------------

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { rollUpConditions, grandTotals } from "../src/rollup.js";

const here = dirname(fileURLToPath(import.meta.url));
const demoRaw = () => JSON.parse(readFileSync(join(here, "../fixtures/demo-project.json"), "utf8"));

// An older file: one 9 ft condition, every wall 30 LF on a 0.1 ft/px sheet.
const oldFile = (...walls) => ({
  schema: "takeoff.canvas.v1",
  project_name: "",
  sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
  conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
  shapes: walls.map((w) => ({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], ...w,
  })),
});

test("loading the demo project moves no number and raises no note", () => {
  const raw = demoRaw();
  const { session, notes } = Session.load(raw);
  assert.deepEqual(notes, []);
  for (const s of raw.shapes) {
    assert.deepEqual(session.shape(s.id).computed, s.computed, `${s.id} moved on load`);
  }
  assert.deepEqual(
    grandTotals(rollUpConditions(session.conditions, session.shapes)),
    grandTotals(rollUpConditions(raw.conditions, raw.shapes)),
  );
});

test("(a) a wall with no height fields follows its condition", () => {
  const { session, notes } = Session.load(oldFile(
    { id: "a", computed: { area_sf: 270, perimeter_lf: 30 } },
  ));
  assert.deepEqual(notes, []);
  assert.notEqual(session.shape("a").height_source, "override");
  assert.equal(session.shape("a").computed.area_sf, 270);
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("a").computed.area_sf, 300);
});

test("(b) a 12 ft wall with no marker keeps its own height through a condition change", () => {
  const { session, notes } = Session.load(oldFile(
    { id: "b12", height_ft: 12, computed: { area_sf: 360, perimeter_lf: 30 } },
  ));
  assert.deepEqual(notes, []);
  assert.equal(session.shape("b12").height_source, "override");
  assert.equal(session.shape("b12").computed.area_sf, 360);
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("b12").computed.area_sf, 360, "30 LF x its own 12 ft, not the condition's 10 ft");
});

test("(b) a 0 ft wall with no marker follows its condition and does not read as a 0 ft override", () => {
  // the half-built build priced height_ft 0 at the condition's height
  const { session, notes } = Session.load(oldFile(
    { id: "b0", height_ft: 0, computed: { area_sf: 270, perimeter_lf: 30 } },
  ));
  assert.deepEqual(notes, []);
  const w = session.shape("b0");
  assert.notEqual(w.height_source, "override");
  assert.equal(w.height_ft == null, true, `a stray 0 must not stay on a wall that follows its condition (got ${w.height_ft})`);
  assert.equal(w.computed.area_sf, 270);
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("b0").computed.area_sf, 300);
});

test("a misspelled height marker no longer drops the wall; it is read as no marker, with a note", () => {
  const { session, notes } = Session.load(oldFile(
    { id: "typo", height_ft: 12, height_source: "OVERRIDE", computed: { area_sf: 360, perimeter_lf: 30 } },
  ));
  assert.equal(session.shapes.length, 1, "the wall is kept");
  assert.equal(notes.length, 1);
  assert.match(notes[0], /typo/);
  assert.match(notes[0], /OVERRIDE/);
  // read as no marker: height_ft 12 > 0, so (b): its own 12 ft
  assert.equal(session.shape("typo").height_source, "override");
  assert.equal(session.shape("typo").computed.area_sf, 360);
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("typo").computed.area_sf, 360);
});

test("(c) a stored area that the condition's height does not give is kept, follows the condition, and is noted", () => {
  // 30 LF stored at 300 SF, but the condition's 9 ft gives 270 SF
  const { session, notes } = Session.load(oldFile(
    { id: "stale", label: "Stair 2", computed: { area_sf: 300, perimeter_lf: 30 } },
  ));
  assert.equal(session.shape("stale").computed.area_sf, 300, "the stored quantity does not move on load");
  assert.notEqual(session.shape("stale").height_source, "override");
  assert.equal(notes.length, 1);
  assert.match(notes[0], /stale/);
  assert.match(notes[0], /300/);
  assert.match(notes[0], /270/);
  session.set_condition_height({ condition_id: "c-wall", height: 12 });
  assert.equal(session.shape("stale").computed.area_sf, 360, "it follows the condition from the next re-price");
});

// ---------------------------------------------------------------------------
// Copy, paste, duplicate, reassign (Finding 7). A wall's own height is a
// stated fact, not something measured off the drawing: it travels with the
// wall. Its LENGTH is measured off the drawing and is re-measured on paste.
// ---------------------------------------------------------------------------

import { copyShape, pasteShapes, duplicateShape, reassignCondition } from "../src/editing.js";

const sheetA = { sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 };
const sheetB = { sheet_id: "A102", dims: { w: 1000, h: 1000 }, feet_per_px: 0.2 }; // twice the scale
const conds = [
  { id: "c-wall", finish_tag: "P-2", height_ft: 9 },
  { id: "c-tall", finish_tag: "P-9", height_ft: 14 },
];
const own = (h) => setWallHeight(wall(), h, sheetA, conds[0]); // 30 LF on sheet A

const copies = (w) => ({
  "copy + paste, same sheet": pasteShapes([copyShape(w)], sheetA, conds)[0],
  "copy + paste, other sheet": pasteShapes([copyShape(w)], sheetB, conds)[0],
  duplicate: duplicateShape(w, sheetA, conds)[0],
});

for (const h of [12, 0]) {
  test(`a ${h} ft wall's own height travels with copy, duplicate and paste`, () => {
    const entry = copyShape(own(h));
    assert.equal(entry.height_source, "override", "the clipboard carries the marker");
    assert.equal(entry.height_ft, h, "the clipboard carries the height, 0 included");
    for (const [how, made] of Object.entries(copies(own(h)))) {
      assert.equal(made.height_source, "override", `${how}: marker lost`);
      assert.equal(made.height_ft, h, `${how}: height lost`);
      assert.equal(made.computed.area_sf, made.computed.perimeter_lf * h, `${how}: priced at the wrong height`);
    }
  });
}

test("a wall that follows its condition still follows it after a copy", () => {
  const following = clearWallHeight(own(12), sheetA, conds[0]);
  for (const [how, made] of Object.entries(copies(following))) {
    assert.notEqual(made.height_source, "override", `${how}: became an override`);
    assert.equal(made.height_ft == null, true, `${how}: gained a height of its own`);
  }
  const [made] = pasteShapes([copyShape(following)], sheetA, conds);
  const res = changeConditionHeight(conds, [made], "c-wall", 10, [sheetA]);
  assert.equal(res.shapes[0].computed.area_sf, 300, "re-flows with the condition: 30 LF x 10 ft");
});

test("pasting onto a sheet at twice the scale re-measures the length and keeps the stated height", () => {
  const [made] = pasteShapes([copyShape(own(12))], sheetB, conds);
  assert.equal(made.computed.perimeter_lf, 60, "length re-measured: 30 LF becomes 60 LF");
  assert.equal(made.height_ft, 12, "height is not measured off the drawing");
  assert.equal(made.computed.area_sf, 720, "60 LF x 12 ft");
});

test("reassigning a wall to another condition keeps its own height", () => {
  const twelve = reassignCondition(own(12), "c-tall", sheetA, conds);
  assert.equal(twelve.height_source, "override");
  assert.equal(twelve.computed.area_sf, 360, "30 LF x its own 12 ft, not the new condition's 14 ft");
  const zero = reassignCondition(own(0), "c-tall", sheetA, conds);
  assert.equal(zero.height_source, "override");
  assert.equal(zero.computed.area_sf, 0, "its own 0 ft, not the new condition's 14 ft");
});

// ---------------------------------------------------------------------------
// Reporting (Finding 8). Every surface that reports a wall quotes the height
// the wall was actually priced at, and where it came from: "wall" (its own)
// or "condition". Height x length must equal the area the same surface shows.
// ---------------------------------------------------------------------------

import { describeShape } from "../src/pricing.js";
import { measurementBreakdown } from "../src/rollup.js";
import { wallScheduleToCsv } from "../src/exportCsv.js";

// three 30 LF walls on a 9 ft condition: own 12 ft, own 0 ft, following
const reportedWalls = (units = "imperial") => {
  const s = new Session({
    units,
    sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
    conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
    shapes: [],
  });
  const add = (label, height_ft) => s.commit_measurement({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area", label,
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], ...(height_ft !== undefined ? { height_ft } : {}),
  }).id;
  const ids = { twelve: add("twelve", 12), zero: add("zero", 0), follows: add("follows") };
  return { s, ids };
};
// label -> [height, source, area] each surface must show, in feet
const expected = {
  twelve: [12, "wall", 360],
  zero: [0, "wall", 0],
  follows: [9, "condition", 270],
};
const close = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg}: ${a} vs ${b}`);

test("the readout text quotes the height used, where it came from, and height x length = area", () => {
  const { s, ids } = reportedWalls();
  const cond = s.condition("c-wall");
  for (const [label, [h, src, area]] of Object.entries(expected)) {
    const text = describeShape(s.shape(ids[label]), cond);
    const m = text.match(/([\d.]+) SF wall \(([\d.]+) LF x ([\d.]+) ft, height from (\w+)\)/);
    assert.ok(m, `${label}: readout not in the expected form: ${text}`);
    const [, A, L, H, from] = m;
    assert.equal(Number(H), h, `${label}: readout height`);
    assert.equal(from, src, `${label}: readout source`);
    assert.equal(Number(A), area, `${label}: readout area`);
    close(Number(L) * Number(H), Number(A), 0.01, `${label}: readout L x H vs area`);
  }
});

test("the line-by-line breakdown quotes the height used and where it came from", () => {
  const { s, ids } = reportedWalls();
  const rows = measurementBreakdown(s.shapes, "c-wall", s.condition("c-wall"));
  for (const [label, [h, src, area]] of Object.entries(expected)) {
    const r = rows.find((x) => x.id === ids[label]);
    assert.equal(r.h, h, `${label}: breakdown height`);
    assert.equal(r.source, src, `${label}: breakdown source`);
    assert.equal(r.sf, area, `${label}: breakdown area`);
    close(r.lf * r.h, r.sf, 0.01, `${label}: breakdown L x H vs area`);
  }
});

const csvRows = (text) => {
  const [head, ...rows] = text.split("\n").map((l) => l.split(","));
  return rows.map((r) => Object.fromEntries(head.map((k, i) => [k, r[i]])));
};

test("the CSV wall schedule quotes the height used and its source; a 0 ft wall shows 0, not 9", () => {
  const { s } = reportedWalls();
  const rows = csvRows(wallScheduleToCsv(s.shapes, s.conditions));
  for (const [label, [h, src, area]] of Object.entries(expected)) {
    const r = rows.find((x) => x.Label === label);
    assert.equal(Number(r["Height ft"]), h, `${label}: CSV height`);
    assert.equal(r["Height source"], src, `${label}: CSV source`);
    assert.equal(Number(r["Wall SF"]), area, `${label}: CSV area`);
    close(Number(r["Length LF"]) * Number(r["Height ft"]), Number(r["Wall SF"]), 0.01, `${label}: CSV L x H vs area`);
  }
});

test("the CSV wall schedule keeps its existing columns first and in order", () => {
  const { s } = reportedWalls();
  const head = wallScheduleToCsv(s.shapes, s.conditions).split("\n")[0].split(",");
  assert.deepEqual(head.slice(0, 6), ["Sheet", "Finish", "Label", "Length LF", "Height ft", "Wall SF"]);
});

test("the agent's list_measurements quotes the height used and where it came from", () => {
  const { s, ids } = reportedWalls();
  const rows = s.list_measurements({ sheet_id: "A101" });
  for (const [label, [h, src, area]] of Object.entries(expected)) {
    const r = rows.find((x) => x.id === ids[label]);
    assert.equal(r.height_ft, h, `${label}: api height`);
    assert.equal(r.height_source, src, `${label}: api source`);
    assert.equal(r.computed.area_sf, area, `${label}: api area`);
    close(r.computed.perimeter_lf * r.height_ft, r.computed.area_sf, 0.01, `${label}: api L x H vs area`);
    assert.match(r.describe, new RegExp(`x ${h.toFixed(2)} ft, height from ${src}`), `${label}: api describe`);
  }
});

test("in metric, the CSV and the readout quote length, height and area all in metres", () => {
  const { s, ids } = reportedWalls("metric");
  const M = 0.3048;
  // CSV
  const rows = csvRows(wallScheduleToCsv(s.shapes, s.conditions, { units: "metric" }));
  for (const [label, [h, src]] of Object.entries(expected)) {
    const r = rows.find((x) => x.Label === label);
    close(Number(r["Height m"]), h * M, 0.005, `${label}: CSV metric height`);
    assert.equal(r["Height source"], src);
    close(Number(r["Length m"]) * Number(r["Height m"]), Number(r["Wall m2"]), 0.05, `${label}: CSV metric L x H vs area`);
  }
  // readout, as the agent sees it in a metric project
  for (const [label, [h, src]] of Object.entries(expected)) {
    const text = s.list_measurements({ sheet_id: "A101" }).find((x) => x.id === ids[label]).describe;
    const m = text.match(/([\d.]+) m2 wall \(([\d.]+) m x ([\d.]+) m, height from (\w+)\)/);
    assert.ok(m, `${label}: metric readout not in metres: ${text}`);
    const [, A, L, H, from] = m;
    close(Number(H), h * M, 0.005, `${label}: metric readout height`);
    assert.equal(from, src);
    close(Number(L) * Number(H), Number(A), 0.05, `${label}: metric readout L x H vs area`);
  }
});

// ---------------------------------------------------------------------------
// The agent tool surface (Finding 9). The agent sets heights in the project's
// display units; 0 is a height; anything that is not a non-negative number is
// refused with a UserError naming what to change, and the wall is left alone.
// ---------------------------------------------------------------------------

import { UserError } from "../src/api.js";

// one 30 LF wall following a 9 ft condition
const agentWall = (units = "imperial") => {
  const s = new Session({
    units,
    sheets: [{ sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 }],
    conditions: [{ id: "c-wall", finish_tag: "P-2", height_ft: 9 }],
    shapes: [],
  });
  const { id } = s.commit_measurement({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]],
  });
  return { s, id };
};

test("set_measurement_height accepts 0: 0 SF of wall, length kept", () => {
  const { s, id } = agentWall();
  const res = s.set_measurement_height({ shape_id: id, height: 0 });
  assert.deepEqual(res.computed, { area_sf: 0, perimeter_lf: 30 });
  assert.equal(s.shape(id).height_source, "override");
  assert.equal(s.shape(id).height_ft, 0);
});

test("set_measurement_height refuses what is not a height, with a UserError, and leaves the wall alone", () => {
  const bad = {
    negative: -1, empty: "", blank: "   ", "non-numeric": "abc", NaN: NaN,
    Infinity: Infinity, null: null, true: true,
  };
  for (const [what, height] of Object.entries(bad)) {
    const { s, id } = agentWall();
    const before = s.shape(id);
    assert.throws(() => s.set_measurement_height({ shape_id: id, height }),
      (e) => e instanceof UserError && /height/i.test(e.message), `${what} must be refused with a UserError`);
    assert.equal(s.shape(id), before, `${what}: the wall must not change`);
  }
  const { s, id } = agentWall();
  assert.throws(() => s.set_measurement_height({ shape_id: id }), UserError, "missing must be refused");
});

test("in a metric project the agent sets heights in metres and the engine stores feet", () => {
  const { s, id } = agentWall("metric");
  s.set_measurement_height({ shape_id: id, height: 3.6576 }); // 12 ft
  assert.ok(Math.abs(s.shape(id).height_ft - 12) < 1e-9, `stored ${s.shape(id).height_ft} ft`);
  assert.equal(s.shape(id).computed.area_sf, 360);

  s.set_measurement_height({ shape_id: id, height: 0 });
  assert.equal(s.shape(id).height_ft, 0);

  const other = agentWall("metric");
  const res = other.s.set_condition_height({ condition_id: "c-wall", height: 3.048 }); // 10 ft
  assert.ok(Math.abs(other.s.condition("c-wall").height_ft - 10) < 1e-9);
  assert.ok(Math.abs(res.height_ft - 10) < 1e-9);
  assert.equal(other.s.shape(other.id).computed.area_sf, 300, "the following wall re-prices at 10 ft");
});

test("commit_measurement: height_ft 0 is a 0 ft wall; omitted or null follows the condition", () => {
  const { s } = agentWall();
  const add = (extra) => s.shape(s.commit_measurement({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], ...extra,
  }).id);

  const zero = add({ height_ft: 0 });
  assert.equal(zero.height_source, "override");
  assert.equal(zero.height_ft, 0);
  assert.deepEqual(zero.computed, { area_sf: 0, perimeter_lf: 30 });

  for (const [what, extra] of [["omitted", {}], ["null", { height_ft: null }]]) {
    const w = add(extra);
    assert.notEqual(w.height_source, "override", `${what}: must follow the condition`);
    assert.equal(w.height_ft == null, true, `${what}: must not carry a height`);
    assert.equal(w.computed.area_sf, 270, `${what}: 30 LF x the condition's 9 ft`);
  }
});
