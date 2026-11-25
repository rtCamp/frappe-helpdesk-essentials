<!-- New file (no stock equivalent): frappe-ui MultiSelect over a Link doctype,
     searched with frappe.desk.search.search_link; v-model is a string[]. -->
<template>
  <MultiSelect
    v-model="model"
    :options="options"
    :placeholder="placeholder || __('Select…')"
    :disabled="disabled"
    :loading="search.loading"
    :filterable="false"
    @update:open="(open: boolean) => open && load('')"
    @update:query="onQuery"
  >
    <template #summary="{ selectedOptions, summary }">
      {{
        selectedOptions.length
          ? selectedOptions.map((option) => option.label).join(", ")
          : summary
      }}
    </template>
  </MultiSelect>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { createResource, debounce, MultiSelect } from "frappe-ui";
import { __ } from "@/translation";

interface Option {
  label: string;
  value: string;
}

const props = defineProps<{
  doctype: string;
  filters?: Record<string, unknown>;
  placeholder?: string;
  disabled?: boolean;
}>();

const model = defineModel<string[]>({ default: () => [] });

const search = createResource({
  url: "frappe.desk.search.search_link",
  method: "POST",
  transform: (
    data: { value: string; label?: string; description?: string }[]
  ) =>
    data.map((item) => ({
      value: item.value,
      label: item.label || item.description || item.value,
    })),
});

function load(txt: string) {
  search.submit({
    txt,
    doctype: props.doctype,
    filters: props.filters ? JSON.stringify(props.filters) : undefined,
    page_length: 15,
  });
}

const onQuery = debounce((txt: string) => load(txt || ""), 300);

load("");

// Selected values missing from the current results stay listed, so their
// labels resolve and they can be unchecked.
const options = computed<Option[]>(() => {
  const found: Option[] = search.data || [];
  const present = new Set(found.map((option) => option.value));
  const missing = model.value
    .filter((value) => !present.has(value))
    .map((value) => ({ label: value, value }));
  return [...missing, ...found];
});
</script>
