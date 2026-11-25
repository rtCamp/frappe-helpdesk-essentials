<!-- New file (no stock equivalent): one trigger or automation condition row (category, field, operator, value) or a nested group. -->
<template>
  <div
    class="flex gap-2 min-w-full"
    :class="[
      {
        'items-start': !props.isGroup && props.condition[1] === '_tags',
        'items-center': !props.isGroup && props.condition[1] !== '_tags',
      },
    ]"
  >
    <div
      class="flex gap-2 flex-1"
      :class="[
        {
          'items-start justify-between':
            !props.isGroup && props.condition[1] === '_tags',
          'items-center justify-between':
            !props.isGroup && props.condition[1] !== '_tags',
        },
      ]"
    >
      <div :class="'text-end text-base text-ink-gray-5'">
        <div v-if="props.itemIndex == 0" class="min-w-[66px] text-start">
          {{ __("Where") }}
        </div>
        <div v-else class="min-w-[66px] flex items-start">
          <span
            v-if="props.fixedConjunction"
            class="inline-flex items-center px-2 py-1 rounded-4 text-xs font-semibold uppercase tracking-wide bg-surface-gray-2 text-ink-gray-5 select-none min-w-[66px] justify-center"
          >
            {{ props.fixedConjunction }}
          </span>
          <span
            v-else-if="props.readOnly"
            class="inline-flex items-center px-2 py-1 rounded-4 text-xs font-semibold uppercase tracking-wide bg-surface-gray-2 text-ink-gray-5 select-none min-w-[66px] justify-center"
          >
            {{ conjunction }}
          </span>
          <Button
            v-else
            variant="subtle"
            class="w-max"
            icon-right="lucide-refresh-cw"
            :disabled="props.itemIndex > 2"
            :label="conjunction"
            @click="toggleConjunction"
          />
        </div>
      </div>
      <div
        v-if="!props.isGroup"
        class="flex gap-2 flex-1"
        :class="props.condition[1] === '_tags' ? 'items-start' : 'items-center'"
      >
        <!-- Operator and value stay disabled until a category is picked. -->
        <template v-if="!props.condition[0]">
          <div class="flex-1 min-w-[150px]">
            <FormControl
              v-model="props.condition[0]"
              type="select"
              :options="categoryOptions"
              :disabled="props.readOnly"
              @change="onCategoryChange"
            />
          </div>
          <div>
            <FormControl
              disabled
              type="text"
              :placeholder="__('operator')"
              class="w-[100px]"
            />
          </div>
          <div class="flex-1 min-w-[180px]">
            <FormControl
              disabled
              type="text"
              :placeholder="__('condition')"
              class="w-full"
            />
          </div>
        </template>

        <template v-else>
          <div
            class="flex items-center gap-1 flex-1 min-w-[150px] overflow-hidden"
          >
            <button
              v-if="!props.readOnly"
              type="button"
              class="shrink-0 text-ink-gray-4 hover:text-ink-gray-7 transition"
              :title="__('Change category')"
              @click="resetToCategory"
            >
              <LucideArrowLeft class="h-3.5 w-3.5" />
            </button>
            <FormControl
              v-if="isCurrentUser"
              disabled
              type="text"
              value="Current User"
              class="flex-1"
            />
            <div
              v-else
              :class="
                props.readOnly
                  ? 'pointer-events-none opacity-60 select-none flex-1 overflow-hidden'
                  : 'flex-1 overflow-hidden'
              "
            >
              <Combobox
                class="w-full"
                trigger="button"
                :options="activeFieldOptions"
                :model-value="(props.condition[1] as string) || null"
                :placeholder="__('Field')"
                @update:selected-option="updateField"
              />
            </div>
          </div>

          <div id="operator">
            <FormControl
              v-if="!isCurrentUser && !props.condition[1]"
              disabled
              type="text"
              :placeholder="__('operator')"
              class="w-[100px]"
            />
            <FormControl
              v-else
              v-model="props.condition[2]"
              type="select"
              :options="getOperators()"
              class="w-max min-w-[100px]"
              :disabled="props.readOnly"
              @change="updateOperator"
            />
          </div>

          <div
            id="value"
            class="flex-1 min-w-[180px] max-w-[500px] overflow-hidden"
            :title="String(props.condition[3] ?? '')"
          >
            <FormControl
              v-if="!isCurrentUser && !props.condition[1]"
              disabled
              type="text"
              :placeholder="__('condition')"
              class="w-full"
            />
            <div
              v-else-if="isCurrentUser"
              :class="
                props.readOnly
                  ? 'pointer-events-none opacity-60 select-none w-full'
                  : 'w-full'
              "
            >
              <PersonAutocomplete
                :model-value="
                  selectedOption(currentUserOptions, props.condition[3])
                "
                :options="currentUserOptions"
                :placeholder="__('Select user')"
                @update:model-value="
                  (selected) => (props.condition[3] = selected?.value ?? '')
                "
              />
            </div>
            <template v-else-if="props.condition[1] === '_assignee'">
              <FormControl
                v-if="props.condition[2] === 'is'"
                v-model="props.condition[3]"
                type="select"
                :disabled="props.readOnly"
                :options="[
                  { label: __('Set'), value: 'set' },
                  { label: __('Not Set'), value: 'not set' },
                ]"
              />
              <div
                v-else-if="
                  !noValueOperators.includes(String(props.condition[2]))
                "
                :class="
                  props.readOnly
                    ? 'pointer-events-none opacity-60 select-none'
                    : ''
                "
              >
                <PersonAutocomplete
                  :model-value="
                    selectedOption(assigneeOptions, props.condition[3])
                  "
                  :options="assigneeOptions"
                  :placeholder="__('Select user')"
                  @update:model-value="
                    (selected) => (props.condition[3] = selected?.value ?? '')
                  "
                />
              </div>
            </template>
            <!-- Requester fields that link to User get the user picker. -->
            <template
              v-else-if="
                isRequesterUserField &&
                ['==', '!='].includes(String(props.condition[2]))
              "
            >
              <div
                :class="
                  props.readOnly
                    ? 'pointer-events-none opacity-60 select-none'
                    : ''
                "
              >
                <PersonAutocomplete
                  :model-value="
                    selectedOption(requesterUserOptions, props.condition[3])
                  "
                  :options="requesterUserOptions"
                  :placeholder="__('Select user')"
                  @update:model-value="
                    (selected) => (props.condition[3] = selected?.value ?? '')
                  "
                />
              </div>
            </template>
            <div
              v-else
              :class="
                props.readOnly
                  ? 'pointer-events-none opacity-60 select-none w-full'
                  : 'w-full'
              "
            >
              <component
                :is="getValueControl()"
                v-model="props.condition[3]"
                :placeholder="__('condition')"
                @change="updateValue"
              />
            </div>
          </div>
        </template>
      </div>
      <div
        v-else
        class="flex items-center gap-1 flex-1 min-w-3 h-5 overflow-hidden"
      >
        <span class="shrink-0 text-ink-gray-4" aria-hidden="true">
          <LucideArrowLeft class="h-3.5 w-3.5" />
        </span>
      </div>
      <RuleConditions
        v-if="props.isGroup && !opensInDialog"
        :kind="props.kind"
        :conditions="props.condition"
        :is-child="true"
        :level="props.level"
        :read-only="props.readOnly"
        @update:conditions="emit('update:condition', $event)"
      />
      <Button
        v-if="props.isGroup && opensInDialog"
        variant="outline"
        :label="__('Open nested conditions')"
        @click="show = true"
      />
    </div>
    <div v-if="!props.readOnly" class="w-max shrink-0">
      <Dropdown align="end" :options="dropdownOptions">
        <Button variant="ghost" icon="lucide-more-horizontal" />
      </Dropdown>
    </div>
  </div>
  <Dialog v-model="show" size="3xl" :title="__('Nested conditions')">
    <template #default>
      <RuleConditions
        :kind="props.kind"
        :conditions="props.condition"
        :is-child="true"
        :level="props.level"
        :read-only="props.readOnly"
        @update:conditions="emit('update:condition', $event)"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import { Link, StarRating } from "@/components";
