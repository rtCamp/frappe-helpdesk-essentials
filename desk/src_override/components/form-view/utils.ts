// New file (no stock equivalent): meta-driven form helpers.
/**
 * Override: Utility functions for the FormView component system,
 * including depends_on evaluation and child meta enrichment.
 */

import type { ChildMetaField, ChildRow, Field } from "./types";

/**
 * Evaluate a frappe `depends_on` expression against a document context.
 */
export const evaluateDependsOn = (
  expression: string | undefined,
  doc: Record<string, unknown>
): boolean => {
  if (!expression) return true;
  let out: unknown = null;
  if (expression.substring(0, 5) === "eval:") {
    try {
      out = evalExpression(expression.substring(5), { doc });
    } catch {
      out = false;
    }
  } else if (expression.substring(0, 4) === "doc.") {
    out = doc[expression.substring(4)];
  } else {
    const value = doc[expression];
    if (Array.isArray(value)) {
      out = !!value.length;
    } else {
      out = !!value;
    }
  }
  return !!out;
};

const evalExpression = (
  code: string,
  context: Record<string, unknown> = {}
) => {
  const variableNames = Object.keys(context);
  const variables = Object.values(context);
  const wrapped = `let out = ${code}; return out`;
  const fn = new Function(...variableNames, wrapped);
  return fn(...variables);
};

/**
 * Transform ChildMetaField[] into Field[] with resolved values from a child row.
 */
export const enrichChildMeta = (
  childMeta: ChildMetaField[],
  values: ChildRow[],
  name: string,
  idx?: number
): Field[] => {
  const matchedValue =
    idx !== undefined
      ? values.find((v) => v.idx === idx)
      : values.find((v) => v.name === name);

  return childMeta.map((meta) => {
    const rawValue = matchedValue ? matchedValue[meta.fieldname] : null;
    const routeValue = matchedValue ? matchedValue[meta.fieldname] : undefined;
    const titleFieldValue =
      meta.title_field && matchedValue
        ? matchedValue[`${meta.fieldname}_title_value`]
        : undefined;
    const isLinkField =
      meta.fieldtype === "Link" || meta.fieldtype === "Dynamic Link";
    const link =
      isLinkField && routeValue && meta.options
        ? {
            route: `/app/${meta.options
              .toLowerCase()
              .replace(/[_\s]/g, "-")}/${encodeURIComponent(String(routeValue))}`,
            name: String(routeValue),
            ...(titleFieldValue
              ? { title_field_value: String(titleFieldValue) }
              : {}),
          }
        : undefined;

    return {
      fieldtype: meta.fieldtype,
      label: meta.label ?? undefined,
      value: rawValue as string | number | null,
      reqd: meta.reqd,
      read_only: meta.read_only,
      options: meta.options,
      description: meta.description ?? null,
      fieldname: meta.fieldname,
      depends_on: undefined,
      fetch_from: meta.fetch_from ?? null,
      link,
      link_filters: meta.link_filters,
      query: meta.query,
      hidden: undefined,
      child_meta: undefined,
    } as Field;
  });
};

/**
 * Build a flat key/value map from an array of field definitions (for depends_on evaluation).
 */
export const mapFieldsToObject = (
  fields: Array<{ fieldname: string; fieldtype: string; value: unknown }>
): Record<string, unknown> => {
  return fields.reduce(
    (acc, f) => {
      acc[f.fieldname] = f.value ?? "";
      return acc;
    },
    {} as Record<string, unknown>
  );
};

/**
 * Deep equality check (simplified for form diff).
 */
export const isEqual = (a: unknown, b: unknown): boolean => {
  if (a === b) return true;
  if (a == null || b == null) return false;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false;
    return a.every((v, i) => isEqual(v, b[i]));
  }
  if (typeof a === "object" && typeof b === "object") {
    const keysA = Object.keys(a as Record<string, unknown>);
    const keysB = Object.keys(b as Record<string, unknown>);
    if (keysA.length !== keysB.length) return false;
    return keysA.every((k) =>
      isEqual(
        (a as Record<string, unknown>)[k],
        (b as Record<string, unknown>)[k]
      )
    );
  }
  return false;
};
