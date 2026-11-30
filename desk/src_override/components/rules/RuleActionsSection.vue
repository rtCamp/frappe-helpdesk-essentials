<!-- New file (no stock equivalent): actions editor for a trigger or automation (ticket field updates, notifications, requester updates). -->
<template>
  <div
    v-if="props.actions.length === 0 && !props.readOnly"
    class="flex p-4 items-center cursor-pointer justify-center gap-2 text-sm border border-dashed border-outline-gray-2 text-ink-gray-4 rounded-5 hover:bg-surface-gray-1 transition"
    @click="addAction"
  >
    <LucidePlus class="h-4 w-4" />
    {{ __("Add an action") }}
  </div>

  <div
    v-else-if="props.actions.length === 0 && props.readOnly"
    class="flex p-4 items-center justify-center gap-2 text-sm border border-dashed border-outline-gray-1 text-ink-gray-4 rounded-5"
  >
    {{ __("No action added") }}
  </div>

  <div
    v-for="(action, idx) in props.actions"
    :key="idx"
    class="flex flex-col gap-3 border border-outline-gray-1 rounded-6 p-4"
  >
    <div class="overflow-x-auto">
      <div class="flex items-end gap-2 min-w-[400px]">
        <div
          :class="[
            'grid gap-3 flex-1',
            action.sub_category === '_add_comment' ||
            action.sub_category === '_autoreply'
              ? 'grid-cols-1'
              : 'grid-cols-2',
          ]"
        >
          <div class="flex flex-col gap-1 min-w-[160px] overflow-hidden">
            <label class="text-xs font-medium text-ink-gray-5">
              {{
                action.category === "Notify By"
                  ? __("Type")
                  : action.category
                  ? __("Field")
                  : __("Category")
              }}
            </label>
            <div v-if="action.category !== ''" class="flex items-center gap-1">
              <button
                v-if="!props.readOnly"
                type="button"
                class="shrink-0 text-ink-gray-4 hover:text-ink-gray-7 transition"
                :title="__('Change type')"
                @click="resetActionToTypeSelector(idx)"
              >
                <LucideArrowLeft class="h-3.5 w-3.5" />
              </button>
              <div
                :class="
                  props.readOnly
                    ? 'pointer-events-none opacity-60 select-none flex-1'
                    : 'flex-1'
                "
              >
                <Combobox
                  class="w-full"
                  trigger="button"
                  :model-value="action.sub_category || null"
                  :options="fieldOptionsForCategory(action.category)"
                  :placeholder="__('Search field...')"
                  @update:selected-option="
                    (selected) => {
                      action.sub_category = String(selected?.value ?? '');
                      action.value = '';
                    }
                  "
                />
              </div>
            </div>
            <FormControl
              v-else
              v-model="action.category"
              type="select"
              :options="actionTypeOptions"
              :disabled="props.readOnly"
              @change="
                () => {
                  action.sub_category = '';
                  action.value = '';
                  action.subject = '';
                  action.message = '';
                }
              "
            />
          </div>

          <div
            v-if="
              action.sub_category !== '_add_comment' &&
              action.sub_category !== '_autoreply'
            "
            class="flex flex-col gap-1 min-w-[160px] overflow-hidden"
          >
            <label class="text-xs font-medium text-ink-gray-5">
              {{
                action.category === "Notify By" ? __("Recipients") : __("Value")
              }}
            </label>
            <template
              v-if="action.category === 'Ticket' && action.sub_category"
            >
              <div
                v-if="
                  action.sub_category === '_add_tags' ||
                  action.sub_category === '_remove_tags' ||
                  action.sub_category === '_set_tags'
                "
                :class="
                  props.readOnly
                    ? 'pointer-events-none opacity-60 select-none'
                    : ''
                "
              >
                <TagMultiSelect v-model="action.value" />
              </div>
              <div
                v-else-if="action.sub_category === '_assignee'"
                :class="
                  props.readOnly
                    ? 'pointer-events-none opacity-60 select-none'
                    : ''
                "
              >
                <PersonAutocomplete
                  :model-value="selectedOption(assigneeOptions, action.value)"
                  :options="assigneeOptions"
                  :placeholder="__('Select assignee')"
                  @update:model-value="
                    (selected) => (action.value = selected?.value ?? '')
                  "
                />
              </div>
              <FormControl
                v-else-if="
                  getFieldType(fieldDataMap, action.sub_category) === 'select'
                "
                v-model="action.value"
                type="select"
                :options="
                  getFieldSelectOptions(fieldDataMap, action.sub_category)
                "
                :disabled="props.readOnly"
              />
              <Link
                v-else-if="
                  getFieldType(fieldDataMap, action.sub_category) === 'link'
                "
                v-model="action.value"
                :doctype="
                  getFieldLinkDoctype(fieldDataMap, action.sub_category)
                "
                :placeholder="__('Search...')"
                :disabled="props.readOnly"
              />
              <DateTimePicker
                v-else-if="
                  getFieldType(fieldDataMap, action.sub_category) === 'datetime'
                "
                v-model="action.value"
                :placeholder="__('Select date and time')"
                :disabled="props.readOnly"
              />
              <DatePicker
                v-else-if="
                  getFieldType(fieldDataMap, action.sub_category) === 'date'
                "
                v-model="action.value"
                :placeholder="__('Select date')"
                :disabled="props.readOnly"
              />
              <FormControl
                v-else
                v-model="action.value"
                type="text"
                :placeholder="__('Value')"
                :disabled="props.readOnly"
              />
            </template>
            <div
              v-else-if="
                action.category === 'Notify By' &&
                action.sub_category === 'user_email'
              "
              :class="
                props.readOnly
                  ? 'pointer-events-none opacity-60 select-none'
                  : ''
              "
            >
              <PersonAutocomplete
                :model-value="
                  selectedOption(notifyRecipientOptions, action.value)
                "
                :options="notifyRecipientOptions"
                :placeholder="__('Search recipients...')"
                @update:model-value="
                  (selected) => (action.value = selected?.value ?? '')
                "
              />
            </div>
            <div
              v-else-if="
                action.category === 'Notify By' &&
                action.sub_category === 'team_email'
              "
              :class="
                props.readOnly
                  ? 'pointer-events-none opacity-60 select-none'
                  : ''
              "
            >
              <Combobox
                v-model:query="teamQuery"
                class="w-full"
                trigger="button"
                :model-value="action.value || null"
                :options="teamAutocompleteOptions"
                :placeholder="__('Search teams...')"
                @update:open="teamQuery = ''"
                @update:selected-option="
                  (selected) => (action.value = String(selected?.value ?? ''))
                "
              />
            </div>
            <template
              v-else-if="action.category === 'Requester' && action.sub_category"
            >
              <FormControl
                v-if="
                  getFieldType(
                    fieldMapForCategory(action.category),
                    action.sub_category
                  ) === 'select'
                "
                v-model="action.value"
                type="select"
                :options="
                  getFieldSelectOptions(
                    fieldMapForCategory(action.category),
                    action.sub_category
                  )
                "
                :disabled="props.readOnly"
              />
              <Link
                v-else-if="
                  getFieldType(
                    fieldMapForCategory(action.category),
                    action.sub_category
                  ) === 'link'
                "
                v-model="action.value"
                :doctype="
                  getFieldLinkDoctype(
                    fieldMapForCategory(action.category),
                    action.sub_category
                  )
                "
                :placeholder="__('Search...')"
                :disabled="props.readOnly"
              />
              <FormControl
                v-else
                v-model="action.value"
                type="text"
                :placeholder="__('Value')"
                :disabled="props.readOnly"
              />
            </template>
            <FormControl
              v-else
              type="select"
              :options="[{ label: __('—'), value: '' }]"
              :model-value="''"
              disabled
            />
          </div>
        </div>

        <Button
          v-if="!props.readOnly"
          variant="ghost"
          icon="lucide-trash-2"
          size="sm"
          theme="red"
          @click="removeAction(idx)"
        />
      </div>
    </div>

    <template
      v-if="
        action.category === 'Ticket' &&
        (action.sub_category === '_add_comment' ||
          action.sub_category === '_autoreply')
      "
    >
      <div class="flex flex-col gap-1">
        <label class="text-xs font-medium text-ink-gray-5">
          {{
            action.sub_category === "_add_comment"
              ? __("Body")
              : __("Autoreply Message")
          }}
        </label>
        <TemplateEditor
          v-model="action.message"
          :placeholder="
            action.sub_category === '_add_comment'
              ? __('Comment body — type {{ to insert variables')
              : __('Autoreply email body — type {{ to insert variables')
          "
          class="border border-outline-gray-2 rounded-5 p-2"
          :editable="!props.readOnly"
        />
      </div>
    </template>

    <template
      v-if="
        action.category === 'Notify By' && action.sub_category && action.value
      "
    >
      <div class="flex flex-col gap-1">
        <label class="text-xs font-medium text-ink-gray-5">{{
          __("Subject")
        }}</label>
        <TemplateInput
          v-model="action.subject"
          :placeholder="
            __('Email subject, e.g. Update on {{ ticket.subject }}')
          "
          :disabled="props.readOnly"
        />
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-medium text-ink-gray-5">{{
          __("Message")
        }}</label>
        <TemplateEditor
          v-model="action.message"
          :placeholder="__('Message body — type {{ to insert variables')"
          class="border border-outline-gray-2 rounded-5 p-2"
          :editable="!props.readOnly"
        />
      </div>
    </template>
  </div>

  <div
    v-if="props.actions.length > 0 && !props.readOnly"
    class="flex items-center gap-2"
  >
    <Button
      icon-left="lucide-plus"
      :label="__('Add action')"
      size="sm"
      @click="addAction"
    />
  </div>
