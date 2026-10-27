<!-- New file (no stock equivalent): conditions editor for one HDX Trigger condition list (all or any). -->
<template>
  <div
    v-if="props.conditions.length === 0 && !props.readOnly"
    class="flex p-4 items-center cursor-pointer justify-center gap-2 text-sm border border-dashed border-outline-gray-2 text-ink-gray-4 rounded-md hover:bg-surface-gray-1 transition"
    @click="addFirstCondition"
  >
    <FeatherIcon name="plus" class="h-4 w-4" />
    {{ __("Add a condition") }}
  </div>

  <div
    v-else-if="props.conditions.length === 0 && props.readOnly"
    class="flex p-4 items-center justify-center gap-2 text-sm border border-dashed border-outline-gray-1 text-ink-gray-4 rounded-md"
  >
    {{ __("No condition added") }}
  </div>

  <TriggerConditions
    v-else
    :conditions="props.conditions"
    :level="0"
    :fixed-conjunction="props.conjunction"
    :read-only="props.readOnly"
    @update:conditions="
      (conditions) => {
        emit('update:conditions', conditions);
        emit('change');
      }
    "
  />

  <div
    v-if="props.conditions.length > 0 && !props.readOnly"
    class="flex items-center gap-2 mt-2"
  >
    <Dropdown :options="dropdownOptions">
      <Button
        :icon-right="'chevron-down'"
        :label="__('Add condition')"
        size="sm"
      />
    </Dropdown>
    <Button
      variant="ghost"
      size="sm"
      :label="__('Clear all')"
      @click="clearAll"
    />
  </div>
</template>

<script setup lang="ts">
import TriggerConditions from "@/components/conditions-filter/TriggerConditions.vue";
import { __ } from "@/translation";
import { Button, Dropdown, FeatherIcon } from "frappe-ui";
import { onMounted, PropType } from "vue";
import { filterableFields } from "@/components/conditions-filter/filterableFields";
import {
  triggerFilterableFields,
  customerFilterableFields,
} from "@/components/conditions-filter/triggerFilterableFields";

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

// Every conjunction in the list is forced to the section's conjunction.
function normaliseConjunctions(conditions: unknown[]): unknown[] {
  return conditions.map((item) =>
    typeof item === "string" ? props.conjunction : item
  );
}

function addFirstCondition() {
  emit("update:conditions", [["", "", "", ""]]);
  emit("change");
}

function addCondition() {
  const normalised = normaliseConjunctions(props.conditions);
  emit("update:conditions", [
    ...normalised,
    props.conjunction,
    ["", "", "", ""],
  ]);
  emit("change");
}

function addConditionGroup() {
  const normalised = normaliseConjunctions(props.conditions);
  emit("update:conditions", [...normalised, props.conjunction, [[]]]);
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
  {
    label: __("Add condition group"),
    onClick: addConditionGroup,
  },
];

onMounted(() => {
  if (!filterableFields.fetched) {
    filterableFields.submit();
  }
  if (!triggerFilterableFields.fetched) {
    triggerFilterableFields.submit();
  }
  if (!customerFilterableFields.fetched) {
    customerFilterableFields.submit();
  }
});
</script>
