<!-- New file (no stock equivalent): Info sidebar (owner, created, modified) on the trigger, automation and macro pages. -->
<template>
  <div
    v-if="!isMobileView"
    class="w-64 border-l overflow-y-auto shrink-0"
    :class="className"
  >
    <div class="px-5 py-2.5 flex flex-col gap-3">
      <span class="text-base font-medium text-ink-gray-8 tracking-wide">
        {{ __("Info") }}
      </span>
      <div class="flex flex-col gap-3">
        <div v-if="owner" class="flex flex-col gap-0.5">
          <span class="text-xs text-ink-gray-5">{{ __("Created by") }}</span>
          <span class="text-sm text-ink-gray-8 font-medium">{{ owner }}</span>
        </div>
        <div v-if="creation" class="flex flex-col gap-0.5">
          <span class="text-xs text-ink-gray-5">{{ __("Created on") }}</span>
          <span class="text-sm text-ink-gray-8 font-medium">{{
            formatDate(creation)
          }}</span>
        </div>
        <div v-if="modified" class="flex flex-col gap-0.5">
          <span class="text-xs text-ink-gray-5">{{ __("Last modified") }}</span>
          <span class="text-sm text-ink-gray-8 font-medium">{{
            formatDate(modified)
          }}</span>
        </div>
        <div v-if="lastLogin" class="flex flex-col gap-0.5">
          <span class="text-xs text-ink-gray-5">{{ __("Last login") }}</span>
          <span class="text-sm text-ink-gray-8 font-medium">{{
            formatDate(lastLogin)
          }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import { useScreenSize } from "@/composables/screen";

defineProps<{
  doctype: string;
  docName: string;
  owner: string;
  creation: string;
  modified: string;
  lastLogin?: string | null;
  className?: string;
  readOnly?: boolean;
}>();

const { isMobileView } = useScreenSize();

function formatDate(dateStr: string) {
  if (!dateStr) return "-";
  return new Date(dateStr).toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}
</script>