</template>

<script setup lang="ts">
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { usePersonOptions } from "@/composables/usePersonOptions";
import { __ } from "@/translation";
import { Link } from "@/components";
import PersonAutocomplete from "@/components/PersonAutocomplete.vue";
import TagMultiSelect from "@/components/trigger/TagMultiSelect.vue";
import {
  Button,
  Combobox,
  DatePicker,
  DateTimePicker,
  FormControl,
  createResource,
} from "frappe-ui";
import { computed, onMounted, PropType, ref, watch } from "vue";
import {
  customerFields,
  loadRuleFields,
  ticketFields,
  type RuleField,
  type RuleKind,
} from "./ruleFields";
import TemplateEditor from "./TemplateEditor.vue";
import TemplateInput from "./TemplateInput.vue";
import LucideArrowLeft from "~icons/lucide/arrow-left";
import LucidePlus from "~icons/lucide/plus";

interface ActionItem {
  category: string;
  sub_category: string;
  value: string;
  subject: string;
  message: string;
}

const props = defineProps({
  kind: {
    type: String as PropType<RuleKind>,
    required: true,
  },
  actions: {
    type: Array as PropType<ActionItem[]>,
    required: true,
  },
  readOnly: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["update:actions"]);

// Triggers run on a user's change, so they can address that user;
// automations run on a schedule.
const isTrigger = computed(() => props.kind === "trigger");

const { agentOptions, userOptions, selectedOption } = usePersonOptions();

const actionTypeOptions = [
  { label: __("— Select type —"), value: "" },
  { label: __("Ticket"), value: "Ticket" },
  { label: __("Notify By"), value: "Notify By" },
  { label: __("Requester"), value: "Requester" },
];

const notifySubCategoryOptions = [
  { label: __("— Select type —"), value: "" },
  { label: __("User Email"), value: "user_email" },
  { label: __("Team Email"), value: "team_email" },
];

const teamSearchResource = createResource({
  url: "frappe.client.get_list",
  params: { doctype: "HD Team", fields: ["name"], limit: 20 },
  auto: true,
});

// Search text of the open team picker; only one picker is open at a time.
const teamQuery = ref("");
watch(teamQuery, (query) => onTeamQuery(query));

let teamSearchTimer: ReturnType<typeof setTimeout> | null = null;
function onTeamQuery(query: string) {
  if (teamSearchTimer) clearTimeout(teamSearchTimer);
  teamSearchTimer = setTimeout(() => {
    teamSearchResource.submit({
      doctype: "HD Team",
      fields: ["name"],
      filters: query ? [["name", "like", `%${query}%`]] : [],
      limit: 20,
    });
  }, 250);
}

const teamAutocompleteOptions = computed(() => [
  { label: __("Assigned Team"), value: "_assigned_team" },
  ...((teamSearchResource.data as { name: string }[]) || []).map((team) => ({
    label: team.name,
    value: team.name,
  })),
]);

const notifyRecipientOptions = computed(() => [
  { label: __("Requester"), value: "Requester" },
  { label: __("Requester and CCs"), value: "Requester CC" },
  { label: __("Assigned Agent"), value: "Assigned Agent" },
  ...(isTrigger.value
    ? [{ label: __("Current User"), value: "Current User" }]
    : []),
  { label: __("All Agents"), value: "All Agents" },
  ...userOptions.value,
]);

const assigneeOptions = computed(() => [
  { label: "—", value: "-" },
  ...(isTrigger.value
    ? [{ label: __("(Current User)"), value: "(current_user)" }]
    : []),
  { label: __("(Requester)"), value: "(requester)" },
  ...agentOptions.value,
]);

function makeFieldMap(fields: RuleField[]): Map<string, RuleField> {
  return new Map(fields.map((field) => [field.fieldname, field]));
}

const fieldDataMap = computed(() => makeFieldMap(ticketFields()));
const customerFieldDataMap = computed(() =>
  makeFieldMap(customerFields.data ?? [])
);

function fieldOptionsForCategory(category: string) {
  if (category === "Ticket") return ticketFieldOptions.value;
  if (category === "Requester") return customerFieldOptions.value;
  return notifySubCategoryOptions;
}

function fieldMapForCategory(category: string): Map<string, RuleField> {
  if (category === "Requester") return customerFieldDataMap.value;
  return fieldDataMap.value;
}

const customerFieldOptions = computed(() => [
  { label: __("— Select Field —"), value: "" },
  ...((customerFields.data as RuleField[]) ?? []).map((field) => ({
    label: field.label,
    value: field.fieldname,
  })),
]);

// Fields rule actions may not set come from the server's get_ui_context.
const { perms: hdxPerms } = useHdxPermissions();

const ticketFieldOptions = computed(() => [
  { label: __("— Select Field —"), value: "" },
  { label: __("Add Tags"), value: "_add_tags" },
  { label: __("Remove Tags"), value: "_remove_tags" },
  { label: __("Set Tags"), value: "_set_tags" },
  { label: __("Assignee"), value: "_assignee" },
  { label: __("Comment (Private)"), value: "_add_comment" },
  { label: __("Autoreply "), value: "_autoreply" },
  ...ticketFields()
    .filter(
      // Tags are set with Set Tags, above.
      (field) =>
        field.fieldname !== "_user_tags" &&
        !hdxPerms.protected_fields.rule.includes(field.fieldname)
    )
    .map((field) => ({ label: field.label, value: field.fieldname })),
]);

function getFieldType(
  map: Map<string, RuleField>,
  fieldname: string
): "select" | "text" | "link" | "date" | "datetime" {
  const field = map.get(fieldname);
  if (!field) return "text";
  if (field.fieldtype === "Select" || field.fieldtype === "Check")
    return "select";
  if (field.fieldtype === "Link") return "link";
  if (field.fieldtype === "Date") return "date";
  if (field.fieldtype === "Datetime") return "datetime";
  return "text";
}

function getFieldLinkDoctype(
  map: Map<string, RuleField>,
  fieldname: string
): string {
  return map.get(fieldname)?.options || "";
}

function getFieldSelectOptions(map: Map<string, RuleField>, fieldname: string) {
  const field = map.get(fieldname);
  if (!field) return [];
  if (field.fieldtype === "Check")
    return [
      { label: __("Yes"), value: "1" },
      { label: __("No"), value: "0" },
    ];
  return (field.options || "")
    .split("\n")
    .filter(Boolean)
    .map((option: string) => ({ label: option, value: option }));
}

function blankAction() {
  return {
    category: "",
    sub_category: "",
    value: "",
    subject: "",
    message: "",
  };
}

function addAction() {
  emit("update:actions", [...props.actions, blankAction()]);
}

function removeAction(idx: number) {
  emit(
    "update:actions",
    props.actions.filter((_, index) => index !== idx)
  );
}

function resetActionToTypeSelector(idx: number) {
  emit(
    "update:actions",
    props.actions.map((action, index) =>
      index === idx ? blankAction() : action
    )
  );
}

onMounted(() => loadRuleFields(props.kind));
</script>
