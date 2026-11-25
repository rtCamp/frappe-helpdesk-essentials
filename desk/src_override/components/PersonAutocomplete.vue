<!-- New file (no stock equivalent): person picker for rule conditions, actions
     and macros, on the frappe-ui Combobox. Rows render through LinkOptionLabel.
     The selection (`modelValue` or `value`) is an option or a value; a pick is
     emitted as an option object, both as `update:modelValue` and as `change`. -->
<template>
  <Combobox
    trigger="button"
    class="w-full"
    :model-value="selectedOption?.value ?? null"
    :options="comboOptions"
    :placeholder="placeholder"
    :size="size"
    :variant="variant"
    :disabled="disabled"
    :loading="loading"
    :filterable="filterable"
    v-model:query="query"
    @update:selected-option="select"
    @update:open="(open: boolean) => !open && (query = '')"
  >
    <template #search-suffix>
      <Button
        v-if="selectedOption"
        variant="ghost"
        size="sm"
        icon="lucide-x"
        :aria-label="__('Clear')"
        @click="select(null)"
      />
    </template>
    <template #item-label="{ item }">
      <LinkOptionLabel :label="item.label" :description="item.description" />
    </template>
  </Combobox>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Button, Combobox } from "frappe-ui";
import LinkOptionLabel from "@/components/LinkOptionLabel.vue";
import { __ } from "@/translation";

interface PersonOption {
  label: string;
  value: string;
  description?: string;
  [key: string]: unknown;
}

const props = withDefaults(
  defineProps<{
    modelValue?: PersonOption | string | null;
    value?: PersonOption | string | null;
    options?: PersonOption[];
    placeholder?: string;
    size?: "xs" | "sm" | "md" | "lg";
    variant?: "subtle" | "outline" | "ghost";
    disabled?: boolean;
    loading?: boolean;
    filterable?: boolean;
  }>(),
  {
    modelValue: null,
    value: null,
    options: () => [],
    placeholder: "",
    size: "sm",
    variant: "subtle",
    disabled: false,
    loading: false,
    filterable: true,
  }
);

const emit = defineEmits<{
  "update:modelValue": [option: PersonOption | null];
  change: [option: PersonOption | null];
  "update:query": [query: string];
}>();

// The search text is kept here and reported to the parent (for server-side
// search); binding it is what lets this component clear it after a pick.
const query = ref("");
watch(query, (value) => emit("update:query", value));

const selectedOption = computed<PersonOption | null>(() => {
  const current = props.value ?? props.modelValue;
  if (!current) return null;
  if (typeof current === "object") return current as PersonOption;
  return (
    props.options.find((option) => option.value === current) ?? {
      label: String(current),
      value: String(current),
    }
  );
});

// The selected person stays listed, so the trigger shows its label even when
// a search has narrowed the options.
const comboOptions = computed(() => {
  const selected = selectedOption.value;
  if (!selected || props.options.some((o) => o.value === selected.value)) {
    return props.options;
  }
  return [selected, ...props.options];
});

function select(option: Record<string, unknown> | null) {
  const picked = option
    ? comboOptions.value.find((o) => o.value === option.value) ??
      (option as PersonOption)
    : null;
  query.value = "";
  emit("update:modelValue", picked);
  emit("change", picked);
}
</script>
