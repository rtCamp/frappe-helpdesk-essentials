<!-- New file (no stock equivalent): trigger actions editor. -->
<template>
  <!-- Empty state: click to add first action -->
  <div
    v-if="props.actions.length === 0 && !props.readOnly"
    class="flex p-4 items-center cursor-pointer justify-center gap-2 text-sm border border-dashed border-outline-gray-2 text-ink-gray-4 rounded-md hover:bg-surface-gray-1 transition"
    @click="addAction"
  >
    <FeatherIcon name="plus" class="h-4 w-4" />
    {{ __("Add an action") }}
  </div>

  <!-- Empty read-only state -->
  <div
    v-else-if="props.actions.length === 0 && props.readOnly"
    class="flex p-4 items-center justify-center gap-2 text-sm border border-dashed border-outline-gray-1 text-ink-gray-4 rounded-md"
  >
    {{ __("No action added") }}
  </div>

  <div
    v-for="(action, idx) in props.actions"
    :key="idx"
    class="flex flex-col gap-3 border border-outline-gray-1 rounded-lg p-4"
  >
    <div class="overflow-x-auto">
      <div class="flex items-end gap-2 min-w-[400px]">
        <div :class="['grid gap-3 flex-1', (action.sub_category === '_add_comment' || action.sub_category === '_autoreply') ? 'grid-cols-1' : 'grid-cols-2']">
          <div class="flex flex-col gap-1 min-w-[160px] overflow-hidden">
            <label class="text-xs font-medium text-ink-gray-5">
              {{ action.category === "Notify By" ? __("Type") : action.category ? __("Field") : __("Category") }}
            </label>
            <div v-if="action.category !== ''" class="flex items-center gap-1">
              <button
                v-if="!props.readOnly"
                type="button"
                class="shrink-0 text-ink-gray-4 hover:text-ink-gray-7 transition"
                :title="__('Change type')"
                @click="resetActionToTypeSelector(idx)"
              >
                <FeatherIcon name="arrow-left" class="h-3.5 w-3.5" />
              </button>
              <div :class="props.readOnly ? 'pointer-events-none opacity-60 select-none flex-1' : 'flex-1'">
                <Autocomplete
                  :model-value="
                    fieldOptionsForCategory(action.category).find(
                      (o) => o.value === action.sub_category
                    ) ??
                      (action.sub_category
                        ? { label: action.sub_category, value: action.sub_category }
                        : undefined)
                  "
                  :options="fieldOptionsForCategory(action.category)"
                  :placeholder="__('Search field...')"
                  @update:model-value="(v) => { action.sub_category = v?.value ?? ''; action.value = ''; }"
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

          <div v-if="action.sub_category !== '_add_comment' && action.sub_category !== '_autoreply'" class="flex flex-col gap-1 min-w-[160px] overflow-hidden">
            <label class="text-xs font-medium text-ink-gray-5">
              {{ action.category === "Notify By" ? __("Recipients") : __("Value") }}
            </label>
            <template v-if="action.category === 'Ticket' && action.sub_category">
              <div
                v-if="action.sub_category === '_add_tags' || action.sub_category === '_remove_tags'"
                :class="props.readOnly ? 'pointer-events-none opacity-60 select-none' : ''"
              >
                <TagMultiSelect v-model="action.value" />
              </div>
              <div
                v-else-if="action.sub_category === '_assignee'"
                :class="props.readOnly ? 'pointer-events-none opacity-60 select-none' : ''"
              >
                <PersonAutocomplete
                  :model-value="assigneeOptions.find((o) => o.value === action.value) ?? (action.value ? personOption('', action.value) : undefined)"
                  :options="assigneeOptions"
                  :placeholder="__('Select assignee')"
                  :loading="agentSearchLoading"
                  @update:model-value="(v: { value: string } | undefined) => { action.value = v?.value ?? '' }"
                  @update:query="onAgentSearch"
                />
              </div>
              <FormControl
                v-else-if="getFieldType(fieldDataMap, action.sub_category) === 'select'"
                v-model="action.value"
                type="select"
                :options="getFieldSelectOptions(fieldDataMap, action.sub_category)"
                :disabled="props.readOnly"
              />
              <Link
                v-else-if="getFieldType(fieldDataMap, action.sub_category) === 'link'"
                v-model="action.value"
                :doctype="getFieldLinkDoctype(fieldDataMap, action.sub_category)"
                :placeholder="__('Search...')"
                :disabled="props.readOnly"
              />
              <DateTimePicker
                v-else-if="getFieldType(fieldDataMap, action.sub_category) === 'datetime'"
                v-model="action.value"
                :doctype="getFieldLinkDoctype(fieldDataMap, action.sub_category)"
                :placeholder="__('Select date and time')"
                :disabled="props.readOnly"
              />
              <DatePicker
                v-else-if="getFieldType(fieldDataMap, action.sub_category) === 'date'"
                v-model="action.value"
                :doctype="getFieldLinkDoctype(fieldDataMap, action.sub_category)"
                :placeholder="__('Select date')"
                :disabled="props.readOnly"
              />
              <FormControl v-else v-model="action.value" type="text" :placeholder="__('Value')" :disabled="props.readOnly" />
            </template>
            <div
              v-else-if="action.category === 'Notify By' && action.sub_category === 'user_email'"
              :class="props.readOnly ? 'pointer-events-none opacity-60 select-none' : ''"
            >
              <PersonAutocomplete
                :model-value="notifyRecipientOptions.find((o) => o.value === action.value) ?? (action.value && !['Requester','Requester CC','Assigned Agent','Current User','All Agents'].includes(action.value) ? personOption(userStore.getUser(action.value).full_name, action.value) : undefined)"
                :options="notifyRecipientOptions"
                :placeholder="__('Search recipients...')"
                :loading="userSearchLoading"
                @update:model-value="(v) => (action.value = v?.value ?? '')"
                @update:query="onUserSearch"
              />
            </div>
            <div
              v-else-if="action.category === 'Notify By' && action.sub_category === 'team_email'"
              :class="props.readOnly ? 'pointer-events-none opacity-60 select-none' : ''"
            >
              <Autocomplete
                :model-value="teamAutocompleteOptions.find((o) => o.value === action.value) ?? (action.value ? { label: action.value, value: action.value } : undefined)"
                :options="teamAutocompleteOptions"
                :placeholder="__('Search teams...')"
                @update:model-value="(v) => (action.value = v?.value ?? '')"
                @update:query="onTeamQuery"
              />
            </div>
            <template v-else-if="(action.category === 'Requester' || action.category === 'AI Triage') && action.sub_category">
              <FormControl
                v-if="getFieldType(fieldMapForCategory(action.category), action.sub_category) === 'select'"
                v-model="action.value"
                type="select"
                :options="getFieldSelectOptions(fieldMapForCategory(action.category), action.sub_category)"
                :disabled="props.readOnly"
              />
              <Link
                v-else-if="getFieldType(fieldMapForCategory(action.category), action.sub_category) === 'link'"
                v-model="action.value"
                :doctype="getFieldLinkDoctype(fieldMapForCategory(action.category), action.sub_category)"
                :placeholder="__('Search...')"
                :disabled="props.readOnly"
              />
              <FormControl v-else v-model="action.value" type="text" :placeholder="__('Value')" :disabled="props.readOnly" />
            </template>
            <FormControl v-else type="select" :options="[{ label: __('—'), value: '' }]" :model-value="''" disabled />
          </div>
        </div>

        <Button v-if="!props.readOnly" variant="ghost" icon="trash-2" size="sm" theme="red" @click="removeAction(idx)" />
      </div>
    </div>

    <template v-if="action.category === 'Ticket' && (action.sub_category === '_add_comment' || action.sub_category === '_autoreply')">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-medium text-ink-gray-5">
          {{ action.sub_category === '_add_comment' ? __("Body") : __("Autoreply Message") }}
        </label>
        <TextEditor
          :key="'comment-' + idx"
          :content="action.message"
          :placeholder="action.sub_category === '_add_comment' ? __('Comment body — type {{ to insert variables') : __('Autoreply email body — type {{ to insert variables')"
          class="border border-outline-gray-2 rounded-md p-2"
          editor-class="min-h-[80px] max-h-48 overflow-y-auto prose-sm rounded-b-md"
          :extensions="[jinjaExtension]"
          :editable="!props.readOnly"
          :upload-args="{ private: false }"
          @change="(v: string) => { action.message = v; }"
        >
          <template v-if="!props.readOnly" #bottom>
            <TextEditorFixedMenu class="-ml-1 overflow-x-auto w-full" :buttons="textEditorMenuButtons" />
          </template>
        </TextEditor>
      </div>
    </template>

    <template v-if="action.category === 'Notify By' && action.sub_category && action.value">
      <div class="flex flex-col gap-1">
        <label class="text-xs font-medium text-ink-gray-5">{{ __("Subject") }}</label>
        <JinjaInput
          v-model="action.subject"
          :placeholder="__('Email subject, e.g. Update on {{ ticket.subject }}')"
          :disabled="props.readOnly"
        />
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-medium text-ink-gray-5">{{ __("Message") }}</label>
        <TextEditor
          :key="'msg-' + idx"
          :content="action.message"
          :placeholder="__('Message body — type {{ to insert variables')"
          class="border border-outline-gray-2 rounded-md p-2"
          editor-class="min-h-[80px] max-h-48 overflow-y-auto prose-sm rounded-b-md"
          :extensions="[jinjaExtension]"
          :editable="!props.readOnly"
          :upload-args="{ private: false }"
          @change="(v: string) => { action.message = v; }"
        >
          <template v-if="!props.readOnly" #bottom>
            <TextEditorFixedMenu class="-ml-1 overflow-x-auto w-full" :buttons="textEditorMenuButtons" />
          </template>
        </TextEditor>
      </div>
    </template>
  </div>

  <div v-if="props.actions.length > 0 && !props.readOnly" class="flex items-center gap-2">
    <Button icon-left="plus" :label="__('Add action')" size="sm" @click="addAction" />
  </div>

  <!-- Floating dropdown for {{ variable suggestions inside TextEditor -->
  <JinjaDropdown
    :active="jinjaState.active"
    :items="jinjaState.items"
    :selected-index="jinjaState.selectedIndex"
    :anchor-rect="jinjaState.cursorRect"
    @select="jinjaInsertVariable"
    @hover="(i) => (jinjaState.selectedIndex = i)"
  />
</template>

<script setup lang="ts">
import { useAgentSearch, ensureAgent } from "@/composables/useAgentList";
import { useUserSearch } from "@/composables/useUserList";
import { useUserStore } from "@/stores/user";
import { filterableFields } from "@/components/conditions-filter/filterableFields";
import { aiTriageFilterableFields } from "../conditions-filter/triggerFilterableFields";
import { textEditorMenuButtons } from "@/utils";
import { __ } from "@/translation";
import { Link } from "@/components";
import PersonAutocomplete from "@/components/PersonAutocomplete.vue";
import { personOption } from "@/utils/personOption";
import { Autocomplete, Button, DatePicker, DateTimePicker, FeatherIcon, FormControl, TextEditor, TextEditorFixedMenu, createResource } from "frappe-ui";
import { computed, onMounted, PropType } from "vue";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import TagMultiSelect from "./TagMultiSelect.vue";
import { useJinjaVariables } from "@/composables/useJinjaVariables";
import { createJinjaSuggestion } from "./JinjaSuggestion";
import JinjaDropdown from "@/components/jinja-variables/JinjaDropdown.vue";
import JinjaInput from "@/components/jinja-variables/JinjaInput.vue";

interface ActionItem {
  category: string;
  sub_category: string;
  value: string;
  subject: string;
  message: string;
}

interface UserData {
  full_name?: string;
  email: string;
  name?: string;
  role?: string;
}

interface FieldData {
  label: string;
  fieldname: string;
  value?: string;
  fieldtype: string;
  options?: string;
}

const SYSTEM_FIELDS = new Set([
  "name", "creation", "modified", "modified_by", "owner",
  "docstatus", "idx", "parent", "parentfield", "parenttype",
]);

const customerFilterableFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  params: { doctype: "HD Customer", ignore_team_restrictions: true },
  transform: (data: FieldData[]) =>
    data
      .filter((f) => !f.fieldname.startsWith("_") && !SYSTEM_FIELDS.has(f.fieldname))
      .map((f) => ({ label: f.label, value: f.fieldname, ...f })),
});

