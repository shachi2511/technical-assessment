import test from "node:test";
import assert from "node:assert/strict";
import {
  STANDARD_SCALES, scaleFromLabel, scaleFromCalibration, describeScale,
  sameScale, canonScaleText,
} from "../src/scale.js";
import { RENDER_SCALE } from "../src/constants.js";

test("an architectural scale is feet per image pixel at the render baseline", () => {
  // 1/4" = 1'-0" means one paper inch is four real feet.
  const s = scaleFromLabel('1/4" = 1\'-0"');
  assert.ok(Math.abs(s.feet_per_px - 4 / (72 * RENDER_SCALE)) < 1e-12);
});

test("an engineering scale reads off the same table", () => {
  const s = scaleFromLabel("1\" = 20'");
  assert.ok(Math.abs(s.feet_per_px - 20 / (72 * RENDER_SCALE)) < 1e-12);
});

test("the short spelling of a note reads as the same scale", () => {
  const long = scaleFromLabel('1/8" = 1\'-0"');
  const short = scaleFromLabel('1/8"=1\'');
  assert.ok(sameScale(long.feet_per_px, short.feet_per_px));
});

test("smart quotes from a pasted spec do not defeat the reader", () => {
  const s = scaleFromLabel("1/8″ = 1′-0″");
  assert.ok(sameScale(s.feet_per_px, scaleFromLabel('1/8" = 1\'-0"').feet_per_px));
});

test("the boundary guard keeps a scale from reading as its own prefix", () => {
  assert.equal(scaleFromLabel('1-1/2" = 1\'-0"').label, '1-1/2" = 1\'-0"');
  assert.equal(scaleFromLabel("1:500").label, "1:500");
});

test("an ambiguous or absent note reads as no scale at all", () => {
  assert.equal(scaleFromLabel('SCALE: 1/8" = 1\'-0" AND 1/4" = 1\'-0"'), null);
  assert.equal(scaleFromLabel("UNKNOWN"), null);
  assert.equal(scaleFromLabel(""), null);
});

test("calibration turns a known length into a scale", () => {
  const s = scaleFromCalibration({ feet: 20, pixels: 400 });
  assert.equal(s.feet_per_px, 0.05);
  assert.equal(s.source, "calibrated");
  assert.equal(scaleFromCalibration({ feet: 0, pixels: 400 }), null);
  assert.equal(scaleFromCalibration({ feet: 20, pixels: 0 }), null);
});

test("describeScale names a standard scale and declines a scan", () => {
  const s = scaleFromLabel('1/4" = 1\'-0"');
  assert.equal(describeScale(s.feet_per_px), '1/4" = 1\'-0"');
  assert.equal(describeScale(0.0731), null);
});

test("canonScaleText", () => {
  assert.equal(canonScaleText(" 1/8″ = 1′-0″ "), "1/8\"=1'-0\"");
});

test("every standard scale is a positive number", () => {
  for (const s of STANDARD_SCALES) {
    assert.ok(s.feet_per_px > 0, `${s.label} is not positive`);
  }
});

// ---------------------------------------------------------------------------
// Finding 4. The three doors a scale comes in by must agree: a sheet plotted
// at 1:R is the same sheet whether the estimator picked "1:R", the importer
// read "1:R" out of the file, or the estimator calibrated a known length.
// ---------------------------------------------------------------------------

import { scaleFromRatio } from "../src/scale.js";
import { Session } from "../src/api.js";

for (const r of [20, 50, 100, 200]) {
  test(`an imported 1:${r} is the same scale as picking "1:${r}" and reads back as "1:${r}"`, () => {
    const imported = scaleFromRatio(r);
    assert.equal(imported.feet_per_px, scaleFromLabel(`1:${r}`).feet_per_px);
    assert.equal(describeScale(imported.feet_per_px), `1:${r}`);
    assert.equal(imported.label, `1:${r}`);
  });
}

test("the same room measures the same area whichever door set a 1:50 scale", () => {
  // a 1:50 plan: one paper inch (144 px at the render baseline) is 50 real
  // inches, so a 10 m x 5 m room is drawn 1417.32 px x 708.66 px
  const pxPerM = 144 / (50 * 0.0254 / 1);
  const dims = { w: 5000, h: 5000 };
  const room = [[0, 0], [10, 0], [10, 5], [0, 5]].map(([x, y]) => [x * pxPerM / dims.w, y * pxPerM / dims.h]);

  const areaVia = (how) => {
    const s = new Session({
      sheets: [{ sheet_id: "S1", dims, feet_per_px: null }],
      conditions: [{ id: "c", finish_tag: "LVT-1" }],
      shapes: [],
    });
    const { id } = s.commit_measurement({
      sheet_id: "S1", condition_id: "c", measure_role: "floor_area", verts_norm: room,
    });
    s.set_sheet_scale({ sheet_id: "S1", ...how });
    return s.shape(id).computed.area_sf;
  };

  const viaLabel = areaVia({ label: "1:50" });
  const viaRatio = areaVia({ ratio: 50 });
  // calibrate on the room's 10 m side: 32.8084 ft over 1417.32 px
  const viaCalibration = areaVia({ calibrate: { feet: 10 / 0.3048, pixels: 10 * pxPerM } });

  // 10 m x 5 m = 50 m2 = 538.20 SF
  assert.equal(viaLabel, 538.2);
  assert.equal(viaRatio, viaLabel, "imported ratio vs picked label");
  assert.equal(viaCalibration, viaLabel, "calibration vs picked label");
});
