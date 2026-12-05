// Persistence: the saved takeoff document.
//
// A saved file is the project. It is read back by this engine, by the agent
// API, and by other people's tooling, so the key set is a contract: additive,
// omit-when-empty, and stable. `TAKEOFF_SCHEMA` is its first key.
//
// Two rules that have cost us before:
//   1. Round-tripping must not change a number. Save then load then roll up
//      has to produce exactly what rolling up produced before the save.
//   2. A file written by an older build must load without its quantities
//      moving. Fields gained since are absent, not wrong.

import { TAKEOFF_SCHEMA } from "./constants.js";
import { priceShape, needsMetrics } from "./pricing.js";
import { repairConditionMultipliers } from "./multiplier.js";
import { validateShape, validateCondition, isHeightSource } from "./model.js";
import { numOrNull } from "./num.js";

/** The condition keys a saved document carries. */
const CONDITION_KEYS = [
  "id", "finish_tag", "color", "fill", "hatch", "multiplier", "waste_pct",
  "height_ft", "rise_ft", "drop_ft", "thickness_in", "materials", "created_at",
];

/** The shape keys a saved document carries. */
const SHAPE_KEYS = [
  "id", "sheet_id", "condition_id", "measure_role", "verts_norm",
  "verts_norm_voids", "computed", "label", "height_ft", "height_source",
  "rise_ft", "drop_ft", "cuts_shape_id", "origin",
];

const pick = (obj, keys) => {
  const out = {};
  for (const k of keys) if (obj[k] !== undefined) out[k] = obj[k];
  return out;
};

/** Serialize the in-memory project into the saved document shape. */
export function buildTakeoffDocument({
  projectName = "",
  units,
  sheets = [],
  conditions = [],
  shapes = [],
} = {}) {
  return {
    schema: TAKEOFF_SCHEMA,
    project_name: projectName,
    ...(units === "metric" ? { units: "metric" } : {}),
    sheets: sheets.map((s) => ({
      sheet_id: s.sheet_id,
      dims: { w: s.dims.w, h: s.dims.h },
      feet_per_px: s.feet_per_px ?? null,
      ...(s.scale_source ? { scale_source: s.scale_source } : {}),
      ...(s.scale_confirmed === false ? { scale_confirmed: false } : {}),
    })),
    conditions: conditions.map((c) => pick(c, CONDITION_KEYS)),
    shapes: shapes.map((s) => pick(s, SHAPE_KEYS)),
  };
}

/**
 * Read a wall's height the way the build that wrote it priced it, so no
 * stored quantity moves on load.
 *
 *   a valid height_source                 -> kept as it is
 *   an unknown height_source              -> read as absent, with a note
 *   absent, height_ft > 0                 -> "override": the half-built build
 *                                            priced any nonzero height_ft as
 *                                            the wall's own, then lost the
 *                                            marker on save
 *   absent, height_ft 0/absent            -> follows the condition (that build
 *                                            priced 0 at the condition's
 *                                            height); a stray 0 is removed so
 *                                            it cannot read as a 0 ft wall
 *
 * A wall that follows its condition but whose stored area is not what the
 * condition's height gives keeps its stored area; a note names what it will
 * re-price to.
 */
function migrateWallHeight(shape, sheet, cond, notes) {
  if (shape.measure_role !== "surface_area") return shape;
  let s = shape;
  if (s.height_source !== undefined && !isHeightSource(s.height_source)) {
    notes.push(
      `Wall ${s.id}: unknown height source ${JSON.stringify(s.height_source)} - read as not set.`,
    );
    const { height_source: _unknown, ...rest } = s;
    s = rest;
  }
  if (s.height_source === undefined) {
    const own = numOrNull(s.height_ft);
    if (own != null && own > 0) {
      s = { ...s, height_source: "override" };
    } else if (s.height_ft !== undefined) {
      const { height_ft: _stray, ...rest } = s;
      s = rest;
    }
  }
  const stored = numOrNull(s.computed?.area_sf);
  if (s.height_source !== "override" && stored != null && sheet?.feet_per_px) {
    const now = priceShape(s, sheet.dims, sheet.feet_per_px, cond).area_sf;
    if (Math.abs(now - stored) > 0.005) {
      const name = s.label ? `${s.id} (${s.label})` : s.id;
      notes.push(
        `Wall ${name} is stored at ${stored} SF, but its condition's height gives ${now} SF. ` +
        `It keeps ${stored} SF until it is next re-priced, then shows ${now} SF.`,
      );
    }
  }
  return s;
}

