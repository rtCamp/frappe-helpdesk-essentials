<!-- New file (no stock equivalent): option label for person pickers. -->
<!--
  Dropdown row for a linked record: title on top, the record name underneath
  when it differs. Shared by every agent picker so they render the same.
-->
<template>
  <div v-if="description" class="flex min-w-0 flex-col gap-1">
    <div class="min-w-0 flex-1 truncate font-semibold text-ink-gray-7">
      {{ label }}
    </div>
    <div class="min-w-0 flex-1 truncate text-sm text-ink-gray-5">
      {{ description }}
    </div>
  </div>
  <div v-else class="min-w-0 flex-1 truncate text-ink-gray-7">
    {{ label }}
  </div>
</template>

<script setup lang="ts">
defineProps<{
  label: string;
  description?: string | null;
}>();
</script>