import PersonAutocomplete from "@/components/PersonAutocomplete.vue";
import { usePersonOptions } from "@/composables/usePersonOptions";
import {
  Button,
  Combobox,
  DatePicker,
  DateRangePicker,
  DateTimePicker,
  Dialog,
  Dropdown,
  FormControl,
} from "frappe-ui";
import TagMultiSelect from "@/components/trigger/TagMultiSelect.vue";
import { computed, h, PropType, ref } from "vue";
import GroupIcon from "~icons/lucide/group";
import UnGroupIcon from "~icons/lucide/ungroup";
import LucideArrowLeft from "~icons/lucide/arrow-left";
import RuleConditions from "./RuleConditions.vue";
import {
  conditionFields,
  customerFields,
  type RuleField,
  type RuleKind,
} from "./ruleFields";

const props = defineProps({
  kind: {
    type: String as PropType<RuleKind>,
    required: true,
  },
  condition: {
    type: Array as PropType<unknown[]>,
    required: true,
  },
  itemIndex: {
    type: Number,
    default: undefined,
  },
  level: {
    type: Number,
    default: 0,
  },
  isGroup: {
    type: Boolean,
    default: false,
  },
  conjunction: {
    type: String,
    default: undefined,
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

const show = ref(false);
const emit = defineEmits([
  "remove",
  "unGroupConditions",
  "toggleConjunction",
  "turnIntoGroup",
  "update:condition",
]);

// Triggers run on a user's change, so they can test that user and how a
// field changed; automations run on a schedule.
const isTrigger = computed(() => props.kind === "trigger");
const isCurrentUser = computed(() => props.condition[0] === "Current User");

// Groups at levels 2 and 4 open in a dialog so deep nesting stays readable.
const opensInDialog = computed(() => props.level == 2 || props.level == 4);

const { agentOptions, userOptions, selectedOption } = usePersonOptions();

const categoryOptions = computed(() => [
  { label: __("— Select category —"), value: "" },
  { label: __("Ticket"), value: "Ticket" },
  { label: __("Requester"), value: "Requester" },
  ...(isTrigger.value
    ? [{ label: __("Current User"), value: "Current User" }]
    : []),
]);

function onCategoryChange() {
  // Current User always targets the _current_user virtual field.
  const currentUser = isCurrentUser.value;
  props.condition[1] = currentUser ? "_current_user" : "";
  props.condition[2] = currentUser ? "==" : "";
  props.condition[3] = "";
}

function resetToCategory() {
  props.condition[0] = "";
  props.condition[1] = "";
  props.condition[2] = "";
  props.condition[3] = "";
}

const activeFieldOptions = computed(() =>
  conditionFields(props.kind, props.condition[0] as string)
);

const CURRENT_USER_SENTINELS = [
  { label: __("(Agent)"), value: "(agent)" },
  { label: __("(End User)"), value: "(end-user)" },
];

const CURRENT_USER = { label: __("(Current User)"), value: "(current-user)" };

const currentUserOptions = computed(() => [
  ...CURRENT_USER_SENTINELS,
  ...userOptions.value,
]);

const assigneeOptions = computed(() => [
  { label: __("(Requester)"), value: "(requester)" },
  ...(isTrigger.value ? [CURRENT_USER, ...CURRENT_USER_SENTINELS] : []),
  ...agentOptions.value,
]);

const requesterUserOptions = computed(() => [
  { label: __("(Assignee)"), value: "(assignee)" },
  ...(isTrigger.value ? [CURRENT_USER] : []),
  ...userOptions.value,
]);

const isRequesterUserField = computed(() => {
  if (props.condition[0] !== "Requester") return false;
  const field = props.condition[1] as string;
  if (!field) return false;
  const fieldMeta = (customerFields.data as RuleField[] | null)?.find(
    (f) => f.fieldname === field
  );
  return Boolean(
    fieldMeta && fieldMeta.fieldtype === "Link" && fieldMeta.options === "User"
  );
});

const dropdownOptions = computed(() => {
  const options = [];

  if (isTrigger.value && !props.isGroup && props.level < 4) {
    options.push({
      label: __("Turn into a group"),
      icon: () => h(GroupIcon),
      onClick: () => {
        emit("turnIntoGroup");
      },
    });
  }

  if (props.isGroup) {
    options.push({
      label: __("Ungroup conditions"),
      icon: () => h(UnGroupIcon),
      onClick: () => {
        emit("unGroupConditions");
      },
    });
  }

  options.push({
    label: props.isGroup ? __("Remove group") : __("Remove"),
    icon: "lucide-trash-2",
    theme: "red",
    onClick: () => {
      emit("remove");
    },
  });

  return options;
});

const typeCheck = ["Check"];
const typeLink = ["Link", "Dynamic Link"];
const typeNumber = ["Float", "Int", "Currency", "Percent", "TimeComparison"];
const typeSelect = ["Select"];
const typeString = ["Data", "Long Text", "Small Text", "Text Editor", "Text"];
const typeDate = ["Date", "Datetime"];
const typeRating = ["Rating"];

function toggleConjunction() {
  emit("toggleConjunction", props.conjunction);
}

const updateField = (field) => {
  props.condition[1] = field?.fieldname;
  props.condition[2] = "";
  resetConditionValue();
};

const resetConditionValue = () => {
  props.condition[3] = "";
};

const noValueOperators = ["changed", "not_changed"];

const SET_OPTIONS = [
  { label: __("Set"), value: "set" },
  { label: __("Not Set"), value: "not set" },
];

// Text-matched virtual fields of triggers.
const TEXT_FIELDS = [
  "_comment_text",
  "_communication_text",
  "_ticket_received_on",
  "_communication_received_on",
];

function selectControl(options: { label: string; value: string }[]) {
  return h(FormControl, { type: "select", options });
}

function getValueControl() {
  const field = props.condition[1] as string;
  const operator = props.condition[2] as string;
  if (!field) return null;

  if (field === "_ticket_event") {
    return operator === "is"
      ? selectControl([
          { label: __("Created"), value: "created" },
          { label: __("Updated"), value: "updated" },
        ])
      : null;
  }

  if (field === "_tags") {
    return h(TagMultiSelect, {
      modelValue: (props.condition[3] as string) || "",
      "onUpdate:modelValue": (tags: string) => {
        props.condition[3] = tags;
      },
    });
  }

  // Automations only see whether a comment or communication exists.
  if (field === "_comment") {
    return selectControl([
      ...(isTrigger.value ? [{ label: __("Added"), value: "added" }] : []),
      ...SET_OPTIONS,
    ]);
  }

  if (field === "_communication") {
    return selectControl([
      ...(isTrigger.value
        ? [
            { label: __("Added"), value: "added" },
            { label: __("Received"), value: "received" },
            { label: __("Sent"), value: "sent" },
          ]
        : []),
      ...SET_OPTIONS,
    ]);
  }

  if (TEXT_FIELDS.includes(field)) {
    return h(FormControl, { type: "text" });
  }

  if (noValueOperators.includes(operator)) return null;

  const fieldData = activeFieldOptions.value.find((f) => f.fieldname == field);
  if (!fieldData) return null;
  const { fieldtype, options } = fieldData;
  if (operator == "is") {
    return selectControl(SET_OPTIONS);
  } else if (["like", "not like", "in", "not in"].includes(operator)) {
    return h(FormControl, { type: "text" });
  } else if (typeSelect.includes(fieldtype) || typeCheck.includes(fieldtype)) {
    const selectOptions =
      fieldtype == "Check" ? ["Yes", "No"] : getSelectOptions(options);
    return selectControl(
      selectOptions.map((option) => ({ label: option, value: option }))
    );
  } else if (typeLink.includes(fieldtype)) {
    if (fieldtype == "Dynamic Link") {
      return h(FormControl, { type: "text" });
    }
    return h(Link, {
      class: "w-full",
      doctype: options,
      title: props.condition[3],
    });
  } else if (typeNumber.includes(fieldtype)) {
    return h(FormControl, { type: "number" });
  } else if (typeDate.includes(fieldtype) && operator == "between") {
    return h(DateRangePicker);
  } else if (typeDate.includes(fieldtype)) {
    return h(fieldtype == "Date" ? DatePicker : DateTimePicker);
  } else if (typeRating.includes(fieldtype)) {
    return h(StarRating, {
      rating: props.condition[3] || 0,
      static: false,
      class: "truncate",
      "onUpdate:modelValue": (rating) => updateValue(rating),
    });
  } else {
    return h(FormControl, { type: "text" });
  }
}

function updateValue(value) {
  value = value.target ? value.target.value : value;
  if (props.condition[2] === "between") {
    // DateRangePicker emits [from, to]; the text controls emit "from,to"
    const range = Array.isArray(value) ? value : String(value).split(",");
    props.condition[3] = [range[0], range[1]];
  } else {
    props.condition[3] = value + "";
  }
}

function getSelectOptions(options) {
  return options.split("\n");
}

function updateOperator(event) {
  props.condition[2] = event.target.value;
  resetConditionValue();
}

const EQUALITY = [
  { label: __("Equals"), value: "==" },
  { label: __("Not Equals"), value: "!=" },
];

const COMPARISON = [
  { label: "<", value: "<" },
  { label: ">", value: ">" },
  { label: "<=", value: "<=" },
  { label: ">=", value: ">=" },
];

const CHANGE_OPERATORS = [
  { label: __("Changed"), value: "changed" },
  { label: __("Not Changed"), value: "not_changed" },
];

const CHANGE_VALUE_OPERATORS = [
  { label: __("Changed from"), value: "changed_from" },
  { label: __("Changed to"), value: "changed_to" },
  { label: __("Not Changed from"), value: "not_changed_from" },
  { label: __("Not Changed to"), value: "not_changed_to" },
];

function getOperators() {
  let options = [];
  const category = props.condition[0] as string;
  const field = isCurrentUser.value
    ? "_current_user"
    : (props.condition[1] as string);
  if (!field) return options;

  if (field === "_ticket_event") {
    return withSelectedOperator([{ label: __("Is"), value: "is" }]);
  }

  if (field === "_current_user") {
    return withSelectedOperator(EQUALITY);
  }

  if (field === "_assignee") {
    return withSelectedOperator([
      { label: __("Is"), value: "is" },
      ...EQUALITY,
      ...(isTrigger.value
        ? [...CHANGE_OPERATORS, ...CHANGE_VALUE_OPERATORS]
        : []),
    ]);
  }

  if (field === "_tags") {
    return withSelectedOperator([
      { label: __("In"), value: "in" },
      { label: __("Not In"), value: "not in" },
    ]);
  }

  if (field === "_comment" || field === "_communication") {
    return withSelectedOperator([{ label: __("Is"), value: "is" }]);
  }

  if (TEXT_FIELDS.includes(field)) {
    return withSelectedOperator([
      { label: __("Like"), value: "like" },
      { label: __("Not Like"), value: "not like" },
    ]);
  }

  const fieldData = activeFieldOptions.value.find((f) => f.fieldname == field);
  if (!fieldData) return options;
  const { fieldtype, fieldname } = fieldData;
  if (typeString.includes(fieldtype)) {
    options.push(
      ...[
        ...EQUALITY,
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ]
    );
  }
  if (fieldname === "_assign") {
    options = [
      { label: __("Like"), value: "like" },
      { label: __("Not Like"), value: "not like" },
      { label: __("Is"), value: "is" },
    ];
  }
  if (fieldtype === "TimeComparison") {
    options.push({ label: __("Equals"), value: "==" }, ...COMPARISON);
  } else if (typeNumber.includes(fieldtype)) {
    options.push(
      ...[
        ...EQUALITY,
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
        ...COMPARISON,
      ]
    );
  }
  if (typeSelect.includes(fieldtype)) {
    options.push(
      ...[
        ...EQUALITY,
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ]
    );
  }
  if (typeLink.includes(fieldtype)) {
    options.push(
      ...[
        ...EQUALITY,
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ]
    );
  }
  // Status compares by the HD Ticket Status order field.
  if (fieldname === "status") {
    options.push(...COMPARISON);
  }
  if (typeCheck.includes(fieldtype)) {
    options.push(...[{ label: __("Equals"), value: "==" }]);
  }
  if (["Duration"].includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ]
    );
  }
  if (typeDate.includes(fieldtype)) {
    options.push(
      ...[
        ...EQUALITY,
        { label: __("Is"), value: "is" },
        { label: ">", value: ">" },
        { label: "<", value: "<" },
        { label: ">=", value: ">=" },
        { label: "<=", value: "<=" },
        { label: __("Between"), value: "between" },
      ]
    );
  }
  if (typeRating.includes(fieldtype)) {
    options.push(
      ...[
        ...EQUALITY,
        { label: __("Is"), value: "is" },
        { label: ">", value: ">" },
        { label: "<", value: "<" },
        { label: ">=", value: ">=" },
        { label: "<=", value: "<=" },
      ]
    );
  }

  // Change operators need the previous doc, which only Ticket fields have.
  if (isTrigger.value && category === "Ticket") {
    options.push(...CHANGE_OPERATORS);
    if (!typeCheck.includes(fieldtype)) {
      options.push(...CHANGE_VALUE_OPERATORS);
    }
  }

  return withSelectedOperator(options);
}

// Keeps the stored operator if the field offers it, else picks the first one.
function withSelectedOperator(options: { label: string; value: string }[]) {
  const selected = options.find((option) => option.value == props.condition[2]);
  props.condition[2] = selected?.value || options[0]?.value;
  return options;
}
</script>
