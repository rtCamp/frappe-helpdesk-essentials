<!-- New file (no stock equivalent): one trigger condition row. -->
<!-- eslint-disable vue/no-mutating-props -->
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
          'items-start justify-between': !props.isGroup && props.condition[1] === '_tags',
          'items-center justify-between': !props.isGroup && props.condition[1] !== '_tags',
        },
      ]"
    >
      <div :class="'text-end text-base text-ink-gray-5'">
        <div v-if="props.itemIndex == 0" class="min-w-[66px] text-start">
          Where
        </div>
        <div v-else class="min-w-[66px] flex items-start">
          <!-- Fixed conjunction -->
          <span
            v-if="props.fixedConjunction"
            class="inline-flex items-center px-2 py-1 rounded text-xs font-semibold uppercase tracking-wide bg-surface-gray-2 text-ink-gray-5 select-none min-w-[66px] justify-center"
          >
            {{ props.fixedConjunction }}
          </span>
          <!-- Conjunction toggle -->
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
      <div v-if="!props.isGroup" class="flex gap-2 flex-1" :class="props.condition[1] === '_tags' ? 'items-start' : 'items-center'">
        <!-- No category chosen yet: full-width category selector + disabled placeholders -->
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
          <div><FormControl disabled type="text" placeholder="operator" class="w-[100px]" /></div>
          <div class="flex-1 min-w-[180px]">
            <FormControl disabled type="text" placeholder="condition" class="w-full" />
          </div>
        </template>

        <!-- Category is chosen -->
        <template v-else>
          <!-- Field selector / Current User label with back-arrow -->
          <div class="flex items-center gap-1 flex-1 min-w-[150px] overflow-hidden">
            <button
              v-if="!props.readOnly"
              type="button"
              class="shrink-0 text-ink-gray-4 hover:text-ink-gray-7 transition"
              title="Change category"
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
            <div v-else :class="props.readOnly ? 'pointer-events-none opacity-60 select-none flex-1 overflow-hidden' : 'flex-1 overflow-hidden'">
              <Autocomplete
                :model-value="activeFieldOptions.find((o) => o.fieldname === props.condition[1]) ?? (props.condition[1] ? { label: String(props.condition[1]), value: String(props.condition[1]), fieldname: String(props.condition[1]) } : undefined)"
                :options="activeFieldOptions"
                :placeholder="'Field'"
                @update:model-value="updateField"
              />
            </div>
          </div>

          <!-- Operator -->
          <div id="operator">
            <FormControl
              v-if="props.condition[0] !== 'Current User' && !props.condition[1]"
              disabled
              type="text"
              placeholder="operator"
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

          <!-- Value -->
          <div id="value" class="flex-1 min-w-[180px] max-w-[500px] overflow-hidden" :title="String(props.condition[3] ?? '')">
            <FormControl
              v-if="props.condition[0] !== 'Current User' && !props.condition[1]"
              disabled
              type="text"
              placeholder="condition"
              class="w-full"
            />
            <!-- Current User: sentinels + agents autocomplete -->
            <div
              v-else-if="props.condition[0] === 'Current User'"
              :class="props.readOnly ? 'pointer-events-none opacity-60 select-none w-full' : 'w-full'"
            >
              <PersonAutocomplete
                :model-value="currentUserOptions.find((o) => o.value === props.condition[3]) ?? (props.condition[3] ? personOption(userStore.getUser(String(props.condition[3])).full_name, String(props.condition[3])) : undefined)"
                :options="currentUserOptions"
                :placeholder="'Select user'"
                :loading="userSearchLoading"
                @update:model-value="(v) => (props.condition[3] = v?.value ?? '')"
                @update:query="onUserSearch"
              />
            </div>
            <!-- _assignee -->
            <template v-else-if="props.condition[1] === '_assignee'">
              <!-- "is" operator: Set / Not Set -->
              <FormControl
                v-if="props.condition[2] === 'is'"
                v-model="props.condition[3]"
                type="select"
                :disabled="props.readOnly"
                :options="[
                  { label: 'Set', value: 'set' },
                  { label: 'Not Set', value: 'not set' },
                ]"
              />
              <!-- agent autocomplete for other operators (excluding no-value operators) -->
              <div
                v-else-if="!noValueOperators.includes(String(props.condition[2]))"
                :class="props.readOnly ? 'pointer-events-none opacity-60 select-none' : ''"
              >
                <PersonAutocomplete
                  :model-value="assigneeOptions.find((o) => o.value === String(props.condition[3]))"
                  :options="assigneeOptions"
                  :placeholder="'Select user'"
                  :loading="agentSearchLoading"
                  @update:model-value="(v) => (props.condition[3] = v?.value ?? '')"
                  @update:query="onAgentSearch"
                />
              </div>
            </template>
            <!-- Requester: Link to User fields -> sentinels + users autocomplete -->
            <template v-else-if="isRequesterUserField && ['==','!='].includes(String(props.condition[2]))">
              <div :class="props.readOnly ? 'pointer-events-none opacity-60 select-none' : ''">
                <PersonAutocomplete
                  :model-value="requesterUserOptions.find((o) => o.value === String(props.condition[3])) ?? (props.condition[3] ? personOption(userStore.getUser(String(props.condition[3])).full_name, String(props.condition[3])) : undefined)"
                  :options="requesterUserOptions"
                  :placeholder="'Select user'"
                  :loading="userSearchLoading"
                  @update:model-value="(v) => (props.condition[3] = v?.value ?? '')"
                  @update:query="onUserSearch"
                />
              </div>
            </template>
            <div
              v-else
              :class="props.readOnly ? 'pointer-events-none opacity-60 select-none w-full' : 'w-full'"
            >
              <component
                :is="getValueControl()"
                v-model="props.condition[3]"
                :placeholder="'condition'"
                @change="updateValue"
              />
            </div>
          </div>
        </template>
      </div>
      <div v-else class="flex items-center gap-1 flex-1 min-w-3 h-5 overflow-hidden">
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
        label="Open nested conditions"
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
/* eslint-disable vue/no-mutating-props */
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
import { useHdxPermissions } from "@/stores/hdxPermissions";
import GroupIcon from "~icons/lucide/group";
import UnGroupIcon from "~icons/lucide/ungroup";
import TriggerConditions from "./TriggerConditions.vue";
import { triggerFilterableFields, customerFilterableFields, aiTriageFilterableFields } from "./triggerFilterableFields";
import { useAgentSearch, ensureAgent } from "@/composables/useAgentList";
import { useUserSearch } from "@/composables/useUserList";
import { useUserStore } from "@/stores/user";

