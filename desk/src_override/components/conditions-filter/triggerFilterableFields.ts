// New file (no stock equivalent): fields offered to trigger conditions, per category.
import { createResource } from "frappe-ui";
import { getMeta } from "@/stores/meta";

const VIRTUAL_TICKET_FIELDS = [
  {
    label: "Ticket Event",
    value: "_ticket_event",
    fieldname: "_ticket_event",
  },
  {
    label: "Assignee",
    value: "_assignee",
    fieldname: "_assignee",
  },
  {
    label: "Tags",
    value: "_tags",
    fieldname: "_tags",
  },
  {
    label: "Comment (Private)",
    value: "_comment",
    fieldname: "_comment",
  },
  {
    label: "Comment Text (Private)",
    value: "_comment_text",
    fieldname: "_comment_text",
  },
  {
    label: "Communication (Public)",
    value: "_communication",
    fieldname: "_communication",
  },
  {
    label: "Communication Text (Public)",
    value: "_communication_text",
    fieldname: "_communication_text",
  },
  {
    label: "Communication Received On",
    value: "_communication_received_on",
    fieldname: "_communication_received_on",
  },
  {
    label: "Ticket Received On",
    value: "_ticket_received_on",
    fieldname: "_ticket_received_on",
  },
];

const EXCLUDED_FIELDS = new Set([
  "_assign",
  // Auto-managed by trigger/automation status-change logic; not directly settable.
  "hdx_solved_on",
  "hdx_direct_closed_on",
]);

export const triggerFilterableFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  params: {
    doctype: "HD Ticket",
    ignore_team_restrictions: true,
  },
  transform: (data) => {
    const SYSTEM_FIELDS = new Set([
      "name", "creation", "modified", "modified_by", "owner",
      "docstatus", "idx", "parent", "parentfield", "parenttype",
    ]);
    const real = data
      .filter((field) => !field.fieldname.startsWith("_") && !SYSTEM_FIELDS.has(field.fieldname) && !EXCLUDED_FIELDS.has(field.fieldname))
      .map((field) => ({
        label: field.label,
        value: field.fieldname,
        ...field,
      }));

    return [...VIRTUAL_TICKET_FIELDS, ...real];
  },
});

const CUSTOMER_SYSTEM_FIELDS = new Set([
  "name", "creation", "modified", "modified_by", "owner",
  "docstatus", "idx", "parent", "parentfield", "parenttype",
]);

/** Fields for the Requester (HD Customer) category. */
export const customerFilterableFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  params: { doctype: "HD Customer", ignore_team_restrictions: true },
  transform: (data) =>
    data
      .filter((f) => !f.fieldname.startsWith("_") && !CUSTOMER_SYSTEM_FIELDS.has(f.fieldname))
      .map((f) => ({ label: f.label, value: f.fieldname, ...f })),
});

/** Fields excluded from the AI Triage category (API Metadata and Debug sections). */
const AI_TRIAGE_EXCLUDED_FIELDS = new Set([
  "ticket",       // FK back to ticket
  "model",        // API Metadata
  "triaged_at",
  "tokens_in",
  "tokens_out",
  "raw_response", // Debug
  "error",
]);

const LAYOUT_FIELDTYPES = new Set([
  "Section Break", "Column Break", "Tab Break",
  "HTML", "Heading", "Button", "Fold",
]);

// Calling getMeta at module level triggers the fetch and caches it via frappe.desk.form.load.getdoctype.
const { getFields: _getAITriageFields } = getMeta("HDX Ticket Triage");

/**
 * Fields for the AI Triage (HDX Ticket Triage) category.
 * Backed by the meta store — no extra API call needed.
 * Exposes a `.data` getter so it is drop-in compatible with the createResource resources.
 */
export const aiTriageFilterableFields = {
  get data() {
    return _getAITriageFields()
      .filter(
        (f) =>
          !LAYOUT_FIELDTYPES.has(f.fieldtype) &&
          !f.fieldname.startsWith("_") &&
          !AI_TRIAGE_EXCLUDED_FIELDS.has(f.fieldname)
      )
      .map((f) => ({
        label: f.label,
        value: f.fieldname,
        fieldname: f.fieldname,
        fieldtype: f.fieldtype,
        options: f.options ?? "",
      }));
  },
};
