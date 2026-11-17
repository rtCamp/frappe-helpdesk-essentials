// New file (no stock equivalent): a ticket's AI triage fields, refreshed on the
// hdx:triage_complete and helpdesk:ticket-update socket events, and re-triage.
import { globalStore } from "@/stores/globalStore";
import { __ } from "@/translation";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { createResource, toast } from "frappe-ui";
import { computed, onMounted, onBeforeUnmount, watch } from "vue";

// Shape returned by frappe_helpdesk_essentials.ai_triage.api.get_ticket_triage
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

const MIN_REFETCH_SECONDS = 2;
const PENDING_REFETCH_SECONDS = 15;

// When getTicketId returns "" (AI triage off) nothing is fetched.
export function useTicketTriage(getTicketId: () => string) {
  const { $socket } = globalStore();

  const triageResource = createResource<TicketTriageData>({
    url: "frappe_helpdesk_essentials.ai_triage.api.get_ticket_triage",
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

  function onTicketChanged(data: { ticket_id: string }) {
    const id = getTicketId();
    if (id && data.ticket_id == id) {
      fetchTriage(id);
    }
  }

  onMounted(() => {
    $socket.on("hdx:triage_complete", onTicketChanged);
    // Any ticket save (a macro, a trigger, another agent) may change the AI fields.
    $socket.on("helpdesk:ticket-update", onTicketChanged);
  });

  onBeforeUnmount(() => {
    $socket.off("hdx:triage_complete", onTicketChanged);
    $socket.off("helpdesk:ticket-update", onTicketChanged);
  });

  // The freeze expiring on its own emits no socket event, so refetch when it is
  // due. While triage is pending, also refetch now and then, in case its socket
  // event never arrives (a dropped connection).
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
        unlockTimer = setTimeout(
          () => reloadTriage(),
          Math.max(seconds, MIN_REFETCH_SECONDS) * 1000
        );
      } else if (data?.status === "Pending") {
        unlockTimer = setTimeout(() => reloadTriage(), PENDING_REFETCH_SECONDS * 1000);
      }
    }
  );

  onBeforeUnmount(clearUnlockTimer);

  const retriageResource = createResource({
    url: "frappe_helpdesk_essentials.ai_triage.api.retriage_ticket",
    auto: false,
    onSuccess: () => {
      const id = getTicketId();
      if (id) fetchTriage(id);
      toast.success(__("AI triage started. It may take a moment to complete."));
    },
    onError: (error: unknown) => {
      // The server says why: a closed ticket, triage already running, AI triage off, too many requests.
      toast.error(parseFrappeErrorMsg(error, __("Could not start AI triage. Please try again.")));
    },
  });

  function retriage() {
    const id = getTicketId();
    if (!id) return;
    retriageResource.submit({ ticket: id });
  }

  // Only the current ticket's triage: a response for the ticket the page showed
  // before (it finished after the user moved on) is not shown on this one.
  const triage = computed<TicketTriageData | null>(() => {
    const data = triageResource.data as TicketTriageData | null;
    return data && String(data.ticket) === getTicketId() ? data : null;
  });

  // Only the first triage freezes the ticket, so this stays false on re-triage.
  const isAwaitingTriage = computed(() =>
    Boolean(triage.value?.awaiting_created_triggers)
  );

  function reloadTriage() {
    const id = getTicketId();
    if (id) fetchTriage(id);
  }

  return { triage, retriage, reloadTriage, isAwaitingTriage };
}