const props = defineProps({
  condition: {
    type: Array as PropType<unknown[]>,
    required: true,
  },
  isChild: {
    type: Boolean,
    default: false,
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
const emit = defineEmits(["remove", "unGroupConditions", "toggleConjunction", "turnIntoGroup", "update:condition"]);

const { agentData, onAgentSearch, agentSearchLoading } = useAgentSearch();
const { searchResults: userSearchResults, onUserSearch, userSearchLoading } = useUserSearch();
const userStore = useUserStore();

onMounted(() => {
  if (props.condition[1] === '_assignee') {
    ensureAgent(props.condition[3] as string);
  }
});

// ---------------------------------------------------------------------------
// Category helpers
// ---------------------------------------------------------------------------
const { perms: hdxPerms } = useHdxPermissions();
// AI Triage is offered only while AI triage is switched on in HDX Settings.
const categoryOptions = computed(() =>
  [
  { label: "— Select category —", value: "" },
  { label: "Ticket", value: "Ticket" },
  { label: "Requester", value: "Requester" },
  { label: "Current User", value: "Current User" },
  { label: "AI Triage", value: "AI Triage" },
].filter((o) => o.value !== "AI Triage" || hdxPerms.ai_enabled)
);

function onCategoryChange() {
  const cat = props.condition[0] as string;
  if (cat === "Current User") {
    // Auto-wire the virtual field and seed a default operator.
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

/** Field list for the currently-selected category. */
const activeFieldOptions = computed(() => {
  const cat = props.condition[0] as string;
  if (cat === "Ticket") return triggerFilterableFields.data ?? [];
  if (cat === "Requester") return customerFilterableFields.data ?? [];
  if (cat === "AI Triage") return aiTriageFilterableFields.data ?? [];
  return [];
});

const CURRENT_USER_SENTINELS = [
  { label: "(Agent)", value: "(agent)" },
  { label: "(End User)", value: "(end-user)" },
];

/** Sentinels shown in the Assignee field picker (superset of current-user sentinels). */
const ASSIGNEE_SENTINELS = [
  { label: "(Requester)", value: "(requester)" },
  { label: "(Current User)", value: "(current-user)" },
];

const REQUESTER_USER_SENTINELS = [
  { label: "(Assignee)", value: "(assignee)" },
  { label: "(Current User)", value: "(current-user)" },
];

// Sentinels + all system users for the _current_user picker
const currentUserOptions = computed(() => [
  ...CURRENT_USER_SENTINELS,
  ...(userSearchResults.value ?? userStore.users.data ?? []).map((u) => personOption(u.full_name, u.name)),
]);

/** Options for the Assignee field: role sentinels + assignee sentinels + agents. */
const assigneeOptions = computed(() => [
  ...ASSIGNEE_SENTINELS,
  ...CURRENT_USER_SENTINELS,
  ...(agentData.value || []).map((u) => personOption(u.full_name, u.name)),
]);

const requesterUserOptions = computed(() => [
  ...REQUESTER_USER_SENTINELS,
  ...(userSearchResults.value ?? userStore.users.data ?? []).map((u) => personOption(u.full_name, u.name)),
]);

const isRequesterUserField = computed(() => {
  if (props.condition[0] !== "Requester") return false;
  const field = props.condition[1] as string;
  if (!field) return false;
  const fd = customerFilterableFields.data?.find((f) => f.fieldname === field);
  return Boolean(fd && fd.fieldtype === "Link" && fd.options === "User");
});

const dropdownOptions = computed(() => {
  const options = [];

  if (!props.isGroup && props.level < 4) {
    options.push({
      label: "Turn into a group",
      icon: () => h(GroupIcon),
      onClick: () => {
        emit("turnIntoGroup");
      },
    });
  }

  if (props.isGroup) {
    options.push({
      label: "Ungroup conditions",
      icon: () => h(UnGroupIcon),
      onClick: () => {
        emit("unGroupConditions");
      },
    });
  }

  options.push({
    label: "Remove",
    component: (opt: { active: boolean }) =>
      TemplateOption({
        option: "Remove",
        icon: "trash-2",
        active: opt.active,
        variant: "danger",
        onClick: () => {
          emit("remove");
        },
      }),
    condition: () => !props.isGroup,
  });

  options.push({
    label: "Remove group",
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
  props.condition[2] = ""; // reset operator when field changes
  resetConditionValue();
};

const resetConditionValue = () => {
  props.condition[3] = "";
};

// Operators with no value input
const noValueOperators = ["changed", "not_changed"];

function getValueControl() {
  const category = props.condition[0] as string;
  const field = props.condition[1] as string;
  const operator = props.condition[2] as string;
  if (!field) return null;

  // Special virtual field: ticket lifecycle event
  if (field === "_ticket_event") {
    if (operator === "is") {
      return h(FormControl, {
        type: "select",
        options: [
          { label: "Created", value: "created" },
          { label: "Updated", value: "updated" },
        ],
      });
    }
    return null;
  }

  // _current_user is handled via the 'Current User' category in the template
  if (field === "_current_user") {
    return null;
  }

  // Tags virtual field — render the TagMultiSelect picker
  if (field === "_tags") {
    return h(TagMultiSelect, {
      modelValue: (props.condition[3] as string) || "",
      "onUpdate:modelValue": (v: string) => {
        props.condition[3] = v;
      },
    });
  }

  if (field === "_comment") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: "Added", value: "added" },
        { label: "Set", value: "set" },
        { label: "Not Set", value: "not set" },
      ],
    });
  }

  if (field === "_communication") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: "Added", value: "added" },
        { label: "Received", value: "received" },
        { label: "Sent", value: "sent" },
        { label: "Set", value: "set" },
        { label: "Not Set", value: "not set" },
      ],
    });
  }

  // Use like/not like with a text input
  if (field === "_comment_text" || field === "_communication_text" || field === "_ticket_received_on" || field === "_communication_received_on") {
    return h(FormControl, { type: "text" });
  }

  // No value needed for pure-change operators
  if (noValueOperators.includes(operator as string)) return null;

  const fieldSource = category === "Requester"
    ? customerFilterableFields.data
    : category === "AI Triage"
      ? aiTriageFilterableFields.data
      : triggerFilterableFields.data;
  const fieldData = fieldSource?.find((f) => f.fieldname == field);
  if (!fieldData) return null;
  const { fieldtype, options } = fieldData;
  if (operator == "is") {
    return h(FormControl, {
      type: "select",
      options: [
        { label: "Set", value: "set" },
        { label: "Not Set", value: "not set" },
      ],
    });
  } else if (["like", "not like", "in", "not in"].includes(operator)) {
    return h(FormControl, { type: "text" });
  } else if (typeSelect.includes(fieldtype) || typeCheck.includes(fieldtype)) {
    const _options = fieldtype == "Check" ? ["Yes", "No"] : getSelectOptions(options);
    return h(FormControl, {
      type: "select",
      options: _options.map((o) => ({ label: o, value: o })),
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
      "onUpdate:modelValue": (v) => updateValue(v),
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

// Operators that require a changed-to/from value
const triggerValueOperators = [
  { label: "Changed from", value: "changed_from" },
  { label: "Changed to", value: "changed_to" },
  { label: "Not Changed from", value: "not_changed_from" },
  { label: "Not Changed to", value: "not_changed_to" },
];

// Operators that need no value
const triggerNoValueOperators = [
  { label: "Changed", value: "changed" },
  { label: "Not Changed", value: "not_changed" },
];

function getOperators() {
  let options = [];
  const category = props.condition[0] as string;
  const field = props.condition[1] as string;
  if (!field && category !== "Current User") return options;

  // "Current User" category maps directly to _current_user virtual field
  const effectiveField = category === "Current User" ? "_current_user" : field;

  if (effectiveField === "_ticket_event") {
    options = [{ label: "Is", value: "is" }];
    const op = options.find((o) => o.value == props.condition[2]);
    props.condition[2] = op?.value || options[0]?.value;
    return options;
  }

  if (effectiveField === "_current_user") {
    options = [
      { label: "Equals", value: "==" },
      { label: "Not Equals", value: "!=" },
    ];
    const op = options.find((o) => o.value == props.condition[2]);
    props.condition[2] = op?.value || options[0]?.value;
    return options;
  }

  if (effectiveField === "_assignee") {
    options = [
      { label: "Is", value: "is" },
      { label: "Equals", value: "==" },
      { label: "Not Equals", value: "!=" },
      { label: "Changed", value: "changed" },
      { label: "Not Changed", value: "not_changed" },
      { label: "Changed from", value: "changed_from" },
      { label: "Changed to", value: "changed_to" },
      { label: "Not Changed from", value: "not_changed_from" },
      { label: "Not Changed to", value: "not_changed_to" },
    ];
    const op = options.find((o) => o.value == props.condition[2]);
    props.condition[2] = op?.value || options[0]?.value;
    return options;
  }

  if (effectiveField === "_tags") {
    options = [
      { label: "In", value: "in" },
      { label: "Not In", value: "not in" },
    ];
    const op = options.find((o) => o.value == props.condition[2]);
    props.condition[2] = op?.value || options[0]?.value;
    return options;
  }

  if (effectiveField === "_comment" || effectiveField === "_communication") {
    options = [{ label: "Is", value: "is" }];
    const op = options.find((o) => o.value == props.condition[2]);
    props.condition[2] = op?.value || options[0]?.value;
    return options;
  }

  if (effectiveField === "_comment_text" || effectiveField === "_communication_text" || effectiveField === "_ticket_received_on" || effectiveField === "_communication_received_on") {
    options = [
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
    ];
    const op = options.find((o) => o.value == props.condition[2]);
    props.condition[2] = op?.value || options[0]?.value;
    return options;
  }

  const fieldSource = category === "Requester"
    ? customerFilterableFields.data
    : category === "AI Triage"
      ? aiTriageFilterableFields.data
      : triggerFilterableFields.data;
  const fieldData = fieldSource?.find((f) => f.fieldname == effectiveField);
  if (!fieldData) return options;
  const { fieldtype, fieldname } = fieldData;
  if (typeString.includes(fieldtype)) {
    options.push(
      ...[
        { label: "Equals", value: "==" },
        { label: "Not Equals", value: "!=" },
        { label: "Like", value: "like" },
        { label: "Not Like", value: "not like" },
        { label: "In", value: "in" },
        { label: "Not In", value: "not in" },
        { label: "Is", value: "is" },
      ]
    );
  }
  if (fieldname === "_assign") {
    options = [
      { label: "Like", value: "like" },
      { label: "Not Like", value: "not like" },
      { label: "Is", value: "is" },
    ];
  }
  if (typeNumber.includes(fieldtype)) {
    options.push(
      ...[
        { label: "Equals", value: "==" },
        { label: "Not Equals", value: "!=" },
        { label: "Like", value: "like" },
        { label: "Not Like", value: "not like" },
        { label: "In", value: "in" },
        { label: "Not In", value: "not in" },
        { label: "Is", value: "is" },
        { label: "<", value: "<" },
        { label: ">", value: ">" },
        { label: "<=", value: "<=" },
        { label: ">=", value: ">=" },
      ]
    );
  }
  if (typeSelect.includes(fieldtype)) {
    options.push(
      ...[
        { label: "Equals", value: "==" },
        { label: "Not Equals", value: "!=" },
        { label: "In", value: "in" },
        { label: "Not In", value: "not in" },
        { label: "Is", value: "is" },
      ]
    );
  }
  if (typeLink.includes(fieldtype)) {
    options.push(
      ...[
        { label: "Equals", value: "==" },
        { label: "Not Equals", value: "!=" },
        { label: "Like", value: "like" },
        { label: "Not Like", value: "not like" },
        { label: "In", value: "in" },
        { label: "Not In", value: "not in" },
        { label: "Is", value: "is" },
      ]
    );
  }
  // Status field supports ordering via HD Ticket Status order field
  if (fieldname === "status") {
    options.push(
      { label: "<", value: "<" },
      { label: ">", value: ">" },
      { label: "<=", value: "<=" },
      { label: ">=", value: ">=" },
    );
  }
  if (typeCheck.includes(fieldtype)) {
    options.push(...[{ label: "Equals", value: "==" }]);
  }
  if (["Duration"].includes(fieldtype)) {
    options.push(
      ...[
        { label: "Like", value: "like" },
        { label: "Not Like", value: "not like" },
        { label: "In", value: "in" },
        { label: "Not In", value: "not in" },
        { label: "Is", value: "is" },
      ]
    );
  }
  if (typeDate.includes(fieldtype)) {
    options.push(
      ...[
        { label: "Equals", value: "==" },
        { label: "Not Equals", value: "!=" },
        { label: "Is", value: "is" },
        { label: ">", value: ">" },
        { label: "<", value: "<" },
        { label: ">=", value: ">=" },
        { label: "<=", value: "<=" },
        { label: "Between", value: "between" },
      ]
    );
  }
  if (typeRating.includes(fieldtype)) {
    options.push(
      ...[
        { label: "Equals", value: "==" },
        { label: "Not Equals", value: "!=" },
        { label: "Is", value: "is" },
        { label: ">", value: ">" },
        { label: "<", value: "<" },
        { label: ">=", value: ">=" },
        { label: "<=", value: "<=" },
      ]
    );
  }

  // Changed/Not Changed apply to Ticket fields only (Requester and AI Triage have no before_doc)
  if (category === "Ticket") {
    options.push(...triggerNoValueOperators);
    // Changed from/to excluded for Check fields
    if (!typeCheck.includes(fieldtype)) {
      options.push(...triggerValueOperators);
    }
  }

  const op = options.find((o) => o.value == props.condition[2]);
  props.condition[2] = op?.value || options[0]?.value;
  return options;
}
</script>
