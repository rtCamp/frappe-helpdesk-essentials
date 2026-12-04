<!-- New file (no stock equivalent): stock Tags, with the tag changes a staged macro makes as chips below
     until it is sent. Tags changed by hand take those changes out of the macro. Attributes go to Tags. -->
<template>
  <Tags v-bind="$attrs" @change="unstageTags" />
  <div v-if="stagedTags.length" class="mt-1.5 flex flex-wrap gap-1">
    <span
      v-for="tag in stagedTags"
      :key="tag.label"
      class="rounded-4 border px-1.5 py-0.5 text-sm"
      :class="tag.kind"
    >
      {{ tag.label }}
    </span>
  </div>
</template>

<script setup lang="ts">
import { useTicketStagedMacro } from "@/composables/useStagedMacro";
import { TicketSymbol } from "@/types";
import { inject } from "vue";
import Tags from "../tag/Tags.vue";

defineOptions({ inheritAttrs: false });

const ticket = inject(TicketSymbol)!;
const { stagedTags, unstageTags } = useTicketStagedMacro(
  () => ticket.value.name
);
</script>
