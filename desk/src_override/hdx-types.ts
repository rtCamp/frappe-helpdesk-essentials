// New file (no stock equivalent): types shared by the Helpdesk Extended macro screens.

export interface MacroAction {
  field: string;
  value: string;
}

export interface MacroTeam {
  team: string;
}

export interface MacroListItem {
  name: string;
  title: string;
  description: string;
  available_for: "Global" | "Team" | "Personal";
  has_response: boolean;
  owner: string;
}

export interface MacroFieldUpdate {
  field: string;
  label: string;
  fieldtype: string;
  options: string | null;
  current_value: unknown;
  new_value: unknown;
}

export interface MacroPreviewResult {
  field_updates: MacroFieldUpdate[];
  response: string | null;
  response_type?: string;
  attachments?: { name: string; file_name: string; file_url: string }[];
}

// AI triage: the ticket page provides its triage row, and reload / re-triage actions, to the sidebar and header.

import type { ComputedRef, InjectionKey } from "vue";
import type { TicketTriageData } from "@/composables/useTicketTriage";

export const HDXTicketTriageSymbol: InjectionKey<ComputedRef<TicketTriageData | null>> =
  Symbol("HDXTicketTriage");

export const HDXTriageReloadSymbol: InjectionKey<() => void> = Symbol("HDXTriageReload");

export const HDXTriageRetriageSymbol: InjectionKey<() => void> = Symbol("HDXTriageRetriage");
