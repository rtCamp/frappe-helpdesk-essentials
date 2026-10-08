// New file (no stock equivalent): Jinja variable catalogue.
/**
 * Jinja variable autocomplete for macros, triggers, and automations.
 *
 * Context: { ticket: <HD Ticket>, customer: <HD Customer>, requester: <User>, current_user: <User> }
 */
import { getMeta } from "@/stores/meta";
import { computed } from "vue";
import { safeUserFields, type JinjaVar } from "./safeFields";

export type { JinjaVar };

const NO_VALUE_TYPES = new Set([
  "Section Break", "Column Break", "Tab Break",
  "Table", "Table MultiSelect", "HTML", "Button",
  "Heading", "Fold", "Geolocation", "Image", "Attach Image",
]);

interface DocField {
  fieldtype: string;
  hidden: boolean | 0 | 1;
  fieldname: string;
  label: string;
}

function fieldsFromMeta(
  doctype: string,
  prefix: string,
  group: string,
  excludeFieldnames?: Set<string>,
): JinjaVar[] {
  const { getFields } = getMeta(doctype);
  return (getFields() as DocField[])
    .filter((f) =>
      !NO_VALUE_TYPES.has(f.fieldtype) &&
      !f.hidden &&
      f.fieldname &&
      f.label &&
      !(excludeFieldnames?.has(f.fieldname))
    )
    .map((f) => ({ label: f.label, value: `${prefix}.${f.fieldname}`, group }));
}

export function useJinjaVariables() {
  // Trigger fetch if not already cached
  getMeta("HD Ticket");
  getMeta("HD Customer");
  getMeta("User");

  const variables = computed<JinjaVar[]>(() => [
    // All HD Ticket fields are exposed for read in templates. Write protection
    // is enforced separately by SENSITIVE_MACRO_FIELDS / the action field picker.
    ...fieldsFromMeta("HD Ticket", "ticket", "Ticket"),
    ...fieldsFromMeta("HD Customer", "customer", "Customer"),
    ...safeUserFields("requester", "Requester"),
    ...safeUserFields("current_user", "Current User"),
  ]);

  function filterVars(query: string): JinjaVar[] {
    const q = query.toLowerCase().trim();
    if (!q) return variables.value;
    return variables.value.filter(
      (v) => v.label.toLowerCase().includes(q) || v.value.toLowerCase().includes(q)
    );
  }

  return { variables, filterVars };
}
