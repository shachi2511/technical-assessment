import test from "node:test";
import assert from "node:assert/strict";
import { repriceSheet, shapesAffectedByRecalibration } from "../src/recalibrate.js";
import { priceShape } from "../src/pricing.js";

const dims = { w: 1000, h: 1000 };
const conditions = [
  { id: "c-floor", finish_tag: "LVT-1" },
  { id: "c-wall", finish_tag: "P-2", height_ft: 9 },
  { id: "c-base", finish_tag: "RB-1", thickness_in: 6 },
];

const price = (s, fpp) =>
  ({ ...s, computed: priceShape(s, dims, fpp, conditions.find((c) => c.id === s.condition_id)) });

const floor = () => price({
  id: "f", sheet_id: "A101", condition_id: "c-floor", measure_role: "floor_area",
  verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]],
}, 0.1);

const wall = () => price({
  id: "w", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
  verts_norm: [[0, 0], [0.3, 0]],
}, 0.1);

const counted = () => price({
  id: "n", sheet_id: "A101", condition_id: "c-base", measure_role: "count",
  verts_norm: [[0.5, 0.5]],
}, 0.1);

test("geometry does not move when the scale changes", () => {
  const before = floor();
  const [after] = repriceSheet([before], dims, 0.2, conditions);
  assert.deepEqual(after.verts_norm, before.verts_norm);
});

test("doubling the scale quadruples a plan area", () => {
  const [after] = repriceSheet([floor()], dims, 0.2, conditions);
  assert.equal(after.computed.area_sf, 800);
  assert.equal(after.computed.perimeter_lf, 120);
});

test("a wall's area follows its length, which is linear in the scale", () => {
  const [after] = repriceSheet([wall()], dims, 0.2, conditions);
  assert.equal(after.computed.perimeter_lf, 60);
  assert.equal(after.computed.area_sf, 540);
});

test("a count is not a dimension and survives recalibration untouched", () => {
  const before = counted();
  const [after] = repriceSheet([before], dims, 0.2, conditions);
  assert.equal(after, before);
  assert.deepEqual(after.computed, { count: 1 });
});

test("recalibrating back gives the original numbers", () => {
  const before = floor();
  const [mid] = repriceSheet([before], dims, 0.2, conditions);
  const [back] = repriceSheet([mid], dims, 0.1, conditions);
  assert.deepEqual(back.computed, before.computed);
});

test("shapesAffectedByRecalibration names the dimensional work on one sheet", () => {
  const shapes = [floor(), wall(), counted(),
    { ...floor(), id: "other", sheet_id: "A102" }];
  const hit = shapesAffectedByRecalibration(shapes, "A101");
  assert.deepEqual(hit.map((s) => s.id).sort(), ["f", "w"]);
});

// ---------------------------------------------------------------------------
// Finding 3. Recalibrating changes what geometry is worth and nothing else,
// so a recalibrated sheet must carry exactly the numbers a fresh pricing of
// the same geometry at the new scale gives -- for every role, whether or not
// the caller knows the scale it is coming from.
// ---------------------------------------------------------------------------

import { Session } from "../src/api.js";

const roleConds = [
  { id: "c-floor", finish_tag: "LVT-1" },
  { id: "c-wall", finish_tag: "P-2", height_ft: 9 },
  { id: "c-run", finish_tag: "EM-1", rise_ft: 2, drop_ft: 8 },
  { id: "c-fix", finish_tag: "FX-1" },
];
const at = (s, fpp) =>
  ({ ...s, computed: priceShape(s, dims, fpp, roleConds.find((c) => c.id === s.condition_id)) });
const base = { sheet_id: "A101" };
const wallLine = [[0, 0], [0.3, 0]]; // 300 px: 30 LF at 0.1, 60 LF at 0.2

