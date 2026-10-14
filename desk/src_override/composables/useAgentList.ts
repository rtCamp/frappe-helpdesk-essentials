// New file (no stock equivalent): agent list and search for pickers.
import { createResource } from "frappe-ui";
import { computed, ref, watch } from "vue";

export interface AgentOption {
  name: string;
  email: string;
  full_name: string;
  user_image: string | null;
}

// Shared across all components — fetched once on app load
export const agentList = createResource({
  url: "frappe_helpdesk_extended.common.api.get_agents",
  method: "GET",
  params: { page_length: 100 },
  auto: true,
  initialData: [] as AgentOption[],
});

// Cache for agents outside the initial 100, populated by ensureAgent()
const knownAgents = ref<Record<string, AgentOption>>({});

// Non-email sentinel values stored in condition/action fields
const AGENT_SENTINELS = new Set([
  "(agent)", "(end-user)", "(requester)", "(current-user)", "(assignee)",
  "Requester", "Requester CC", "Assigned Agent", "Current User", "All Agents",
  "set", "not set", "added", "created", "updated",
  "-", "", "(current_user)", "(requester)",
]);

// Call on mount for any pre-filled assignee that might not be in the first 100
export async function ensureAgent(email: string | null | undefined) {
  if (!email || AGENT_SENTINELS.has(email)) return;

  if (agentList.loading) {
    await new Promise<void>((resolve) => {
      const stop = watch(
        () => agentList.loading,
        (loading) => { if (!loading) { stop(); resolve(); } },
      );
    });
  }

  const inList = (agentList.data || []).some((a: AgentOption) => a.name === email);
  if (inList || knownAgents.value[email]) return;

  const results: AgentOption[] = await createResource({
    url: "frappe_helpdesk_extended.common.api.get_agents",
    method: "GET",
  }).submit({ search: email, page_length: 5 });

  const match = (results || []).find((a) => a.name === email);
  if (match) {
    knownAgents.value = { ...knownAgents.value, [email]: match };
  }
}

export function useAgentSearch() {
  const searchQuery = ref("");
  let searchTimer: ReturnType<typeof setTimeout> | null = null;

  const searchResource = createResource({
    url: "frappe_helpdesk_extended.common.api.get_agents",
    method: "GET",
    initialData: [] as AgentOption[],
  });

  function onAgentSearch(query: string) {
    searchQuery.value = query;
    if (searchTimer) clearTimeout(searchTimer);

    if (!query.trim()) {
      // Selection just happened — persist results so the chosen agent remains
      // visible after agentData reverts to the initial list
      const results = (searchResource.data || []) as AgentOption[];
      if (results.length) {
        const initial = (agentList.data || []) as AgentOption[];
        const extras: Record<string, AgentOption> = {};
        for (const a of results) {
          if (!initial.some((b) => b.name === a.name)) extras[a.name] = a;
        }
        if (Object.keys(extras).length) {
          knownAgents.value = { ...knownAgents.value, ...extras };
        }
      }
      return;
    }

    searchTimer = setTimeout(() => {
      searchResource.submit({ search: query.trim(), page_length: 30 });
    }, 300);
  }

  const agentData = computed<AgentOption[]>(() => {
    let base: AgentOption[];
    if (searchQuery.value.trim()) {
      // Keep showing the previous list while the request is in-flight
      base = searchResource.loading
        ? ((agentList.data || []) as AgentOption[])
        : ((searchResource.data || []) as AgentOption[]);
    } else {
      base = (agentList.data || []) as AgentOption[];
    }

    const extras = Object.values(knownAgents.value).filter(
      (a) => !base.some((b) => b.name === a.name),
    );
    return extras.length ? [...base, ...extras] : base;
  });

  const agentSearchLoading = computed(() => !!searchResource.loading);

  return { agentData, onAgentSearch, agentSearchLoading };
}
