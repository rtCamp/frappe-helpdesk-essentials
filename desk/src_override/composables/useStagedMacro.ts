// New file (no stock equivalent): the macro staged on a ticket. Its field
// changes are shown in the sidebar (tinted) and sent with the next reply or
// comment in one request (rules.macros.submit_ticket_changes). Stored in
// localStorage like the draft, so a refresh keeps both. One ref per ticket,
// shared by the communication area that stages it, the editors that send it
// and the sidebar that shows it.
import { StorageSerializers, useStorage } from "@vueuse/core";
import { effectScope, type Ref } from "vue";

export type StagedUpdate = {
  field: string;
  label: string;
  /** The value the macro sets */
  value: unknown;
  /** "Label: value", for the staged-macro bar */
  text: string;
};

export type StagedMacro = {
  name: string;
  title: string;
  updates: StagedUpdate[];
  /** Fields the agent changed by hand after staging: the macro leaves them alone */
  skip: string[];
};

const stagedByTicket = new Map<string, Ref<StagedMacro | null>>();

export function useStagedMacro(ticketId: string): Ref<StagedMacro | null> {
  let staged = stagedByTicket.get(ticketId);
  if (!staged) {
    // A detached scope: the ref outlives the component that first asked for
    // it, and keeps saving to localStorage when the ticket page is opened again.
    staged = effectScope(true).run(() =>
      useStorage<StagedMacro | null>(
        `hdxStagedMacro${ticketId}`,
        null,
        undefined,
        { serializer: StorageSerializers.object }
      )
    )!;
    // An entry saved by an earlier version has no updates: drop it.
    if (staged.value && !Array.isArray(staged.value.updates)) staged.value = null;
    stagedByTicket.set(ticketId, staged);
  }
  return staged;
}

export function stagedUpdate(
  staged: StagedMacro | null,
  field: string
): StagedUpdate | undefined {
  return staged?.updates.find((update) => update.field === field);
}

/** After the agent sets a staged field by hand: the macro no longer sets it. */
export function unstageField(staged: Ref<StagedMacro | null>, field: string) {
  const macro = staged.value;
  if (!macro || !stagedUpdate(macro, field)) return;
  staged.value = {
    ...macro,
    updates: macro.updates.filter((update) => update.field !== field),
    skip: [...macro.skip, field],
  };
}

export function splitTags(value: unknown): string[] {
  return String(value ?? "")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
}
