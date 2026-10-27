<!-- New file (no stock equivalent): person picker for rule conditions, actions
     and macros. Rows render through LinkOptionLabel; all other props, events
     and slots pass through to Autocomplete. -->
<template>
  <AutocompleteNew v-bind="$attrs">
    <template v-for="name in forwardedSlots()" :key="name" #[name]="scope">
      <slot :name="name" v-bind="scope ?? {}" />
    </template>
    <template #item-label="{ option }">
      <LinkOptionLabel
        :label="option.label"
        :description="option.description"
      />
    </template>
  </AutocompleteNew>
</template>

<script setup lang="ts">
import { useSlots } from "vue";
import AutocompleteNew from "@/components/frappe-ui/Autocomplete.vue";
import LinkOptionLabel from "@/components/LinkOptionLabel.vue";

defineOptions({ inheritAttrs: false });

// Slots are not reactive, so read them on every render rather than caching.
const slots = useSlots();
const forwardedSlots = () =>
  Object.keys(slots).filter((name) => name !== "item-label");
</script>
