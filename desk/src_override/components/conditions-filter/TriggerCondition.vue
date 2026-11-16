<!-- New file (no stock equivalent): one trigger condition row (category, field, operator, value) or a nested group. -->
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
            class="inline-flex items-center px-2 py-1 rounded text-xs font-semibold uppercase tracking-wide bg-surface-gray-2 text-ink-gray-5 select-none min-w-[66px] justify-center"
          >
            {{ props.fixedConjunction }}
          </span>
          <span
            v-else-if="props.readOnly"
            class="inline-flex items-center px-2 py-1 rounded text-xs font-semibold uppercase tracking-wide bg-surface-gray-2 text-ink-gray-5 select-none min-w-[66px] justify-center"
          >
            {{ conjunction }}
          </span>
          <Button
            v-else
            variant="subtle"
            class="w-max"
            icon-right="refresh-cw"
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
              <FeatherIcon name="arrow-left" class="h-3.5 w-3.5" />
            </button>
            <FormControl
              v-if="props.condition[0] === 'Current User'"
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
              <Autocomplete
                :model-value="
                  activeFieldOptions.find(
                    (option) => option.fieldname === props.condition[1],
                  ) ??
                  (props.condition[1]
                    ? {
                        label: String(props.condition[1]),
                        value: String(props.condition[1]),
                        fieldname: String(props.condition[1]),
                      }
                    : undefined)
                "
                :options="activeFieldOptions"
                :placeholder="__('Field')"
                @update:model-value="updateField"
              />
            </div>
          </div>

          <div id="operator">
            <FormControl
              v-if="
                props.condition[0] !== 'Current User' && !props.condition[1]
              "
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
              v-if="
                props.condition[0] !== 'Current User' && !props.condition[1]
              "
              disabled
              type="text"
              :placeholder="__('condition')"
              class="w-full"
            />
            <div
              v-else-if="props.condition[0] === 'Current User'"
              :class="
                props.readOnly
                  ? 'pointer-events-none opacity-60 select-none w-full'
                  : 'w-full'
              "
            >
              <PersonAutocomplete
                :model-value="
                  currentUserOptions.find(
                    (option) => option.value === props.condition[3],
                  ) ??
                  (props.condition[3]
                    ? personOption(
                        userStore.getUser(String(props.condition[3])).full_name,
                        String(props.condition[3]),
                      )
                    : undefined)
                "
                :options="currentUserOptions"
                :placeholder="__('Select user')"
                :loading="userSearchLoading"
                @update:model-value="
                  (selected) => (props.condition[3] = selected?.value ?? '')
                "
                @update:query="onUserSearch"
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
                    assigneeOptions.find(
                      (option) => option.value === String(props.condition[3]),
                    )
                  "
                  :options="assigneeOptions"
                  :placeholder="__('Select user')"
                  :loading="agentSearchLoading"
                  @update:model-value="
                    (selected) => (props.condition[3] = selected?.value ?? '')
                  "
                  @update:query="onAgentSearch"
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
                    requesterUserOptions.find(
                      (option) => option.value === String(props.condition[3]),
                    ) ??
                    (props.condition[3]
                      ? personOption(
                          userStore.getUser(String(props.condition[3]))
                            .full_name,
                          String(props.condition[3]),
                        )
                      : undefined)
                  "
                  :options="requesterUserOptions"
                  :placeholder="__('Select user')"
                  :loading="userSearchLoading"
                  @update:model-value="
                    (selected) => (props.condition[3] = selected?.value ?? '')
                  "
                  @update:query="onUserSearch"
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
          <FeatherIcon name="arrow-left" class="h-3.5 w-3.5" />
        </span>
      </div>
      <TriggerConditions
        v-if="props.isGroup && !(props.level == 2 || props.level == 4)"
        :conditions="props.condition"
        :is-child="true"
        :level="props.level"
        :read-only="props.readOnly"
        @update:conditions="emit('update:condition', $event)"
      />
      <Button
        v-if="props.isGroup && (props.level == 2 || props.level == 4)"
        variant="outline"
        :label="__('Open nested conditions')"
        @click="show = true"
      />
    </div>
    <div v-if="!props.readOnly" class="w-max shrink-0">
      <Dropdown placement="right" :options="dropdownOptions">
        <Button variant="ghost" icon="more-horizontal" />
      </Dropdown>
    </div>
  </div>
  <Dialog v-model="show" :options="{ size: '3xl', title: 'Nested conditions' }">
    <template #body-content>
      <TriggerConditions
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
import { personOption } from "@/utils/personOption";
import { TemplateOption } from "@/utils";
import {
  Autocomplete,
  Button,
  DatePicker,
  DateRangePicker,
  DateTimePicker,
  Dialog,
  Dropdown,
  FeatherIcon,
  FormControl,
} from "frappe-ui";
import TagMultiSelect from "../trigger/TagMultiSelect.vue";
import { computed, h, onMounted, PropType, ref } from "vue";
import GroupIcon from "~icons/lucide/group";
import UnGroupIcon from "~icons/lucide/ungroup";
import TriggerConditions from "./TriggerConditions.vue";
import {
  triggerFilterableFields,
  customerFilterableFields,
} from "./triggerFilterableFields";
import { useAgentSearch, ensureAgent } from "@/composables/useAgentList";
import { useUserSearch } from "@/composables/useUserList";
import { useUserStore } from "@/stores/user";

