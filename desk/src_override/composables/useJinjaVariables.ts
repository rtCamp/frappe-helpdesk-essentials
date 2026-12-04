// New file (no stock equivalent): the template variables of macros, triggers
// and automations, as paths: ticket (HD Ticket), customer (HD Customer),
// requester and current_user (User).
import { getMeta } from "@/stores/meta";
import { computed } from "vue";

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

// The User fields templates may render. Must stay in sync with ALLOWED_FIELDS
// in frappe_helpdesk_essentials/rules/jinja.py.
const USER_FIELDS = new Set([
  "first_name",
  "last_name",
  "middle_name",
  "full_name",
  "username",
  "email",
  "email_id",
  "mobile_no",
  "phone",
  "gender",
  "language",
  "time_zone",
]);

interface DocField {
  fieldtype: string;
  hidden: boolean | 0 | 1;
  fieldname: string;
  label: string;
}

function fieldPaths(
  fields: DocField[],
  prefix: string,
  include: (field: DocField) => boolean
): string[] {
  return fields
    .filter((f) => f.fieldname && f.label && include(f))
    .map((f) => `${prefix}.${f.fieldname}`);
}

const hasValue = (f: DocField) => !NO_VALUE_TYPES.has(f.fieldtype) && !f.hidden;
const isUserField = (f: DocField) => USER_FIELDS.has(f.fieldname);

export function useJinjaVariables() {
  // The metas load in the background; the list fills in once they arrive.
  const ticketMeta = getMeta("HD Ticket");
  const customerMeta = getMeta("HD Customer");
  const userMeta = getMeta("User");

  return computed<string[]>(() => {
    const userFields = userMeta.getFields() as DocField[];
    return [
      // Every HD Ticket field is readable in templates. Which fields actions
      // may write is restricted separately (protected_fields).
      ...fieldPaths(ticketMeta.getFields() as DocField[], "ticket", hasValue),
      ...fieldPaths(
        customerMeta.getFields() as DocField[],
        "customer",
        hasValue
      ),
      ...fieldPaths(userFields, "requester", isUserField),
      ...fieldPaths(userFields, "current_user", isUserField),
    ];
  });
}
