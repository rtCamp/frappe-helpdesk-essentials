// New file (no stock equivalent): macro types and the AI triage injection keys.
import type { ComputedRef, InjectionKey, Ref } from "vue";
import type { TicketTriageData } from "@/composables/useTicketTriage";

export interface MacroListItem {
  name: string;
  title: string;
  description: string;
  available_for: "Global" | "Team" | "Personal";
  has_response: boolean;
  owner: string;
}

interface MacroFieldUpdate {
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

// The ticket page provides its triage data and reload/re-triage actions to the
// sidebar and header.
export const HDXTicketTriageSymbol: InjectionKey<
  ComputedRef<TicketTriageData | null>
> = Symbol("HDXTicketTriage");

export const HDXTriageReloadSymbol: InjectionKey<() => void> =
  Symbol("HDXTriageReload");

export const HDXTriageRetriageSymbol: InjectionKey<() => void> =
  Symbol("HDXTriageRetriage");

export const HDXTriageAwaitingSymbol: InjectionKey<Ref<boolean>> =
  Symbol("HDXTriageAwaiting");