/**
 * Read a saved document back.
 *
 * @returns {{ doc: object, notes: string[] }} `notes` carries anything the
 *   operator has to be told about -- a repaired value, a dropped record.
 */
export function parseTakeoffDocument(raw) {
  const notes = [];
  if (!raw || typeof raw !== "object") {
    return { doc: emptyDocument(), notes: ["File is not a takeoff document."] };
  }
  if (raw.schema !== TAKEOFF_SCHEMA) {
    notes.push(`Unexpected schema "${raw.schema}" - loading anyway.`);
  }

  const sheets = (raw.sheets || []).map((s) => ({
    sheet_id: s.sheet_id,
    dims: { w: Number(s.dims?.w) || 0, h: Number(s.dims?.h) || 0 },
    feet_per_px: s.feet_per_px ?? null,
    scale_source: s.scale_source,
    scale_confirmed: s.scale_confirmed !== false,
  }));

  const { conditions, repaired } = repairConditionMultipliers(
    (raw.conditions || []).map((c) => pick(c, CONDITION_KEYS)),
  );
  if (repaired.length) {
    notes.push(`Repaired ${repaired.length} condition multiplier(s).`);
  }
  for (const c of conditions) {
    const errs = validateCondition(c);
    if (errs.length) notes.push(`Condition ${c?.id}: ${errs.join("; ")}`);
  }

  const sheetById = new Map(sheets.map((s) => [s.sheet_id, s]));
  const condById = new Map(conditions.map((c) => [c.id, c]));
  const shapes = [];
  for (const s of raw.shapes || []) {
    const kept = migrateWallHeight(
      pick(s, SHAPE_KEYS), sheetById.get(s.sheet_id), condById.get(s.condition_id), notes,
    );
    const errs = validateShape(kept);
    if (errs.length) {
      notes.push(`Dropped a measurement: ${errs.join("; ")}`);
      continue;
    }
    shapes.push(kept);
  }

  return {
    doc: {
      schema: TAKEOFF_SCHEMA,
      project_name: raw.project_name || "",
      units: raw.units === "metric" ? "metric" : undefined,
      sheets,
      conditions,
      shapes,
    },
    notes,
  };
}

export function emptyDocument() {
  return {
    schema: TAKEOFF_SCHEMA,
    project_name: "",
    units: undefined,
    sheets: [],
    conditions: [],
    shapes: [],
  };
}

/**
 * Load-time heal. A shape that ARRIVES without `computed` -- an import that
 * carried geometry only -- draws fine but reads as 0 in every summer and
 * silently zeroes its condition's totals. Price those, and only those.
 *
 * @returns {{ shapes: any[], healed: number }}
 */
export function healDocument(doc) {
  const sheetById = new Map((doc.sheets || []).map((s) => [s.sheet_id, s]));
  const condById = new Map((doc.conditions || []).map((c) => [c.id, c]));
  let healed = 0;
  const shapes = (doc.shapes || []).map((s) => {
    if (!needsMetrics(s)) return s;
    const sheet = sheetById.get(s.sheet_id);
    if (!sheet || !sheet.feet_per_px) return s;
    healed += 1;
    return {
      ...s,
      computed: priceShape(s, sheet.dims, sheet.feet_per_px, condById.get(s.condition_id)),
    };
  });
  return { shapes, healed };
}

/** Serialize to the JSON text that actually lands on disk. */
export const toJson = (doc) => JSON.stringify(doc, null, 2);

/** Parse JSON text from disk and run it through `parseTakeoffDocument`. */
export function fromJson(text) {
  let raw;
  try {
    raw = JSON.parse(text);
  } catch (e) {
    return { doc: emptyDocument(), notes: [`Could not parse the file: ${e.message}`] };
  }
  return parseTakeoffDocument(raw);
}
