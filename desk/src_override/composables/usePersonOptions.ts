// New file (no stock equivalent): agent and user options for the person
// pickers of rule conditions and actions, from the stock agent and user stores.
import { useAgentStore } from "@/stores/agent";
import { useUserStore } from "@/stores/user";
import { personOption } from "@/utils/personOption";
import { computed } from "vue";

export type PersonOption = ReturnType<typeof personOption>;

export function usePersonOptions() {
  const agentStore = useAgentStore();
  const userStore = useUserStore();
  if (!agentStore.agents.data) agentStore.agents.fetch();

  const agentOptions = computed(() =>
    (
      (agentStore.agents.data ?? []) as { name: string; agent_name: string }[]
    ).map((agent) => personOption(agent.agent_name, agent.name))
  );

  const userOptions = computed(() =>
    ((userStore.users.data ?? []) as { name: string; full_name: string }[]).map(
      (user) => personOption(user.full_name, user.name)
    )
  );

  /** The option for a stored value, or one built from the user's name. */
  function selectedOption(options: PersonOption[], value: unknown) {
    if (!value) return undefined;
    const id = String(value);
    return (
      options.find((option) => option.value === id) ??
      personOption(userStore.getUser(id).full_name, id)
    );
  }

  return { agentOptions, userOptions, selectedOption };
}
