// New file (no stock equivalent): the macro an agent picked on a ticket, whose changes wait for the message.
// The reply or comment editor sends them with it in one request (rules.macros.submit_ticket_changes).
// Kept with the ticket's draft, so a refresh keeps text and changes together; one ref per ticket, shared by
// the communication area that stages it and the editors that send it.
import { StorageSerializers, useStorage } from "@vueuse/core";
import type { Ref } from "vue";

export type StagedMacro = {
  name: string;
  title: string;
  /** "Label: value" per change, for the bar and its tooltip */
  changes: string[];
};

const refs = new Map<string, Ref<StagedMacro | null>>();

export function useStagedMacro(ticketId: string): Ref<StagedMacro | null> {
  let staged = refs.get(ticketId);
  if (!staged) {
    staged = useStorage<StagedMacro | null>(
      `hdxStagedMacro${ticketId}`,
      null,
      undefined,
      { serializer: StorageSerializers.object }
    );
    refs.set(ticketId, staged);
  }
  return staged;
}
