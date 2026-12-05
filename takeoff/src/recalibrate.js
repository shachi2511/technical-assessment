// Recalibration: what happens to a sheet's stored quantities when its scale
// changes.
//
// Geometry does NOT move. `verts_norm` is normalized to the sheet frame and
// is the source of truth; changing the scale changes only what those
// vertices are worth. Counts are untouched -- a count is not a dimension.

import { priceShape } from "./pricing.js";

/**
 * Reprice one sheet's shapes for a new scale, as a unit.
 *
 * @param shapes        every shape on the sheet
 * @param dims          the sheet's logical image size
 * @param feetPerPx     the NEW scale
 * @param conditions    all conditions (for the defaults a shape inherits)
 *
 * Every dimensional shape is re-priced from its geometry. There is no
 * shortcut that rescales the cached numbers: how a number responds to scale
 * depends on its role (an area goes with the square, a length with the
 * scale, a wall height or a run's vertical leg not at all), and the one
 * place that knows those rules is `priceShape`.
 */
export function repriceSheet(shapes, dims, feetPerPx, conditions) {
  const byId = new Map(shapes.map((s) => [s.id, s]));
  const conds = new Map((conditions || []).map((c) => [c.id, c]));

  return shapes.map((shape) => {
    if (shape.measure_role === "count") return shape;

    const computed = priceShape(shape, dims, feetPerPx, conds.get(shape.condition_id));
    const next = { ...shape, computed };

    // A deduct that was reconciled into a parent carries the parent's frozen
    // pre-cut snapshot, so deleting the deduct can put the parent back. That
    // snapshot holds quantities too, priced at the old scale: re-price it from
    // its own frozen geometry, as the parent would be priced if it were uncut.
    const prevSnap = shape.origin?.parent_prev;
    const parent = prevSnap && byId.get(shape.cuts_shape_id);
    if (prevSnap && parent) {
      const uncut = {
        ...parent,
        verts_norm: prevSnap.verts_norm,
        verts_norm_voids: prevSnap.verts_norm_voids,
      };
      next.origin = {
        ...shape.origin,
        parent_prev: {
          ...prevSnap,
          computed: priceShape(uncut, dims, feetPerPx, conds.get(parent.condition_id)),
        },
      };
    }
    return next;
  });
}

/**
 * The shapes on a sheet that a recalibration would change. Used to warn
 * before a destructive recalibrate and to decide whether the change is worth
 * a journal entry at all.
 */
export function shapesAffectedByRecalibration(shapes, sheetId) {
  return (shapes || []).filter(
    (s) => s.sheet_id === sheetId && s.measure_role !== "count",
  );
}