// every role, priced at 0.1 ft/px, with what each must read at 0.2 ft/px
const everyRole = () => [
  [at({ ...base, id: "floor", condition_id: "c-floor", measure_role: "floor_area",
    verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]] }, 0.1),
  { area_sf: 800, perimeter_lf: 120 }],
  [at({ ...base, id: "voided", condition_id: "c-floor", measure_role: "floor_area",
    verts_norm: [[0, 0], [0.2, 0], [0.2, 0.1], [0, 0.1]],
    verts_norm_voids: [[[0.05, 0.02], [0.09, 0.02], [0.09, 0.06], [0.05, 0.06]]] }, 0.1),
  { area_sf: 800 - 64, perimeter_lf: 120 + 32 }], // the 4x4 ft void is 8x8 ft
  [at({ ...base, id: "deduct", condition_id: "c-floor", measure_role: "deduct",
    verts_norm: [[0.5, 0.5], [0.6, 0.5], [0.6, 0.6], [0.5, 0.6]] }, 0.1),
  { area_sf: 400, perimeter_lf: 80 }],
  [at({ ...base, id: "wall-follows", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: wallLine }, 0.1),
  { area_sf: 540, perimeter_lf: 60 }],
  [at({ ...base, id: "wall-12", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: wallLine, height_ft: 12, height_source: "override" }, 0.1),
  { area_sf: 720, perimeter_lf: 60 }],
  [at({ ...base, id: "wall-0", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: wallLine, height_ft: 0, height_source: "override" }, 0.1),
  { area_sf: 0, perimeter_lf: 60 }],
  [at({ ...base, id: "run", condition_id: "c-run", measure_role: "linear",
    verts_norm: [[0, 0], [0.4, 0]] }, 0.1),
  { perimeter_lf: 90, area_sf: 0, plan_lf: 80, vertical_lf: 10 }], // 80 plan + 10 legs
  [at({ ...base, id: "count", condition_id: "c-fix", measure_role: "count",
    verts_norm: [[0.5, 0.5]] }, 0.1),
  { count: 1 }],
];

const checkAll = (how, got) => {
  for (const [before, want] of everyRole()) {
    const after = got.find((s) => s.id === before.id);
    assert.deepEqual(after.computed, want, `${how}: ${before.id}`);
    assert.deepEqual(after.computed, at(before, 0.2).computed, `${how}: ${before.id} differs from a fresh pricing`);
    assert.deepEqual(after.verts_norm, before.verts_norm, `${how}: ${before.id} geometry moved`);
    if (before.measure_role === "surface_area") {
      assert.equal(after.height_ft, before.height_ft, `${how}: ${before.id} height changed`);
    }
  }
};

test("repriceSheet, told the old scale, gives every role the numbers a fresh pricing gives", () => {
  const shapes = everyRole().map(([s]) => s);
  checkAll("repriceSheet with old scale", repriceSheet(shapes, dims, 0.2, roleConds, 0.1));
  checkAll("repriceSheet without old scale", repriceSheet(shapes, dims, 0.2, roleConds));
});

const roleSession = () => new Session({
  sheets: [{ sheet_id: "A101", dims, feet_per_px: 0.1 }],
  conditions: roleConds,
  shapes: everyRole().map(([s]) => s),
});

test("the agent's set_sheet_scale gives every role the numbers a fresh pricing gives", () => {
  const s = roleSession();
  const res = s.set_sheet_scale({ sheet_id: "A101", calibrate: { feet: 200, pixels: 1000 } }); // 0.2 ft/px
  assert.equal(res.feet_per_px, 0.2);
  checkAll("set_sheet_scale", s.shapes);
});

test("recalibrating there and back gives the original numbers, for every role", () => {
  const shapes = everyRole().map(([s]) => s);
  const there = repriceSheet(shapes, dims, 0.2, roleConds, 0.1);
  const back = repriceSheet(there, dims, 0.1, roleConds, 0.2);
  for (const s of shapes) {
    assert.deepEqual(back.find((x) => x.id === s.id).computed, s.computed, `repriceSheet: ${s.id}`);
  }

  const sess = roleSession();
  sess.set_sheet_scale({ sheet_id: "A101", calibrate: { feet: 200, pixels: 1000 } });
  sess.set_sheet_scale({ sheet_id: "A101", calibrate: { feet: 100, pixels: 1000 } });
  for (const s of shapes) {
    assert.deepEqual(sess.shape(s.id).computed, s.computed, `set_sheet_scale: ${s.id}`);
  }
});
