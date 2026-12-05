// The ONE role-aware measurement pricer. Anything that needs the numbers a
// shape contributes -- the canvas readout, the report roll-up, the load-time
// heal, the agent API -- comes through here, so no two surfaces can disagree
// about what a shape measures.
//
// `dims` is the sheet's logical image size (the frame `verts_norm` normalizes
// against). `feetPerPx` is that sheet's scale at the SAME baseline. `cond` is
// the shape's condition record, which carries the defaults a shape may not
// state for itself.

import { ringMetrics, runLength, ringWithVoidsMetrics, toPixels } from "./geometry.js";
import { numOrNull } from "./num.js";
import { areaVal, areaUnit, lenVal, lenUnit, heightVal, heightUnit } from "./units.js";

/**
 * The vertical legs a linear run carries: rise and drop, in feet.
 *
 * The condition's `rise_ft` / `drop_ft` are the DEFAULTS for its runs and
 * re-flow them live. A run that carries its own value overrides that field
 * outright, even to 0 -- a run with no drop is a stated fact, not a missing
 * one. Each field resolves on its own, so a run can keep the condition's rise
 * and override only its drop. Negative or non-numeric values read as 0.
 */
export function linearVerticalFt(shape, cond) {
  // a DERIVED run (a base minted from a room's perimeter, a transition where
  // two finishes meet) is a floor-level line by construction -- it never
  // takes a leg, whatever its condition's defaults say
  if (shape?.origin?.derived) return { rise: 0, drop: 0 };
  const pick = (own, dflt) => {
    const v = own != null && own !== "" ? Number(own) : Number(dflt);
    return Number.isFinite(v) && v > 0 ? v : 0;
  };
  return {
    rise: pick(shape?.rise_ft, cond?.rise_ft),
    drop: pick(shape?.drop_ft, cond?.drop_ft),
  };
}

/**
 * The height, in feet, that a wall (surface_area) measurement is quantified
 * at.
 *
 * A wall with `height_source: "override"` is priced at its own `height_ft`,
 * exactly -- 0 included: a stated zero means zero wall area, never a
 * fallback. Anything else (including a record with no `height_source`)
 * follows the condition's height. See the shape record in `model.js`.
 */
export function wallHeightFt(shape, cond) {
  if (shape?.height_source === "override") {
    const own = numOrNull(shape.height_ft);
    return own != null && own >= 0 ? own : 0;
  }
  const dflt = numOrNull(cond?.height_ft);
  return dflt != null && dflt >= 0 ? dflt : 0;
}

/**
 * The height a wall is priced at AND where it came from: "wall" (its own,
 * `height_source: "override"`) or "condition". Every surface that reports a
 * wall's height reads it from here, so a report can never quote one height
 * beside an area priced at another.
 *
 * @returns {{ height_ft: number, source: "wall" | "condition" }}
 */
export function wallHeightUsed(shape, cond) {
  return {
    height_ft: wallHeightFt(shape, cond),
    source: shape?.height_source === "override" ? "wall" : "condition",
  };
}

/**
 * Price one shape against one sheet's scale.
 *
 * @returns {{ area_sf?: number, perimeter_lf?: number, count?: number,
 *             plan_lf?: number, vertical_lf?: number }}
 */
export function priceShape(shape, dims, feetPerPx, cond) {
  const pts = toPixels(shape.verts_norm, dims);
  const u = Number(feetPerPx) || 0;

  if (shape.measure_role === "count") return { count: 1 };

  if (shape.measure_role === "surface_area") {
    const h = wallHeightFt(shape, cond);
    const LF = runLength(pts) * u;
    return { area_sf: +(LF * h).toFixed(2), perimeter_lf: +LF.toFixed(2) };
  }

  if (shape.measure_role === "linear") {
    // A run's length is what the material actually travels: the plan (2D)
    // trace PLUS its vertical legs (a home run drops 8 ft to the panel, rises
    // 2 ft to a box). `perimeter_lf` stays the TOTAL so every summer, report
    // and export keeps reading one number; `plan_lf` and `vertical_lf` ride
    // beside it only when a vertical exists, so a flat run's record is
    // byte-for-byte what it always was.
    const plan = runLength(pts) * u;
    const { rise, drop } = linearVerticalFt(shape, cond);
    const vert = rise + drop;
    const LF = plan + vert;
    const tIn = Number(cond?.thickness_in) || 0;
    return {
      perimeter_lf: +LF.toFixed(2),
      area_sf: tIn > 0 ? +((LF * tIn) / 12).toFixed(2) : 0,
      ...(vert > 0 ? { plan_lf: +plan.toFixed(2), vertical_lf: +vert.toFixed(2) } : {}),
    };
  }

  // floor_area / deduct. A shape carrying `verts_norm_voids` (a reconciled
  // Cut Out) nets its void(s) out of area and adds their boundary into
  // perimeter, so a later rescale or drag still prices the ACTUAL clipped
  // geometry rather than silently reverting to the un-voided outer ring.
  const voidsPx = (shape.verts_norm_voids || []).map((ring) => toPixels(ring, dims));
  const met = voidsPx.length ? ringWithVoidsMetrics(pts, voidsPx) : ringMetrics(pts);
  return {
    area_sf: +(met.area * u * u).toFixed(2),
    perimeter_lf: +(met.perim * u).toFixed(2),
  };
}

/**
 * True when the shape is missing the number its role feeds the summers, and
 * carries enough vertices to price honestly (a malformed ring stays unpriced
 * rather than guessed).
 */
export function needsMetrics(shape) {
  const c = shape.computed || {};
  const n = shape.verts_norm?.length || 0;
  switch (shape.measure_role) {
    case "count":
      return c.count == null;
    case "floor_area":
    case "deduct":
      return c.area_sf == null && n >= 3;
    case "surface_area":
      // a wall priced at 0 SF (a 0 ft height, a 0 length) WAS priced
      return c.area_sf == null && n >= 2;
    case "linear":
      return c.perimeter_lf == null && n >= 2;
    default:
      return false;
  }
}

/**
 * A one-line human description of what a shape measures -- the canvas readout
 * and the agent API's `describe` both render from this, so the two can never
 * quote different numbers. `fmt.units` ("imperial" | "metric") picks the
 * display units; every number in one line is in the same system.
 */
export function describeShape(shape, cond, fmt = {}) {
  const tag = cond?.finish_tag || "(untagged)";
  const c = shape.computed || {};
  const units = fmt.units === "metric" ? "metric" : "imperial";
  const A = areaUnit(units);
  const L = lenUnit(units);
  const n2 = fmt.n2 || ((v) => (Number(v) || 0).toFixed(2));
  const area = n2(areaVal(Number(c.area_sf) || 0, units));
  const lf = n2(lenVal(Number(c.perimeter_lf) || 0, units));
  switch (shape.measure_role) {
    case "count":
      return `${tag} - ${c.count || 1} EA`;
    case "deduct":
      return `${tag} - -${area} ${A} deduct`;
    case "surface_area": {
      const { height_ft, source } = wallHeightUsed(shape, cond);
      const h = n2(heightVal(height_ft, units));
      return `${tag} - ${area} ${A} wall (${lf} ${L} x ${h} ${heightUnit(units)}, height from ${source})`;
    }
    case "linear":
      return `${tag} - ${lf} ${L}${Number(c.area_sf) > 0 ? ` - ${area} ${A} border` : ""}`;
    default:
      return `${tag} - ${area} ${A}`;
  }
}
