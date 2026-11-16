// New file (no stock equivalent): fields offered to automation conditions:
// virtual time-based ticket fields, HD Ticket fields and HD Customer fields.
import { __ } from "@/translation";
import { createResource } from "frappe-ui";
import { fetchStatusTimeFields } from "./fetchStatusFields";
import { shallowRef } from "vue";

type VirtualTicketField = {
  label: string;
  value: string;
  fieldname: string;
  fieldtype?: string;
};

export const virtualTicketFieldsRef = shallowRef<VirtualTicketField[]>([
  {
    label: __("Hours since created"),
    value: "_hours_since_created",
    fieldname: "_hours_since_created",
    fieldtype: "TimeComparison",
  },
  {
    label: __("Hours since update"),
    value: "_hours_since_update",
    fieldname: "_hours_since_update",
    fieldtype: "TimeComparison",
  },
  {
    label: __("Hours since requester update"),
    value: "_hours_since_requester_update",
    fieldname: "_hours_since_requester_update",
    fieldtype: "TimeComparison",
  },
  {
    label: __("Hours since assignee update"),
    value: "_hours_since_assignee_update",
    fieldname: "_hours_since_assignee_update",
    fieldtype: "TimeComparison",
  },
  {
    label: __("Assignee"),
    value: "_assignee",
    fieldname: "_assignee",
  },
  {
    label: __("Tags"),
    value: "_tags",
    fieldname: "_tags",
  },
  {
    label: __("Comment (Private)"),
    value: "_comment",
    fieldname: "_comment",
  },
  {
    label: __("Communication (Public)"),
    value: "_communication",
    fieldname: "_communication",
  },
]);

// Per-status time fields load on import and go after the four static time
// fields; the field list resource is then refetched to include them.
async function loadVirtualTicketFields() {
  const statusFields = await fetchStatusTimeFields();
  virtualTicketFieldsRef.value = [
    ...virtualTicketFieldsRef.value.slice(0, 4),
    ...statusFields,
    ...virtualTicketFieldsRef.value.slice(4),
  ];
  if (
    automationFilterableFields &&
    typeof automationFilterableFields.refresh === "function"
  ) {
    automationFilterableFields.refresh();
  }
}
loadVirtualTicketFields();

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

export const automationFilterableFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  params: {
    doctype: "HD Ticket",
    ignore_team_restrictions: true,
  },
  transform(data) {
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
    return [...virtualTicketFieldsRef.value, ...real];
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
