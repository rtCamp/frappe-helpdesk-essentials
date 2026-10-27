// New file (no stock equivalent): a ticket's AI triage fields, refreshed on the
// hdx:triage_complete socket event, and re-triage.
import { globalStore } from "@/stores/globalStore";
import { createResource, toast } from "frappe-ui";
import { computed, onMounted, onBeforeUnmount, watch } from "vue";

// Shape returned by frappe_helpdesk_extended.ai_triage.api.get_ticket_triage
export interface TicketTriageData {
  ticket: string;
  status: "Pending" | "Completed" | "Failed";
  intent?: string;
  sub_intent?: string;
  sentiment?: string;
  language?: string;
  priority?: string;
  summary?: string;
  confidence_intent?: number;
  confidence_sentiment?: number;
  confidence_language?: number;
  /** The provider's error when the last run failed */
  error?: string | null;
  /** Ticket is frozen until its first triage and the created-trigger pass run */
  awaiting_created_triggers?: 0 | 1;
  /** Seconds until the freeze auto-expires; null once unfrozen */
  freeze_seconds_remaining?: number | null;
}

// When getTicketId returns "" (AI triage off) nothing is fetched.
export function useTicketTriage(getTicketId: () => string) {
  const { $socket } = globalStore();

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

  // The freeze expiring on its own emits no socket event, so refetch when it is
  // due.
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

  const triage = computed<TicketTriageData | null>(
    () => triageResource.data ?? null
  );

  // Only the first triage freezes the ticket, so this stays false on re-triage.
  const isAwaitingTriage = computed(() =>
    Boolean(triageResource.data?.awaiting_created_triggers)
  );

  function reloadTriage() {
    const id = getTicketId();
    if (id) fetchTriage(id);
  }

  return { triage, retriage, reloadTriage, isAwaitingTriage };
}
