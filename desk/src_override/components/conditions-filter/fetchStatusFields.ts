// New file (no stock equivalent): virtual "Hours since <status>" condition
// fields, one per HD Ticket Status.

import { __ } from "@/translation";
import { createResource } from "frappe-ui";

const statusTimeFieldsResource = createResource({
  url: "frappe.client.get_list",
  params: {
    doctype: "HD Ticket Status",
    fields: ["name"],
    order_by: "order asc",
  },
  transform: (statuses) => {
    return statuses.map((status: { name: string }) => {
      const slug = status.name.replace(/[^a-zA-Z0-9_]/g, "_");
      return {
        label: __("Hours since {0}", [status.name]),
        value: `_hours_since_status_${slug}`,
        fieldname: `_hours_since_status_${slug}`,
        fieldtype: "TimeComparison",
        _status_name: status.name,
      };
    });
  },
});

export async function fetchStatusTimeFields() {
  await statusTimeFieldsResource.fetch();
  return statusTimeFieldsResource.data ?? [];
}
