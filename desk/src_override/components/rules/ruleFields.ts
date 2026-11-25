// New file (no stock equivalent): fields offered to trigger and automation
// conditions and actions: HD Ticket and HD Customer fields plus the virtual
// ticket fields each rule kind evaluates.
import { filterableFields } from "@/components/conditions-filter/filterableFields";
import { __ } from "@/translation";
import { createResource } from "frappe-ui";

export type RuleKind = "trigger" | "automation";

export interface RuleField {
  label: string;
  value: string;
  fieldname: string;
  fieldtype?: string;
  options?: string;
}

export const SYSTEM_FIELDS = new Set([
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

// Maintained by the rule engine on status changes, so conditions skip them.
const ENGINE_FIELDS = new Set(["hdx_solved_on", "hdx_direct_closed_on"]);

function virtualField(
  label: string,
  fieldname: string,
  fieldtype?: string
): RuleField {
  return { label, value: fieldname, fieldname, fieldtype };
}

const ASSIGNEE = virtualField(__("Assignee"), "_assignee");
const TAGS = virtualField(__("Tags"), "_tags");
const COMMENT = virtualField(__("Comment (Private)"), "_comment");
const COMMUNICATION = virtualField(
  __("Communication (Public)"),
  "_communication"
);

const TRIGGER_FIELDS = [
  virtualField(__("Ticket Event"), "_ticket_event"),
  ASSIGNEE,
  TAGS,
  COMMENT,
  virtualField(__("Comment Text (Private)"), "_comment_text"),
  COMMUNICATION,
  virtualField(__("Communication Text (Public)"), "_communication_text"),
  virtualField(__("Communication Received On"), "_communication_received_on"),
  virtualField(__("Ticket Received On"), "_ticket_received_on"),
];

// Automations compare hours since an event as a number.
const TIME = "TimeComparison";

const AUTOMATION_TIME_FIELDS = [
  virtualField(__("Hours since created"), "_hours_since_created", TIME),
  virtualField(__("Hours since update"), "_hours_since_update", TIME),
  virtualField(
    __("Hours since requester update"),
    "_hours_since_requester_update",
    TIME
  ),
  virtualField(
    __("Hours since assignee update"),
    "_hours_since_assignee_update",
    TIME
  ),
];

// One "Hours since <status>" field per HD Ticket Status.
const statusTimeFields = createResource({
  url: "frappe.client.get_list",
  params: {
    doctype: "HD Ticket Status",
    fields: ["name"],
    order_by: "order asc",
  },
  transform: (statuses: { name: string }[]) =>
    statuses.map(({ name }) =>
      virtualField(
        __("Hours since {0}", [name]),
        `_hours_since_status_${name.replace(/[^a-zA-Z0-9_]/g, "_")}`,
        TIME
      )
    ),
});

export const customerFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  params: { doctype: "HD Customer", ignore_team_restrictions: true },
  transform: (data: RuleField[]) =>
    data
      .filter(
        (field) =>
          !field.fieldname.startsWith("_") &&
          !SYSTEM_FIELDS.has(field.fieldname)
      )
      .map((field) => ({ ...field, value: field.fieldname })),
});

/** HD Ticket fields without the system fields. */
export function ticketFields(): RuleField[] {
  return ((filterableFields.data as RuleField[]) ?? []).filter(
    (field) => !SYSTEM_FIELDS.has(field.fieldname)
  );
}

/** The fields a condition of the given category can test. */
export function conditionFields(kind: RuleKind, category: string): RuleField[] {
  if (category === "Requester") return customerFields.data ?? [];
  if (category !== "Ticket") return [];
  const virtual =
    kind === "trigger"
      ? TRIGGER_FIELDS
      : [
          ...AUTOMATION_TIME_FIELDS,
          ...(statusTimeFields.data ?? []),
          ASSIGNEE,
          TAGS,
          COMMENT,
          COMMUNICATION,
        ];
  return [
    ...virtual,
    ...ticketFields().filter((field) => !ENGINE_FIELDS.has(field.fieldname)),
  ];
}

/** Fetches the field lists the rule editors of the given kind use. */
export function loadRuleFields(kind: RuleKind) {
  const resources = [filterableFields, customerFields];
  if (kind === "automation") resources.push(statusTimeFields);
  for (const resource of resources) {
    if (!resource.fetched && !resource.loading) resource.fetch();
  }
}
