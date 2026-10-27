// New file (no stock equivalent): FormView helpers for depends_on, child rows
// and change detection.

import type { ChildMetaField, ChildRow, Field } from "./types";

/** Evaluates a Frappe `depends_on` expression against a document. */
export const evaluateDependsOn = (
  expression: string | undefined,
  doc: Record<string, unknown>
): boolean => {
  if (!expression) return true;
  let result: unknown = null;
  if (expression.substring(0, 5) === "eval:") {
    try {
      result = evalExpression(expression.substring(5), { doc });
    } catch {
      result = false;
    }
  } else if (expression.substring(0, 4) === "doc.") {
    result = doc[expression.substring(4)];
  } else {
    const value = doc[expression];
    result = Array.isArray(value) ? !!value.length : !!value;
  }
  return !!result;
};

const evalExpression = (
  code: string,
  context: Record<string, unknown> = {}
) => {
  const variableNames = Object.keys(context);
  const variables = Object.values(context);
  const wrapped = `let out = ${code}; return out`;
  const evaluate = new Function(...variableNames, wrapped);
  return evaluate(...variables);
};

/** Builds the fields of one child row (matched by idx, else by name). */
export const enrichChildMeta = (
  childMeta: ChildMetaField[],
  values: ChildRow[],
  name: string,
  idx?: number
): Field[] => {
  const matchedRow =
    idx !== undefined
      ? values.find((row) => row.idx === idx)
      : values.find((row) => row.name === name);

  return childMeta.map((meta) => {
    const rawValue = matchedRow ? matchedRow[meta.fieldname] : null;
    const routeValue = matchedRow ? matchedRow[meta.fieldname] : undefined;
    const titleFieldValue =
      meta.title_field && matchedRow
        ? matchedRow[`${meta.fieldname}_title_value`]
        : undefined;
    const isLinkField =
      meta.fieldtype === "Link" || meta.fieldtype === "Dynamic Link";
    const link =
      isLinkField && routeValue && meta.options
        ? {
            route: `/app/${meta.options
              .toLowerCase()
              .replace(/[_\s]/g, "-")}/${encodeURIComponent(
              String(routeValue)
            )}`,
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

/** Flattens fields into a fieldname to value map for depends_on checks. */
export const mapFieldsToObject = (
  fields: Array<{ fieldname: string; fieldtype: string; value: unknown }>
): Record<string, unknown> => {
  return fields.reduce((values, field) => {
    values[field.fieldname] = field.value ?? "";
    return values;
  }, {} as Record<string, unknown>);
};

/** Deep equality for plain values, arrays and objects. */
export const isEqual = (a: unknown, b: unknown): boolean => {
  if (a === b) return true;
  if (a == null || b == null) return false;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false;
    return a.every((item, index) => isEqual(item, b[index]));
  }
  if (typeof a === "object" && typeof b === "object") {
    const keysA = Object.keys(a as Record<string, unknown>);
    const keysB = Object.keys(b as Record<string, unknown>);
    if (keysA.length !== keysB.length) return false;
    return keysA.every((key) =>
      isEqual(
        (a as Record<string, unknown>)[key],
        (b as Record<string, unknown>)[key]
      )
    );
  }
  return false;
};
