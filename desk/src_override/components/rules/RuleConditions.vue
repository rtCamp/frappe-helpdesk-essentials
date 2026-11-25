<!-- New file (no stock equivalent): list of trigger or automation conditions joined by and/or; trigger conditions nest as groups. -->
<template>
  <div
    class="rounded-6 border border-outline-gray-2 p-3 flex flex-col gap-4 w-full overflow-x-auto"
  >
    <template
      v-for="(condition, index) in localConditions"
      :key="conditionKey(condition, index)"
    >
      <RuleCondition
        v-if="Array.isArray(condition)"
        :kind="props.kind"
        :condition="condition"
        :item-index="index"
        :level="props.level + 1"
        :is-group="isGroupCondition(condition[0])"
        :conjunction="getConjunction()"
        :fixed-conjunction="props.fixedConjunction"
        :read-only="props.readOnly"
        class="min-w-0"
        @remove="removeCondition(index)"
        @un-group-conditions="unGroupConditions(condition as unknown[], index)"
        @toggle-conjunction="toggleConjunction"
        @turn-into-group="turnIntoGroup(condition, index)"
        @update:condition="replaceCondition(index, $event)"
      />
    </template>
    <div v-if="props.isChild && !props.readOnly" class="flex w-full">
      <Dropdown v-slot="{ open }" :options="dropdownOptions">
        <Button
          :label="__('Add condition')"
          icon-left="lucide-plus"
          :icon-right="open ? 'lucide-chevron-up' : 'lucide-chevron-down'"
          class="w-full sm:w-auto"
        />
      </Dropdown>
    </div>
  </div>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import { Button, Dropdown } from "frappe-ui";
import { globalStore } from "@/stores/globalStore";
import {
  computed,
  nextTick,
  onMounted,
  PropType,
  ref,
  toRaw,
  watch,
} from "vue";
import RuleCondition from "./RuleCondition.vue";
import { loadRuleFields, type RuleKind } from "./ruleFields";

const props = defineProps({
  kind: {
    type: String as PropType<RuleKind>,
    required: true,
  },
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
// keys of the rows after it and make Vue reuse the wrong component. A group
// reports edits as a new array, which takes over the key of the one it
// replaces so the group row (and its open nested dialog) stays mounted.
const conditionIds = new WeakMap<object, number>();
let lastConditionId = 0;
function conditionId(item: object): number {
  const raw = toRaw(item);
  if (!conditionIds.has(raw)) conditionIds.set(raw, ++lastConditionId);
  return conditionIds.get(raw)!;
}
function conditionKey(item: unknown, fallbackIndex: number): string {
  if (item !== null && typeof item === "object") {
    return `c-${conditionId(item as object)}`;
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
  }
);

watch(
  localConditions,
  () => {
    if (!syncing) emit("update:conditions", [...localConditions.value]);
  },
  { deep: true }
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

// A child group reports its new contents through update:condition.
function replaceCondition(index: number, newCondition: unknown[]) {
  const current = localConditions.value[index];
  if (current !== null && typeof current === "object") {
    conditionIds.set(toRaw(newCondition), conditionId(current as object));
  }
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
  if (props.kind === "trigger" && props.level < 3) {
    options.push({
      label: __("Add condition group"),
      onClick: () => {
        const conjunction = getConjunction();
        localConditions.value.push(conjunction, [["", "", "", ""]]);
      },
    });
  }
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

const { $dialog } = globalStore();

// The rows of a list share one conjunction, so a group's rows can move up
// unchanged only when they use the list's conjunction, or when the group is
// the only entry of a list whose conjunction may change. Otherwise the user
// confirms that the rows take the list's conjunction.
function unGroupConditions(condition: unknown[], index: number) {
  const groupConjunction = condition.find((item) => typeof item == "string");
  const listConjunction = getConjunction();
  const takesListConjunction = () =>
    localConditions.value.splice(
      index,
      1,
      ...condition.map((item) =>
        typeof item == "string" ? listConjunction : item
      )
    );

  if (!groupConjunction || groupConjunction === listConjunction) {
    takesListConjunction();
  } else if (localConditions.value.length === 1 && !props.fixedConjunction) {
    localConditions.value.splice(index, 1, ...condition);
  } else {
    $dialog({
      title: __("Ungroup conditions?"),
      message: __(
        "The conditions in this group are joined by {0}. After ungrouping they will be joined by {1}, like the rest of the list.",
        [String(groupConjunction).toUpperCase(), listConjunction.toUpperCase()]
      ),
      actions: [
        {
          label: __("Ungroup"),
          variant: "solid",
          onClick({ close }: { close: () => void }) {
            takesListConjunction();
            close();
          },
        },
      ],
    });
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

onMounted(() => loadRuleFields(props.kind));
</script>
