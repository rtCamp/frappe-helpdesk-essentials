<!-- New file (no stock equivalent): automation conditions section. -->
<template>
  <!-- Empty state: show an "Add condition" prompt -->
  <div
    v-if="props.conditions.length === 0 && !props.readOnly"
    class="flex p-4 items-center cursor-pointer justify-center gap-2 text-sm border border-dashed border-outline-gray-2 text-ink-gray-4 rounded-md hover:bg-surface-gray-1 transition"
    @click="addFirstCondition"
  >
    <FeatherIcon name="plus" class="h-4 w-4" />
    {{ __("Add a condition") }}
  </div>

  <!-- Empty read-only state -->
  <div
    v-else-if="props.conditions.length === 0 && props.readOnly"
    class="flex p-4 items-center justify-center gap-2 text-sm border border-dashed border-outline-gray-1 text-ink-gray-4 rounded-md"
  >
    {{ __("No condition added") }}
  </div>

  <!-- Conditions tree -->
  <AutomationConditions
    v-else
    :conditions="props.conditions"
    :level="0"
    :fixed-conjunction="props.conjunction"
    :read-only="props.readOnly"
    @update:conditions="(v) => { emit('update:conditions', v); emit('change'); }"
  />

  <!-- Add condition / group buttons (only when conditions exist) -->
  <div v-if="props.conditions.length > 0 && !props.readOnly" class="flex items-center gap-2 mt-2">
    <Dropdown :options="dropdownOptions">
      <Button :icon-right="'chevron-down'" :label="__('Add condition')" size="sm" />
    </Dropdown>
    <Button variant="ghost" size="sm" :label="__('Clear all')" @click="clearAll" />
  </div>
</template>

<script setup lang="ts">
import AutomationConditions from "@/components/conditions-filter/AutomationConditions.vue";
import { __ } from "@/translation";
import { Button, Dropdown, FeatherIcon } from "frappe-ui";
import { onMounted, PropType, watch } from "vue";
import { filterableFields } from "@/components/conditions-filter/filterableFields";
import { automationFilterableFields, customerFilterableFields, virtualTicketFieldsRef } from "@/components/conditions-filter/automationFilterableFields";

const props = defineProps({
  conditions: {
    type: Array as PropType<unknown[]>,
    required: true,
  },
  conjunction: {
    type: String as () => "and" | "or",
    default: "and",
  },
  readOnly: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["update:conditions", "change"]);

/** Return a copy of the array with all string items normalised to the forced conjunction. */
function normaliseConjunctions(arr: unknown[]): unknown[] {
  return arr.map((item) => (typeof item === "string" ? props.conjunction : item));
}

function addFirstCondition() {
  emit('update:conditions', [["", "", "", ""]]);
  emit('change');
}

function addCondition() {
  const normalised = normaliseConjunctions(props.conditions);
  emit("update:conditions", [...normalised, props.conjunction, ["", "", "", ""]]);
  emit("change");
}

function clearAll() {
  emit("update:conditions", []);
  emit("change");
}

const dropdownOptions = [
  {
    label: __("Add condition"),
    onClick: addCondition,
  },
];

// Ensure filterable fields are pre-fetched
onMounted(() => {
  if (!filterableFields.fetched) {
    filterableFields.submit();
  }
  if (!automationFilterableFields.fetched) {
    automationFilterableFields.submit();
  }
  if (!customerFilterableFields.fetched) {
    customerFilterableFields.submit();
  }
});

// Watch for changes in virtualTicketFieldsRef and refresh automationFilterableFields
watch(
  () => virtualTicketFieldsRef.value,
  () => {
    if (automationFilterableFields && typeof automationFilterableFields.refresh === 'function') {
      automationFilterableFields.refresh();
    }
  },
  { deep: true }
);
</script>
