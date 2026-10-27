// New file (no stock equivalent): fields offered to trigger conditions: virtual
// ticket fields, HD Ticket fields and HD Customer fields.
import { createResource } from "frappe-ui";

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

const SYSTEM_FIELDS = new Set([
  "name",
  "creation",
  "modified",
  "modified_by",
  "owner",
  "docstatus",
  "idx",
  "parent",
  "parentfield",
  "parenttype",
]);

const EXCLUDED_FIELDS = new Set([
  "_assign",
  // Maintained by the rule engine on status changes.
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
    const real = data
      .filter(
        (field) =>
          !field.fieldname.startsWith("_") &&
          !SYSTEM_FIELDS.has(field.fieldname) &&
          !EXCLUDED_FIELDS.has(field.fieldname)
      )
      .map((field) => ({
        label: field.label,
        value: field.fieldname,
        ...field,
      }));

    return [...VIRTUAL_TICKET_FIELDS, ...real];
  },
});

// Fields for the Requester (HD Customer) category.
export const customerFilterableFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  params: { doctype: "HD Customer", ignore_team_restrictions: true },
  transform: (data) =>
    data
      .filter(
        (field) =>
          !field.fieldname.startsWith("_") &&
          !SYSTEM_FIELDS.has(field.fieldname)
      )
      .map((field) => ({
        label: field.label,
        value: field.fieldname,
        ...field,
      })),
});
