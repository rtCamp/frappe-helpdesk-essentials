<!-- New file (no stock equivalent): stock AssignTo, or the assignee a staged macro sets as a tinted chip
     until it is sent. The chip's × keeps the current assignee. Attributes go to AssignTo. -->
<template>
  <div
    v-if="stagedAssignee"
    class="macro-staged flex h-7 items-center gap-1 rounded-4 border ps-2 pe-0.5 text-base"
  >
    <span class="min-w-0 flex-1 truncate">{{ stagedAssignee }}</span>
    <Button
      variant="ghost"
      size="xs"
      icon="lucide-x"
      :label="__('Keep the current assignee')"
      @click="unstage('_assignee')"
    />
  </div>
  <AssignTo v-else v-bind="$attrs" />
</template>

<script setup lang="ts">
import { useTicketStagedMacro } from "@/composables/useStagedMacro";
import { TicketSymbol } from "@/types";
import { Button } from "frappe-ui";
import { inject } from "vue";
import AssignTo from "./AssignTo.vue";

defineOptions({ inheritAttrs: false });

const ticket = inject(TicketSymbol)!;
const { stagedAssignee, unstage } = useTicketStagedMacro(
  () => ticket.value.name
);
</script>
