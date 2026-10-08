// New file (no stock equivalent): "hours since status" fields, one per HD Ticket Status.

import { createResource } from "frappe-ui";

/**
 * Resource to fetch all HD Ticket Statuses and return virtual 'Hours since <status>' fields.
 */
export const statusTimeFieldsResource = createResource({
  url: "frappe.client.get_list",
  params: {
    doctype: "HD Ticket Status",
    fields: ["name"],
    order_by: "order asc",
  },
  transform: (statuses) => {
    return statuses.map((status: { name: string }) => {
      const safe = status.name.replace(/[^a-zA-Z0-9_]/g, "_");
      return {
        label: `Hours since ${status.name}`,
        value: `_hours_since_status_${safe}`,
        fieldname: `_hours_since_status_${safe}`,
        fieldtype: "TimeComparison",
        _status_name: status.name,
      };
    });
  },
});

/**
 * Async helper to get the status time fields (for use in getVirtualTicketFields).
 */
export async function fetchStatusTimeFields() {
  await statusTimeFieldsResource.fetch();
  return statusTimeFieldsResource.data ?? [];
}
