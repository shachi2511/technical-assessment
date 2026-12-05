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
