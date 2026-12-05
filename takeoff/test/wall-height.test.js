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
