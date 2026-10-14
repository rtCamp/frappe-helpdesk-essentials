// New file (no stock equivalent): a ticket's AI triage row, kept fresh over the socket, and re-triage.
import { globalStore } from "@/stores/globalStore";
import { createResource,toast } from "frappe-ui";
import { computed, onMounted, onBeforeUnmount, watch } from "vue";

// Shape returned by frappe_helpdesk_extended.ai_triage.api.get_ticket_triage
export interface TicketTriageData {
  name: string;
  status: "Pending" | "Completed" | "Failed";
  intent?: string;
  intent_title?: string;
  sub_intent?: string;
  sub_intent_title?: string;
  sentiment?: string;
  sentiment_icon?: string;
  language?: string;
  priority?: string;
  summary?: string;
  confidence_intent?: number;
  confidence_sentiment?: number;
  confidence_language?: number;
  model?: string;
  triaged_at?: string | null;
  tokens_in?: number;
  tokens_out?: number;
  error?: string;
  /** Server-computed — see frappe_helpdesk_extended.ai_triage.api.get_ticket_triage */
  awaiting_created_triggers?: 0 | 1;
  /** Seconds until the freeze auto-expires; null once unfrozen */
  freeze_seconds_remaining?: number | null;
}

/**
 * Composable for AI triage data for a single ticket. `getTicketId` returning "" (e.g. AI triage off)
 * fetches nothing.
 *
 * - Fetches triage data via `frappe_helpdesk_extended.ai_triage.api.get_ticket_triage`
 * - Automatically reloads when the socket emits `hdx:triage_complete`
 * - Exposes `retriage()` to manually re-trigger AI triage
 * - Exposes `isAwaitingTriage`: true while the ticket is frozen waiting for its
 *   *first* triage and the deferred "created" trigger pass that follows it
 *
 * @param ticketId - reactive ref or computed returning the ticket name
 *
 * @example
 * const { triage, triageLoading, retriage } = useTicketTriage(ticketId);
 */
export function useTicketTriage(getTicketId: () => string) {
  const { $socket } = globalStore();

  // ── Fetch ──────────────────────────────────────────────────────────────────
  const triageResource = createResource<TicketTriageData>({
    url: "frappe_helpdesk_extended.ai_triage.api.get_ticket_triage",
    method: "GET",
    auto: false,
  });

  function fetchTriage(id: string) {
    triageResource.submit({ ticket: id });
  }

  watch(
    getTicketId,
    (id) => {
      if (id) fetchTriage(id);
    },
    { immediate: true }
  );

  // ── Realtime ───────────────────────────────────────────────────────────────
  function onTriageComplete(data: { ticket_id: string }) {
    const id = getTicketId();
    if (id && data.ticket_id == id) {
      fetchTriage(id);
    }
  }

  onMounted(() => {
    $socket.on("hdx:triage_complete", onTriageComplete);
  });

  onBeforeUnmount(() => {
    $socket.off("hdx:triage_complete", onTriageComplete);
  });

  // ── Safety-net unlock timer ──────────────────────────────────────────────────
  // Timeout lift fires no socket event, so schedule our own refetch.
  let unlockTimer: ReturnType<typeof setTimeout> | null = null;

  function clearUnlockTimer() {
    if (unlockTimer !== null) {
      clearTimeout(unlockTimer);
      unlockTimer = null;
    }
  }

  watch(
    () => triageResource.data as TicketTriageData | null,
    (data) => {
      clearUnlockTimer();
      const seconds = data?.freeze_seconds_remaining;
      if (data?.awaiting_created_triggers && typeof seconds === "number") {
        unlockTimer = setTimeout(() => reloadTriage(), seconds * 1000);
      }
    }
  );

  onBeforeUnmount(clearUnlockTimer);

  // ── Retriage ───────────────────────────────────────────────────────────────
  const retriageResource = createResource({
    url: "frappe_helpdesk_extended.ai_triage.api.retriage_ticket",
    auto: false,
    onSuccess: () => {
      const id = getTicketId();
      if (id) fetchTriage(id);
      toast.success("AI triage enqueued. It may take a moment to complete.");
    },
    onError: () => {
      toast.error("Failed to enqueue AI triage. Please try again.");
    },
  });

  function retriage() {
    const id = getTicketId();
    if (!id) return;
    retriageResource.submit({ ticket: id });
  }

  // ── Derived ────────────────────────────────────────────────────────────────
  const triage = computed<TicketTriageData | null>(
    () => triageResource.data ?? null
  );

  const triageLoading = computed(() => triageResource.loading);
  const retriageLoading = computed(() => retriageResource.loading);

  // False during a manual re-triage — only the first triage freezes the ticket.
  const isAwaitingTriage = computed(
    () => Boolean(triageResource.data?.awaiting_created_triggers)
  );

  function reloadTriage() {
    const id = getTicketId();
    if (id) fetchTriage(id);
  }

  return {
    /** The triage record, or null if none exists yet */
    triage,
    /** True while the fetch is in-flight */
    triageLoading,
    /** Manually re-trigger AI triage for this ticket */
    retriage,
    /** True while the retriage request is in-flight */
    retriageLoading,
    /** Re-fetch the triage record */
    reloadTriage,
    /** True while the ticket is frozen awaiting its first triage + created triggers */
    isAwaitingTriage,
  };
}
