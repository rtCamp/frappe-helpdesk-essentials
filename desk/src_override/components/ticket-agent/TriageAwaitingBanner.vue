<!-- New file (no stock equivalent): the banner shown on a ticket until its first AI triage's deferred
     "created" triggers have run. -->
<template>
  <div
    v-if="triage?.isAwaitingTriage.value"
    class="flex items-center gap-2 border-b bg-surface-violet-1 py-2 text-sm text-ink-violet-8"
  >
    <LucideLoaderCircle class="h-3.5 w-3.5 shrink-0 animate-spin" />
    <span>{{
      __("AI triage is running. This ticket is read-only until it finishes.")
    }}</span>
  </div>
</template>

<script setup lang="ts">
import { injectTicketTriage } from "@/composables/useTicketTriage";
import LucideLoaderCircle from "~icons/lucide/loader-circle";

const triage = injectTicketTriage();
</script>