const props = defineProps({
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

const { agentData, onAgentSearch, agentSearchLoading } = useAgentSearch();
const {
  searchResults: userSearchResults,
  onUserSearch,
  userSearchLoading,
} = useUserSearch();
const userStore = useUserStore();

onMounted(() => {
  if (props.condition[1] === "_assignee") {
    ensureAgent(props.condition[3] as string);
  }
});

const categoryOptions = [
  { label: __("— Select category —"), value: "" },
  { label: __("Ticket"), value: "Ticket" },
  { label: __("Requester"), value: "Requester" },
  { label: __("Current User"), value: "Current User" },
];

function onCategoryChange() {
  const cat = props.condition[0] as string;
  if (cat === "Current User") {
    // Current User always targets the _current_user virtual field.
    props.condition[1] = "_current_user";
    props.condition[2] = "==";
    props.condition[3] = "";
  } else {
    props.condition[1] = "";
    props.condition[2] = "";
    props.condition[3] = "";
  }
}

function resetToCategory() {
  props.condition[0] = "";
  props.condition[1] = "";
  props.condition[2] = "";
  props.condition[3] = "";
}

const activeFieldOptions = computed(() => {
  const category = props.condition[0] as string;
  if (category === "Ticket") return triggerFilterableFields.data ?? [];
  if (category === "Requester") return customerFilterableFields.data ?? [];
  return [];
});

const CURRENT_USER_SENTINELS = [
  { label: __("(Agent)"), value: "(agent)" },
  { label: __("(End User)"), value: "(end-user)" },
];

const ASSIGNEE_SENTINELS = [
  { label: __("(Requester)"), value: "(requester)" },
  { label: __("(Current User)"), value: "(current-user)" },
];

const REQUESTER_USER_SENTINELS = [
  { label: __("(Assignee)"), value: "(assignee)" },
  { label: __("(Current User)"), value: "(current-user)" },
];

const currentUserOptions = computed(() => [
  ...CURRENT_USER_SENTINELS,
  ...(userSearchResults.value ?? userStore.users.data ?? []).map((user) =>
    personOption(user.full_name, user.name),
  ),
]);

const assigneeOptions = computed(() => [
  ...ASSIGNEE_SENTINELS,
  ...CURRENT_USER_SENTINELS,
  ...(agentData.value || []).map((agent) =>
    personOption(agent.full_name, agent.name),
  ),
]);

const requesterUserOptions = computed(() => [
  ...REQUESTER_USER_SENTINELS,
  ...(userSearchResults.value ?? userStore.users.data ?? []).map((user) =>
    personOption(user.full_name, user.name),
  ),
]);

const isRequesterUserField = computed(() => {
  if (props.condition[0] !== "Requester") return false;
  const field = props.condition[1] as string;
  if (!field) return false;
  const fieldMeta = customerFilterableFields.data?.find(
    (f) => f.fieldname === field,
  );
  return Boolean(
    fieldMeta && fieldMeta.fieldtype === "Link" && fieldMeta.options === "User",
  );
});

const dropdownOptions = computed(() => {
  const options = [];

  if (!props.isGroup && props.level < 4) {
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
    label: __("Remove"),
    component: ({ active }: { active: boolean }) =>
      TemplateOption({
        option: "Remove",
        icon: "trash-2",
        active,
        variant: "danger",
        onClick: () => {
          emit("remove");
        },
      }),
    condition: () => !props.isGroup,
  });

  options.push({
    label: __("Remove group"),
    component: (opt: { active: boolean }) =>
      TemplateOption({
        option: "Remove group",
        icon: "trash-2",
        active: opt.active,
        variant: "danger",
        onClick: () => {
          emit("remove");
        },
      }),
    condition: () => props.isGroup,
  });

  return options;
});

const typeCheck = ["Check"];
const typeLink = ["Link", "Dynamic Link"];
const typeNumber = ["Float", "Int", "Currency", "Percent"];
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

function getValueControl() {
  const category = props.condition[0] as string;
  const field = props.condition[1] as string;
  const operator = props.condition[2] as string;
  if (!field) return null;

  if (field === "_ticket_event") {
    if (operator === "is") {
      return h(FormControl, {
        type: "select",
        options: [
          { label: __("Created"), value: "created" },
          { label: __("Updated"), value: "updated" },
        ],
      });
    }
    return null;
  }

  // The Current User category renders its own picker in the template.
  if (field === "_current_user") {
    return null;
  }

  if (field === "_tags") {
    return h(TagMultiSelect, {
      modelValue: (props.condition[3] as string) || "",
      "onUpdate:modelValue": (tags: string) => {
        props.condition[3] = tags;
      },
    });
  }

  if (field === "_comment") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: __("Added"), value: "added" },
        { label: __("Set"), value: "set" },
        { label: __("Not Set"), value: "not set" },
      ],
    });
  }

  if (field === "_communication") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: __("Added"), value: "added" },
        { label: __("Received"), value: "received" },
        { label: __("Sent"), value: "sent" },
        { label: __("Set"), value: "set" },
        { label: __("Not Set"), value: "not set" },
      ],
    });
  }

  if (
    field === "_comment_text" ||
    field === "_communication_text" ||
    field === "_ticket_received_on" ||
    field === "_communication_received_on"
  ) {
    return h(FormControl, { type: "text" });
  }

  if (noValueOperators.includes(operator as string)) return null;

  const fieldSource =
    category === "Requester"
      ? customerFilterableFields.data
      : triggerFilterableFields.data;
  const fieldData = fieldSource?.find((f) => f.fieldname == field);
  if (!fieldData) return null;
  const { fieldtype, options } = fieldData;
  if (operator == "is") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: __("Set"), value: "set" },
        { label: __("Not Set"), value: "not set" },
      ],
    });
  } else if (["like", "not like", "in", "not in"].includes(operator)) {
    return h(FormControl, { type: "text" });
  } else if (typeSelect.includes(fieldtype) || typeCheck.includes(fieldtype)) {
    const selectOptions =
      fieldtype == "Check" ? ["Yes", "No"] : getSelectOptions(options);
    return h(FormControl, {
      type: "select",
      options: selectOptions.map((option) => ({
        label: option,
        value: option,
      })),
    });
  } else if (typeLink.includes(fieldtype)) {
    if (fieldtype == "Dynamic Link") {
      return h(FormControl, { type: "text" });
    }
    return h(Link, {
      class: "form-control",
      doctype: options,
      value: props.condition[3],
    });
  } else if (typeNumber.includes(fieldtype)) {
    return h(FormControl, { type: "number" });
  } else if (typeDate.includes(fieldtype) && operator == "between") {
    return h(DateRangePicker, { value: props.condition[3], iconLeft: "" });
  } else if (typeDate.includes(fieldtype)) {
    return h(fieldtype == "Date" ? DatePicker : DateTimePicker, {
      value: props.condition[3],
      iconLeft: "",
    });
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
    props.condition[3] = [value.split(",")[0], value.split(",")[1]];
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

const triggerValueOperators = [
  { label: __("Changed from"), value: "changed_from" },
  { label: __("Changed to"), value: "changed_to" },
  { label: __("Not Changed from"), value: "not_changed_from" },
  { label: __("Not Changed to"), value: "not_changed_to" },
];

const triggerNoValueOperators = [
  { label: __("Changed"), value: "changed" },
  { label: __("Not Changed"), value: "not_changed" },
];

function getOperators() {
  let options = [];
  const category = props.condition[0] as string;
  const field = props.condition[1] as string;
  if (!field && category !== "Current User") return options;

  const effectiveField = category === "Current User" ? "_current_user" : field;

  if (effectiveField === "_ticket_event") {
    options = [{ label: __("Is"), value: "is" }];
    return withSelectedOperator(options);
  }

  if (effectiveField === "_current_user") {
    options = [
      { label: __("Equals"), value: "==" },
      { label: __("Not Equals"), value: "!=" },
    ];
    return withSelectedOperator(options);
  }

  if (effectiveField === "_assignee") {
    options = [
      { label: __("Is"), value: "is" },
      { label: __("Equals"), value: "==" },
      { label: __("Not Equals"), value: "!=" },
      { label: __("Changed"), value: "changed" },
      { label: __("Not Changed"), value: "not_changed" },
      { label: __("Changed from"), value: "changed_from" },
      { label: __("Changed to"), value: "changed_to" },
      { label: __("Not Changed from"), value: "not_changed_from" },
      { label: __("Not Changed to"), value: "not_changed_to" },
    ];
    return withSelectedOperator(options);
  }

  if (effectiveField === "_tags") {
    options = [
      { label: __("In"), value: "in" },
      { label: __("Not In"), value: "not in" },
    ];
    return withSelectedOperator(options);
  }

  if (effectiveField === "_comment" || effectiveField === "_communication") {
    options = [{ label: __("Is"), value: "is" }];
    return withSelectedOperator(options);
  }

  if (
    effectiveField === "_comment_text" ||
    effectiveField === "_communication_text" ||
    effectiveField === "_ticket_received_on" ||
    effectiveField === "_communication_received_on"
  ) {
    options = [
      { label: __("Like"), value: "like" },
      { label: __("Not Like"), value: "not like" },
    ];
    return withSelectedOperator(options);
  }

  const fieldSource =
    category === "Requester"
      ? customerFilterableFields.data
      : triggerFilterableFields.data;
  const fieldData = fieldSource?.find((f) => f.fieldname == effectiveField);
  if (!fieldData) return options;
  const { fieldtype, fieldname } = fieldData;
  if (typeString.includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Equals"), value: "==" },
        { label: __("Not Equals"), value: "!=" },
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ],
    );
  }
  if (fieldname === "_assign") {
    options = [
      { label: __("Like"), value: "like" },
      { label: __("Not Like"), value: "not like" },
      { label: __("Is"), value: "is" },
    ];
  }
  if (typeNumber.includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Equals"), value: "==" },
        { label: __("Not Equals"), value: "!=" },
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
        { label: "<", value: "<" },
        { label: ">", value: ">" },
        { label: "<=", value: "<=" },
        { label: ">=", value: ">=" },
      ],
    );
  }
  if (typeSelect.includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Equals"), value: "==" },
        { label: __("Not Equals"), value: "!=" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ],
    );
  }
  if (typeLink.includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Equals"), value: "==" },
        { label: __("Not Equals"), value: "!=" },
        { label: __("Like"), value: "like" },
        { label: __("Not Like"), value: "not like" },
        { label: __("In"), value: "in" },
        { label: __("Not In"), value: "not in" },
        { label: __("Is"), value: "is" },
      ],
    );
  }
  // Status compares by the HD Ticket Status order field.
  if (fieldname === "status") {
    options.push(
      { label: "<", value: "<" },
      { label: ">", value: ">" },
      { label: "<=", value: "<=" },
      { label: ">=", value: ">=" },
    );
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
      ],
    );
  }
  if (typeDate.includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Equals"), value: "==" },
        { label: __("Not Equals"), value: "!=" },
        { label: __("Is"), value: "is" },
        { label: ">", value: ">" },
        { label: "<", value: "<" },
        { label: ">=", value: ">=" },
        { label: "<=", value: "<=" },
        { label: __("Between"), value: "between" },
      ],
    );
  }
  if (typeRating.includes(fieldtype)) {
    options.push(
      ...[
        { label: __("Equals"), value: "==" },
        { label: __("Not Equals"), value: "!=" },
        { label: __("Is"), value: "is" },
        { label: ">", value: ">" },
        { label: "<", value: "<" },
        { label: ">=", value: ">=" },
        { label: "<=", value: "<=" },
      ],
    );
  }

  // Change operators need the previous doc, which only Ticket fields have.
  if (category === "Ticket") {
    options.push(...triggerNoValueOperators);
    if (!typeCheck.includes(fieldtype)) {
      options.push(...triggerValueOperators);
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
