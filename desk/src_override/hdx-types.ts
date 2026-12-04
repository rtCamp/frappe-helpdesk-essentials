// New file (no stock equivalent): macro types.

export interface MacroListItem {
  name: string;
  title: string;
  description: string;
  available_for: "Global" | "Team" | "Personal";
  has_response: boolean;
}

// Shape returned by frappe_helpdesk_essentials.rules.macros.preview_macro
export interface MacroPreviewResult {
  field_updates: { field: string; label: string; new_value: unknown }[];
  response: string | null;
  response_type?: string;
}