const props = defineProps({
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

const { agentData, onAgentSearch, agentSearchLoading } = useAgentSearch();
const { searchResults: userSearchResults, onUserSearch, userSearchLoading } = useUserSearch();
const userStore = useUserStore();

onMounted(() => {
  for (const action of props.actions) {
    if (action.sub_category === '_assignee') {
      ensureAgent(action.value);
    }
  }
});

const { perms: hdxPerms } = useHdxPermissions();
// AI Triage is offered only while AI triage is switched on in HDX Settings.
const actionTypeOptions = computed(() =>
  [
  { label: __("— Select type —"), value: "" },
  { label: __("Ticket"), value: "Ticket" },
  { label: __("Notify By"), value: "Notify By" },
  { label: __("Requester"), value: "Requester" },
  { label: __("AI Triage"), value: "AI Triage" },
].filter((o) => o.value !== "AI Triage" || hdxPerms.ai_enabled)
);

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

let teamSearchTimer: ReturnType<typeof setTimeout> | null = null;
function onTeamQuery(q: string) {
  if (teamSearchTimer) clearTimeout(teamSearchTimer);
  teamSearchTimer = setTimeout(() => {
    teamSearchResource.submit({
      doctype: "HD Team",
      fields: ["name"],
      filters: q ? [["name", "like", `%${q}%`]] : [],
      limit: 20,
    });
  }, 250);
}

const teamAutocompleteOptions = computed(() => [
  { label: __("Assigned Team"), value: "_assigned_team" },
  ...((teamSearchResource.data as { name: string }[]) || []).map((t) => ({
    label: t.name,
    value: t.name,
  })),
]);

const notifyRecipientOptions = computed(() => [
  { label: __("Requester"), value: "Requester" },
   { label: __("Requester and CCs"), value: "Requester CC" },
  { label: __("Assigned Agent"), value: "Assigned Agent" },
  { label: __("Current User"), value: "Current User" },
  { label: __("All Agents"), value: "All Agents" },
  ...((userSearchResults.value ?? userStore.users.data ?? []) as UserData[]).map((u: UserData) =>
    personOption(u.full_name, u.email)
  ),
]);

const assigneeOptions = computed(() => [
  { label: "—", value: "-" },
  { label: __("(Current User)"), value: "(current_user)" },
  { label: __("(Requester)"), value: "(requester)" },
  ...((agentData.value as UserData[]) || []).map((u: UserData) => personOption(u.full_name, u.email)),
]);

function makeFieldMap(data: FieldData[] | null): Map<string, FieldData> {
  const map = new Map<string, FieldData>();
  for (const f of data || []) map.set(f.fieldname, f);
  return map;
}

const fieldDataMap = computed(() => makeFieldMap(filterableFields.data as FieldData[]));
const customerFieldDataMap = computed(() => makeFieldMap(customerFilterableFields.data as FieldData[]));
const aiTriageFieldDataMap = computed(() => makeFieldMap(aiTriageFilterableFields.data as FieldData[]));

function fieldOptionsForCategory(category: string) {
  if (category === "Ticket") return ticketFieldOptions.value;
  if (category === "Requester") return customerFieldOptions.value;
  if (category === "AI Triage") return aiTriageFieldOptions.value;
  return notifySubCategoryOptions;
}

function fieldMapForCategory(category: string): Map<string, FieldData> {
  if (category === "Requester") return customerFieldDataMap.value;
  if (category === "AI Triage") return aiTriageFieldDataMap.value;
  return fieldDataMap.value;
}

const customerFieldOptions = computed(() => {
  const fields = (customerFilterableFields.data as FieldData[]) || [];
  return [
    { label: __("— Select Field —"), value: "" },
    ...fields.map((f: FieldData) => ({ label: f.label, value: f.fieldname })),
  ];
});

const aiTriageFieldOptions = computed(() => {
  const fields = (aiTriageFilterableFields.data as FieldData[]) || [];
  return [
    { label: __("— Select Field —"), value: "" },
    ...fields.map((f: FieldData) => ({ label: f.label, value: f.fieldname })),
  ];
});

// Mirrors EXCLUDED_FIELDS in triggerFilterableFields.ts
const EXCLUDED_FIELDNAMES = new Set([
  "_assign",
  "hdx_solved_on",
  "hdx_direct_closed_on",
  // Locked once set; backend denylists it too.
  "customer",
]);

const ticketFieldOptions = computed(() => {
  const fields = ((filterableFields.data as FieldData[]) || []).filter(
    (f: FieldData) => !SYSTEM_FIELDS.has(f.fieldname) && !EXCLUDED_FIELDNAMES.has(f.fieldname)
  );
  return [
    { label: __("— Select Field —"), value: "" },
    { label: __("Add Tags"), value: "_add_tags" },
    { label: __("Remove Tags"), value: "_remove_tags" },
    { label: __("Assignee"), value: "_assignee" },
    { label: __("Comment (Private)"), value: "_add_comment" },
    { label: __("Autoreply "), value: "_autoreply" },
    ...fields.map((f: FieldData) => ({ label: f.label, value: f.fieldname })),
  ];
});

function getFieldType(map: Map<string, FieldData>, fieldname: string): "select" | "text" | "link" | "date" | "datetime" {
  const f = map.get(fieldname);
  if (!f) return "text";
  if (f.fieldtype === "Select" || f.fieldtype === "Check") return "select";
  if (f.fieldtype === "Link") return "link";
  if (f.fieldtype === "Date") return "date";
  if (f.fieldtype === "Datetime") return "datetime";
  return "text";
}

function getFieldLinkDoctype(map: Map<string, FieldData>, fieldname: string): string {
  return map.get(fieldname)?.options || "";
}

function getFieldSelectOptions(map: Map<string, FieldData>, fieldname: string) {
  const f = map.get(fieldname);
  if (!f) return [];
  if (f.fieldtype === "Check") return [{ label: "Yes", value: "1" }, { label: "No", value: "0" }];
  return (f.options || "").split("\n").filter(Boolean).map((o: string) => ({ label: o, value: o }));
}

function blankAction() {
  return { category: "", sub_category: "", value: "", subject: "", message: "" };
}

function addAction() {
  emit("update:actions", [...props.actions, blankAction()]);
}

function removeAction(idx: number) {
  emit("update:actions", props.actions.filter((_, i) => i !== idx));
}

function resetActionToTypeSelector(idx: number) {
  emit("update:actions", props.actions.map((a, i) => (i === idx ? blankAction() : a)));
}

const { filterVars } = useJinjaVariables();
const { extension: jinjaExtension, state: jinjaState, insertVariable: jinjaInsertVariable } =
  createJinjaSuggestion(filterVars);

onMounted(() => {
  if (!filterableFields.fetched) filterableFields.submit();
  if (!customerFilterableFields.fetched) customerFilterableFields.submit();
});
</script>
