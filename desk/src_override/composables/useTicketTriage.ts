// New file (no stock equivalent): a ticket's AI triage fields, refreshed on the
// hdx:triage_complete and helpdesk:ticket-update socket events, and re-triage.
// The ticket page provides them to its header and sidebar.
import { globalStore } from "@/stores/globalStore";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import { createResource, toast } from "frappe-ui";
import {
  computed,
  inject,
  onBeforeUnmount,
  onMounted,
  provide,
  watch,
  type InjectionKey,
} from "vue";

// Shape returned by frappe_helpdesk_essentials.ai_triage.api.get_ticket_triage
interface TicketTriageData {
  ticket: string;
  status: "Pending" | "Completed" | "Failed";
  intent?: string;
  sub_intent?: string;
  sentiment?: string;
  language?: string;
  priority?: string;
  summary?: string;
  /** The provider's error when the last run failed */
  error?: string | null;
  /** Ticket is frozen until its first triage and the created-trigger pass run */
  awaiting_created_triggers?: 0 | 1;
  /** Seconds until the freeze auto-expires; null once unfrozen */
  freeze_seconds_remaining?: number | null;
}

const MIN_REFETCH_SECONDS = 2;
const PENDING_REFETCH_SECONDS = 15;

const TicketTriageSymbol: InjectionKey<ReturnType<typeof useTicketTriage>> =
  Symbol("TicketTriage");

/** The page's triage, fetched only while AI triage is enabled, for its header and sidebar. */
export function provideTicketTriage(getTicketId: () => string) {
  const { perms, init } = useHdxPermissions();
  init();
  const triage = useTicketTriage(() => (perms.ai_enabled ? getTicketId() : ""));
  provide(TicketTriageSymbol, triage);
  return triage;
}

/** The triage the ticket page provides; null outside it. */
export function injectTicketTriage() {
  return inject(TicketTriageSymbol, null);
}

// When getTicketId returns "" (AI triage off) nothing is fetched.
function useTicketTriage(getTicketId: () => string) {
  const { $socket } = globalStore();

  const triageResource = createResource<TicketTriageData>({
    url: "frappe_helpdesk_essentials.ai_triage.api.get_ticket_triage",
    method: "GET",
  });

  function reloadTriage() {
    const id = getTicketId();
    if (id) triageResource.submit({ ticket: id });
  }

  watch(getTicketId, reloadTriage, { immediate: true });

  function onTicketChanged(data: { ticket_id: string }) {
    if (data.ticket_id == getTicketId()) reloadTriage();
  }

  onMounted(() => {
    $socket.on("hdx:triage_complete", onTicketChanged);
    // Any ticket save (a macro, a trigger, another agent) may change the AI fields.
    $socket.on("helpdesk:ticket-update", onTicketChanged);
  });

  // The freeze expiring on its own emits no socket event, so refetch when it is
  // due. While triage is pending, also refetch now and then, in case its socket
  // event never arrives (a dropped connection).
  let refetchTimer: ReturnType<typeof setTimeout> | undefined;

  watch(
    () => triageResource.data as TicketTriageData | null,
    (data) => {
      clearTimeout(refetchTimer);
      const seconds = data?.freeze_seconds_remaining;
      if (data?.awaiting_created_triggers && typeof seconds === "number") {
        refetchTimer = setTimeout(
          reloadTriage,
          Math.max(seconds, MIN_REFETCH_SECONDS) * 1000
        );
      } else if (data?.status === "Pending") {
        refetchTimer = setTimeout(reloadTriage, PENDING_REFETCH_SECONDS * 1000);
      }
    }
  );

  onBeforeUnmount(() => {
    $socket.off("hdx:triage_complete", onTicketChanged);
    $socket.off("helpdesk:ticket-update", onTicketChanged);
    clearTimeout(refetchTimer);
  });

  const retriageResource = createResource({
    url: "frappe_helpdesk_essentials.ai_triage.api.retriage_ticket",
    onSuccess: () => {
      reloadTriage();
      toast.success(__("AI triage started. It may take a moment to complete."));
    },
    // The server says why: a closed ticket, triage already running, AI triage off, too many requests.
    onError: (error: unknown) =>
      getErrorMessage(
        error,
        true,
        __("Could not start AI triage. Please try again.")
      ),
  });

  function retriage() {
    const id = getTicketId();
    if (id) retriageResource.submit({ ticket: id });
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

  // With AI triage on, a ticket that is not closed. Not while the first triage
  // runs: re-triaging then would reset the record another worker is about to write.
  function canRetriage(status: string) {
    return (
      Boolean(getTicketId()) && status !== "Closed" && !isAwaitingTriage.value
    );
  }

  return { triage, retriage, reloadTriage, isAwaitingTriage, canRetriage };
}
