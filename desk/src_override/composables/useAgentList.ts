// New file (no stock equivalent): agent list and search for pickers.
import { createResource } from "frappe-ui";
import { computed, onScopeDispose, ref, watch } from "vue";

export interface AgentOption {
  name: string;
  email: string;
  full_name: string;
  user_image: string | null;
}

// Shared by every picker, fetched once on app load.
export const agentList = createResource({
  url: "frappe_helpdesk_essentials.common.api.get_agents",
  method: "GET",
  params: { page_length: 100 },
  auto: true,
  initialData: [] as AgentOption[],
});

// Agents outside the first 100, added by ensureAgent and by search selections.
const knownAgents = ref<Record<string, AgentOption>>({});

// Non-email placeholder values stored in condition and action fields.
const AGENT_SENTINELS = new Set([
  "(agent)",
  "(end-user)",
  "(requester)",
  "(current-user)",
  "(assignee)",
  "Requester",
  "Requester CC",
  "Assigned Agent",
  "Current User",
  "All Agents",
  "set",
  "not set",
  "added",
  "created",
  "updated",
  "-",
  "",
  "(current_user)",
]);

// Loads a pre-filled agent that may not be in the first 100.
export async function ensureAgent(email: string | null | undefined) {
  if (!email || AGENT_SENTINELS.has(email)) return;

  if (agentList.loading) {
    await new Promise<void>((resolve) => {
      const stop = watch(
        () => agentList.loading,
        (loading) => {
          if (!loading) {
            stop();
            resolve();
          }
        }
      );
    });
  }

  const inList = (agentList.data || []).some(
    (a: AgentOption) => a.name === email
  );
  if (inList || knownAgents.value[email]) return;

  const results: AgentOption[] = await createResource({
    url: "frappe_helpdesk_essentials.common.api.get_agents",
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
  onScopeDispose(() => {
    if (searchTimer) clearTimeout(searchTimer);
  });

  const searchResource = createResource({
    url: "frappe_helpdesk_essentials.common.api.get_agents",
    method: "GET",
    initialData: [] as AgentOption[],
  });

  function onAgentSearch(query: string) {
    searchQuery.value = query;
    if (searchTimer) clearTimeout(searchTimer);

    if (!query.trim()) {
      // A selection clears the query. Keep the search results so the chosen
      // agent stays listed after agentData falls back to the initial list.
      const results = (searchResource.data || []) as AgentOption[];
      if (results.length) {
        const initial = (agentList.data || []) as AgentOption[];
        const extras: Record<string, AgentOption> = {};
        for (const agent of results) {
          if (!initial.some((known) => known.name === agent.name))
            extras[agent.name] = agent;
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
      // Keep showing the initial list while the search is loading.
      base = searchResource.loading
        ? ((agentList.data || []) as AgentOption[])
        : ((searchResource.data || []) as AgentOption[]);
    } else {
      base = (agentList.data || []) as AgentOption[];
    }

    const extras = Object.values(knownAgents.value).filter(
      (agent) => !base.some((listed) => listed.name === agent.name)
    );
    return extras.length ? [...base, ...extras] : base;
  });

  const agentSearchLoading = computed(() => !!searchResource.loading);

  return { agentData, onAgentSearch, agentSearchLoading };
}
