// New file (no stock equivalent): HD Ticket field types a macro may not set.
// Mirrors EXCLUDED_FIELDTYPES in hdx_macro.py. Protected fields come from the
// server in get_ui_context's protected_fields.macro.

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
