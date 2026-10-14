// New file (no stock equivalent): ticket fields rule templates may render; mirrors frappe_helpdesk_extended/rules/jinja.py.
/**
 * Shared allowlist for Jinja template variable fields.
 * Must stay in sync with ALLOWED_FIELDS in frappe_helpdesk_extended/rules/jinja.py.
 */

import { getMeta } from "@/stores/meta";

export interface JinjaVar {
  value: string;
  label: string;
  group: string;
}

// Mirror of ALLOWED_FIELDS in frappe_helpdesk_extended/rules/jinja.py
export const ALLOWED_FIELDS = new Set([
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

export function safeUserFields(prefix: string, group: string): JinjaVar[] {
  const { getFields } = getMeta("User");
  return (getFields() as DocField[])
    .filter((f) => ALLOWED_FIELDS.has(f.fieldname) && f.label)
    .map((f) => ({ label: f.label, value: `${prefix}.${f.fieldname}`, group }));
}
