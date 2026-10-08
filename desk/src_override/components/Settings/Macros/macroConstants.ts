// New file (no stock equivalent): HD Ticket fields and field types a macro may not set.
// Mirrors EXCLUDED_FIELDTYPES and SENSITIVE_MACRO_FIELDS in hdx_macro.py.
// Keep in sync with the backend — the backend rejects actions targeting these
// fields/fieldtypes; the frontend hides them from the picker to avoid errors.

export const EXCLUDED_FIELDTYPES = new Set([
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
]);

// Mirror of SENSITIVE_MACRO_FIELDS in hdx_macro.py.
export const EXCLUDED_FIELDNAMES = new Set([
  // SLA configuration and timestamps
  "sla",
  "service_level_agreement_creation",
  "agreement_status",
  "response_by",
  "resolution_by",
  "first_responded_on",
  "resolution_date",
  "last_agent_response",
  "last_customer_response",
  "opening_date",
  "opening_time",
  "on_hold_since",
  "raised_outside_working_hours",
  // Computed SLA metrics
  "total_hold_time",
  "first_response_time",
  "avg_response_time",
  "resolution_time",
  "user_resolution_time",
  // Customer feedback
  "feedback_rating",
  "feedback",
  "feedback_extra",
  "hdx_satisfaction_offered",
  // State-machine / system-managed
  "status_category",
  "is_merged",
  "merged_with",
  "via_customer_portal",
  "ticket_split_from",
  "template",
  "key",
  // Locked once set; macros cannot target it.
  "customer",
]);
