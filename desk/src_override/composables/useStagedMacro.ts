// New file (no stock equivalent): the macro staged on a ticket. Its field
// changes are sent with the next reply or comment in one request
// (rules.macros.submit_ticket_changes). Stored in localStorage like the draft,
// so a refresh keeps both. One ref per ticket, shared by the communication
// area that stages it and the editors that send it.
import { StorageSerializers, useStorage } from "@vueuse/core";
import type { Ref } from "vue";

type StagedMacro = {
  name: string;
  title: string;
  /** "Label: value" per change */
  changes: string[];
};

const stagedByTicket = new Map<string, Ref<StagedMacro | null>>();

export function useStagedMacro(ticketId: string): Ref<StagedMacro | null> {
  let staged = stagedByTicket.get(ticketId);
  if (!staged) {
    staged = useStorage<StagedMacro | null>(
      `hdxStagedMacro${ticketId}`,
      null,
      undefined,
      { serializer: StorageSerializers.object }
    );
    stagedByTicket.set(ticketId, staged);
  }
  return staged;
}
