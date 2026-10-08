<!-- New file (no stock equivalent): trigger condition group. -->
<template>
  <div class="rounded-lg border border-outline-gray-2 p-3 flex flex-col gap-4 w-full overflow-x-auto">
    <template v-for="(condition, i) in localConditions" :key="conditionKey(condition, i)">
      <TriggerCondition
        v-if="Array.isArray(condition)"
        :condition="condition"
        :is-child="props.isChild"
        :item-index="i"
        :level="props.level + 1"
        :is-group="isGroupCondition(condition[0])"
        :conjunction="getConjunction()"
        :fixed-conjunction="props.fixedConjunction"
        :read-only="props.readOnly"
        class="min-w-0"
        @remove="removeCondition(i)"
        @un-group-conditions="unGroupConditions(condition as unknown[], i)"
        @toggle-conjunction="toggleConjunction"
        @turn-into-group="turnIntoGroup(condition, i)"
        @update:condition="replaceCondition(i, $event)"
      />
    </template>
    <div v-if="props.isChild && !props.readOnly" class="flex w-full">
      <Dropdown v-slot="{ open }" :options="dropdownOptions">
        <Button label="Add condition" icon-left="plus" :icon-right="open ? 'chevron-up' : 'chevron-down'" class="w-full sm:w-auto" />
      </Dropdown>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Button, Dropdown } from "frappe-ui";
import { computed, nextTick, onMounted, PropType, ref, watch } from "vue";
import TriggerCondition from "./TriggerCondition.vue";
import { triggerFilterableFields as filterableFields, customerFilterableFields } from "./triggerFilterableFields";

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

// Stable keys: map each condition array to a numeric id so that :key never
// shifts when items are removed (avoids Vue reusing the wrong component).
const _keyMap = new WeakMap<object, number>();
let _keySeq = 0;
function conditionKey(item: unknown, fallbackIndex: number): string {
  if (item !== null && typeof item === 'object') {
    if (!_keyMap.has(item as object)) _keyMap.set(item as object, ++_keySeq);
    return `c-${_keyMap.get(item as object)!}`;
  }
  return `j-${fallbackIndex}`;
}

const emit = defineEmits(["update:conditions"]);

// Local mutable copy – we never mutate the conditions prop directly.
const localConditions = ref<unknown[]>([...props.conditions]);
let syncing = false;
watch(
  () => props.conditions,
  (val) => {
    syncing = true;
    localConditions.value = [...val];
    nextTick(() => { syncing = false; });
  },
);

// Emit every time localConditions changes due to user interactions.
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

const turnIntoGroup = (condition: unknown, index: number) => {
  localConditions.value.splice(index, 1, [condition]);
};

const isGroupCondition = (condition) => {
  return Array.isArray(condition);
};

/** Replace a condition item at the given index (used when a child group emits update:condition). */
function replaceCondition(index: number, newCondition: unknown[]) {
  localConditions.value.splice(index, 1, newCondition);
}

const dropdownOptions = computed(() => {
  const options = [
    {
      label: "Add condition",
      onClick: () => {
        const conjunction = getConjunction();
        localConditions.value.push(conjunction, ["", "", "", ""]);
      },
    },
  ];
  if (props.level < 3) {
    options.push({
      label: "Add condition group",
      onClick: () => {
        const conjunction = getConjunction();
        localConditions.value.push(conjunction, [[]]);
      },
    });
  }
  return options;
});

function removeCondition(index: number) {
  // Remove the condition row itself.
  localConditions.value.splice(index, 1);
  // Remove the now-orphaned conjunction string that was paired with it.
  // When the first item was removed the conjunction that followed is now at index 0.
  // For any other item the conjunction that preceded it is now at index - 1.
  const conjunctionIndex = index === 0 ? 0 : index - 1;
  if (typeof localConditions.value[conjunctionIndex] === 'string') {
    localConditions.value.splice(conjunctionIndex, 1);
  }
}

function unGroupConditions(condition: unknown[], index: number) {
  const conjunction = getConjunction();
  const newConditions = condition.map((c) => {
    if (typeof c == "string") {
      return conjunction;
    }
    return c;
  });
  localConditions.value.splice(index, 1, ...newConditions);
}

function toggleConjunction(conjunction) {
  // No-op when conjunction is locked
  if (props.fixedConjunction) return;
  for (let i = 0; i < localConditions.value.length; i++) {
    if (typeof localConditions.value[i] == "string") {
      localConditions.value[i] = conjunction == "and" ? "or" : "and";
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
