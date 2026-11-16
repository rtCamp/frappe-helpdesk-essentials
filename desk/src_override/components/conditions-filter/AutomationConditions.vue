<!-- New file (no stock equivalent): list of automation conditions joined by and/or. -->
<template>
  <div
    class="rounded-lg border border-outline-gray-2 p-3 flex flex-col gap-4 w-full overflow-x-auto"
  >
    <template
      v-for="(condition, index) in localConditions"
      :key="conditionKey(condition, index)"
    >
      <AutomationCondition
        v-if="Array.isArray(condition)"
        :condition="condition"
        :item-index="index"
        :level="props.level + 1"
        :conjunction="getConjunction()"
        :fixed-conjunction="props.fixedConjunction"
        :read-only="props.readOnly"
        class="min-w-0"
        @toggle-conjunction="toggleConjunction"
        @remove="removeCondition(index)"
        @update:condition="replaceCondition(index, $event)"
      />
    </template>
    <div v-if="props.isChild && !props.readOnly" class="flex w-full">
      <Dropdown v-slot="{ open }" :options="dropdownOptions">
        <Button
          :label="__('Add condition')"
          icon-left="plus"
          :icon-right="open ? 'chevron-up' : 'chevron-down'"
          class="w-full sm:w-auto"
        />
      </Dropdown>
    </div>
  </div>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import { Button, Dropdown } from "frappe-ui";
import { computed, nextTick, onMounted, PropType, ref, watch } from "vue";
import AutomationCondition from "./AutomationCondition.vue";
import {
  automationFilterableFields as filterableFields,
  customerFilterableFields,
} from "./automationFilterableFields";

const props = defineProps({
  conditions: {
    type: Array as PropType<unknown[]>,
    required: true,
  },
  isChild: {
    type: Boolean,
    default: false,
  },
  level: {
    type: Number,
    default: 0,
  },
  /** When set, the conjunction is locked and cannot be toggled. */
  fixedConjunction: {
    type: String as () => "and" | "or" | undefined,
    default: undefined,
  },
  readOnly: {
    type: Boolean,
    default: false,
  },
});

// Key each condition array by identity so removing a row does not shift the
// keys of the rows after it and make Vue reuse the wrong component.
const conditionIds = new WeakMap<object, number>();
let lastConditionId = 0;
function conditionKey(item: unknown, fallbackIndex: number): string {
  if (item !== null && typeof item === "object") {
    if (!conditionIds.has(item as object))
      conditionIds.set(item as object, ++lastConditionId);
    return `c-${conditionIds.get(item as object)!}`;
  }
  return `j-${fallbackIndex}`;
}

const emit = defineEmits(["update:conditions"]);

// Edits go to a local copy and are emitted, never written to the prop. The
// syncing flag stops a prop update from being emitted straight back.
const localConditions = ref<unknown[]>([...props.conditions]);
let syncing = false;
watch(
  () => props.conditions,
  (conditions) => {
    syncing = true;
    localConditions.value = [...conditions];
    nextTick(() => {
      syncing = false;
    });
  },
);

watch(
  localConditions,
  () => {
    if (!syncing) emit("update:conditions", [...localConditions.value]);
  },
  { deep: true },
);

const getConjunction = () => {
  if (props.fixedConjunction) return props.fixedConjunction;
  let conjunction = "and";
  localConditions.value.forEach((condition) => {
    if (typeof condition == "string") {
      conjunction = condition;
    }
  });
  return conjunction;
};

// A child group reports its new contents through update:condition.
function replaceCondition(index: number, newCondition: unknown[]) {
  localConditions.value.splice(index, 1, newCondition);
}

const dropdownOptions = computed(() => {
  const options = [
    {
      label: __("Add condition"),
      onClick: () => {
        const conjunction = getConjunction();
        localConditions.value.push(conjunction, ["", "", "", ""]);
      },
    },
  ];
  return options;
});

function removeCondition(index: number) {
  localConditions.value.splice(index, 1);
  // Drop the conjunction paired with the row: the one after it for the first
  // row, otherwise the one before it.
  const conjunctionIndex = index === 0 ? 0 : index - 1;
  if (typeof localConditions.value[conjunctionIndex] === "string") {
    localConditions.value.splice(conjunctionIndex, 1);
  }
}

function toggleConjunction(conjunction) {
  if (props.fixedConjunction) return;
  for (let index = 0; index < localConditions.value.length; index++) {
    if (typeof localConditions.value[index] == "string") {
      localConditions.value[index] = conjunction == "and" ? "or" : "and";
    }
  }
}

onMounted(() => {
  if (!filterableFields.fetched) {
    filterableFields.submit();
  }
  if (!customerFilterableFields.fetched) {
    customerFilterableFields.submit();
  }
});
</script>
