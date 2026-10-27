// New file (no stock equivalent): Jinja variable autocomplete for macros,
// triggers and automations. Template context: ticket (HD Ticket), customer
// (HD Customer), requester and current_user (User).
import { getMeta } from "@/stores/meta";
import { computed } from "vue";
import { safeUserFields, type JinjaVar } from "./safeFields";

export type { JinjaVar };

const NO_VALUE_TYPES = new Set([
  "Section Break",
  "Column Break",
  "Tab Break",
  "Table",
  "Table MultiSelect",
  "HTML",
  "Button",
  "Heading",
  "Fold",
  "Geolocation",
  "Image",
  "Attach Image",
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
  excludeFieldnames?: Set<string>
): JinjaVar[] {
  const { getFields } = getMeta(doctype);
  return (getFields() as DocField[])
    .filter(
      (f) =>
        !NO_VALUE_TYPES.has(f.fieldtype) &&
        !f.hidden &&
        f.fieldname &&
        f.label &&
        !excludeFieldnames?.has(f.fieldname)
    )
    .map((f) => ({ label: f.label, value: `${prefix}.${f.fieldname}`, group }));
}

export function useJinjaVariables() {
  // Load the metas; the computed below fills in once they arrive.
  getMeta("HD Ticket");
  getMeta("HD Customer");
  getMeta("User");

  const variables = computed<JinjaVar[]>(() => [
    // Every HD Ticket field is readable in templates. Which fields actions may
    // write is restricted separately (protected_fields).
    ...fieldsFromMeta("HD Ticket", "ticket", "Ticket"),
    ...fieldsFromMeta("HD Customer", "customer", "Customer"),
    ...safeUserFields("requester", "Requester"),
    ...safeUserFields("current_user", "Current User"),
  ]);

  function filterVars(query: string): JinjaVar[] {
    const q = query.toLowerCase().trim();
    if (!q) return variables.value;
    return variables.value.filter(
      (v) =>
        v.label.toLowerCase().includes(q) || v.value.toLowerCase().includes(q)
    );
  }

  return { variables, filterVars };
}
