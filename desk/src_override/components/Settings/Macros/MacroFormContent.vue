<!-- New file (no stock equivalent): macro form body shared by the create dialog and the edit page. -->
<template>
  <div
    v-if="readonly"
    class="rounded-lg border border-outline-amber-2 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-6"
  >
    {{ __("You do not have permission to edit this macro.") }}
  </div>
  <!-- The card scrolls internally so added actions never grow the page or dialog. -->
  <div
    class="border border-outline-gray-1 rounded-lg bg-surface-base flex flex-col flex-1 min-h-0 overflow-hidden"
  >
    <div class="p-4 flex flex-col gap-4 overflow-y-auto min-h-0">
      <div class="flex flex-col gap-5">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-5 items-start">
          <div class="flex flex-col gap-1">
            <span class="text-xs text-ink-gray-4"
              >{{ __("Title") }} <span class="text-ink-red-6">*</span></span
            >
            <FormControl
              v-model="macroData.title"
              type="text"
              size="sm"
              variant="subtle"
              max-length="140"
              :disabled="readonly"
              @change="$emit('validate', 'title')"
            />
            <ErrorMessage class="text-p-sm" :message="errors.title" />
          </div>
          <div class="flex flex-col gap-1">
            <span class="text-xs text-ink-gray-4">{{ __("Scope") }}</span>
            <!-- No icon slot: each option's icon already shows in the trigger and rows. -->
            <FormControl
              v-model="macroData.available_for"
              type="select"
              size="sm"
              variant="subtle"
              :options="scopeDropdownOptions"
              :disabled="readonly"
              required
            />
            <span class="text-xs text-ink-gray-5">
              {{ __("Choose who can view and use this macro") }}
            </span>
          </div>
        </div>
        <div class="flex flex-col gap-1">
          <span class="text-xs text-ink-gray-4">{{ __("Description") }}</span>
          <FormControl
            v-model="macroData.description"
            type="textarea"
            size="sm"
            variant="subtle"
            :rows="2"
            :disabled="readonly"
          />
        </div>
        <div class="flex items-center gap-2">
          <span class="text-sm font-medium text-ink-gray-7">{{
            __("Enabled")
          }}</span>
          <Switch v-model="macroData.enabled" :disabled="readonly" />
        </div>
      </div>

      <div
        v-if="macroData.available_for === 'Team'"
        class="pt-4 -mx-4 px-4 border-t border-outline-gray-1 flex flex-col gap-5"
      >
        <div class="flex flex-col gap-1">
          <span class="text-xs text-ink-gray-4"
            >{{ __("Teams") }} <span class="text-ink-red-6">*</span></span
          >
          <LinkMultiSelect
            v-model="macroData.teams"
            doctype="HD Team"
            :filters="teamFilters"
            :disabled="readonly"
            @update:model-value="$emit('validate', 'teams')"
          />
          <span class="text-xs text-ink-gray-5">
            {{ __("Restrict visibility to these teams") }}
          </span>
          <ErrorMessage class="text-p-sm" :message="errors.teams" />
        </div>
      </div>

      <div
        class="pt-4 -mx-4 px-4 border-t border-outline-gray-1 flex flex-col gap-5"
      >
        <div class="flex flex-col sm:flex-row sm:items-center gap-3 sm:gap-4">
          <FormControl
            v-model="macroData.has_response"
            :label="__('Has Response')"
            type="checkbox"
            :disabled="readonly"
          />
          <TabButtons
            v-if="macroData.has_response"
            v-model="macroData.response_type"
            class="w-full sm:w-auto max-sm:[&>div>div]:flex-1 max-sm:[&_button]:w-full"
            :buttons="[
              { label: __('Communication'), value: 'Communication' },
              { label: __('Comment'), value: 'Comment' },
            ]"
            :disabled="readonly"
          />
        </div>
        <div v-if="macroData.has_response" class="flex flex-col gap-1">
          <span class="text-xs text-ink-gray-4">
            {{
              macroData.response_type === "Comment"
                ? __("Comment")
                : __("Communication")
            }}
            <span class="text-ink-red-6">*</span>
          </span>
          <TextEditor
            editor-class="!prose-sm max-w-full bg-surface-gray-2 overflow-auto min-h-80 max-h-80 py-3 px-4"
            :content="macroData.response"
            :starterkit-options="{ heading: { levels: [2, 3, 4, 5, 6] } }"
            :placeholder="__('Response body — type {{ to insert variables')"
            :bubble-menu="false"
            :extensions="[jinjaExtension]"
            :editable="!readonly"
            :upload-args="{ private: false }"
            class="border border-outline-gray-2 rounded-md"
            @change="(val: string) => $emit('response-change', val)"
          >
            <template v-if="!readonly" #bottom>
              <TextEditorFixedMenu
                class="overflow-x-auto w-full"
                :buttons="textEditorMenuButtons"
              />
            </template>
          </TextEditor>
          <!-- Only the edit page passes attachments; the create dialog has none. -->
          <template v-if="attachments !== undefined">
            <div v-if="attachments.length" class="flex flex-wrap gap-2 mt-2">
              <AttachmentItem
                v-for="attachment in attachments"
                :key="attachment.name"
                :label="attachment.file_name"
                :url="attachment.file_url"
              >
                <template v-if="!readonly" #suffix>
                  <FeatherIcon
                    class="h-3.5 cursor-pointer"
                    name="x"
                    @click.stop="$emit('remove-attachment', attachment)"
                  />
                </template>
              </AttachmentItem>
            </div>
            <div
              v-if="macroData.name && !readonly"
              class="mt-2 flex items-center gap-3"
            >
              <FileUploader
                :upload-args="{
                  doctype: 'HDX Macro',
                  docname: macroData.name,
                  private: true,
                }"
                :file-types="[
                  '.pdf',
                  '.doc',
                  '.docx',
                  '.xls',
                  '.xlsx',
                  '.csv',
                  '.txt',
                  '.png',
                  '.jpg',
                  '.jpeg',
                  '.gif',
                  '.webp',
                  '.svg',
                  '.zip',
                  '.gz',
                ]"
                @success="(file: any) => $emit('add-attachment', file)"
              >
                <template #default="{ openFileSelector, uploading }">
                  <Button
                    variant="subtle"
                    size="sm"
                    :label="__('Attach File')"
                    :loading="uploading"
                    @click="openFileSelector()"
                  >
                    <template #prefix>
                      <FeatherIcon name="paperclip" class="h-3.5 w-3.5" />
                    </template>
                  </Button>
                </template>
              </FileUploader>
              <span class="text-xs text-ink-gray-4">{{
                __("Attachments are saved immediately")
              }}</span>
            </div>
            <p
              v-else-if="macroData.name === '' && !readonly"
              class="mt-2 text-xs text-ink-gray-4"
            >
              {{ __("Save the macro first to attach files.") }}
            </p>
          </template>
          <ErrorMessage class="text-p-sm" :message="errors.response" />
        </div>
      </div>

      <div
        ref="actionsCardRef"
        class="pt-4 -mx-4 px-4 border-t border-outline-gray-1 flex flex-col gap-3"
      >
        <button
          type="button"
          class="w-full flex items-center justify-between gap-2 text-left hover:opacity-80 transition-opacity"
          @click="actionsOpen = !actionsOpen"
        >
          <span class="text-xs text-ink-gray-4">
            {{ __("Field Actions") }}
            <span v-if="macroData.actions.length" class="text-ink-gray-4">
              ({{ macroData.actions.length }})
            </span>
          </span>
          <FeatherIcon
            name="chevron-down"
            class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
            :class="{ 'rotate-180': actionsOpen }"
          />
        </button>

        <div v-show="actionsOpen" class="flex flex-col gap-3">
          <div
            v-if="macroData.actions.length === 0 && !readonly"
            class="flex p-4 items-center cursor-pointer justify-center gap-2 text-sm border border-dashed border-outline-gray-2 text-ink-gray-4 rounded-md hover:bg-surface-gray-1 transition"
            @click="$emit('add-action')"
          >
            <FeatherIcon name="plus" class="h-4 w-4" />
            {{ __("Add an action") }}
          </div>

          <div
            v-else-if="macroData.actions.length === 0 && readonly"
            class="flex p-4 items-center justify-center gap-2 text-sm border border-dashed border-outline-gray-1 text-ink-gray-4 rounded-md"
          >
            {{ __("No field actions") }}
          </div>

          <div
            v-for="(action, idx) in macroData.actions"
            :key="idx"
            class="macro-action-row flex flex-col gap-3 border border-outline-gray-1 rounded-lg p-4"
          >
            <div class="overflow-x-auto">
              <div class="flex items-end gap-2 min-w-[400px]">
                <div class="grid grid-cols-2 gap-3 flex-1">
                  <div
                    class="flex flex-col gap-1 min-w-[160px] overflow-hidden"
                  >
                    <label class="text-xs font-medium text-ink-gray-5">{{
                      __("Field")
                    }}</label>
                    <Autocomplete
                      :options="ticketFieldOptions"
                      :value="getFieldOption(action.field)"
                      size="sm"
                      :placeholder="__('Select field')"
                      :disabled="readonly"
                      @change="
                        (val: any) => $emit('action-field-change', action, val)
                      "
                    />
                  </div>
                  <div
                    :key="action.field"
                    class="flex flex-col gap-1 min-w-[160px] overflow-hidden"
                  >
                    <label class="text-xs font-medium text-ink-gray-5">{{
                      __("Value")
                    }}</label>
                    <TagMultiSelect
                      v-if="isTagsAction(action.field)"
                      v-model="action.value"
                      :disabled="readonly"
                    />
                    <PersonAutocomplete
                      v-else-if="isAssigneeAction(action.field)"
                      :value="action.value"
                      :options="agentOptions"
                      size="sm"
                      :placeholder="__('Select assignee')"
                      :disabled="readonly"
                      @change="
                        (opt: { value: string } | null) =>
                          (action.value = opt?.value || '')
                      "
                    />
                    <Link
                      v-else-if="isFollowerAction(action.field)"
                      doctype="HD Agent"
                      :value="action.value"
                      :placeholder="__('Select agent')"
                      :disabled="readonly"
                      hide-clear-button
                      hide-me
                      show-description
                      @change="(val: string) => (action.value = val || '')"
                    />
                    <Autocomplete
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Select'
                      "
                      :options="getSelectOptions(action.field)"
                      :value="getSelectOption(action.field, action.value)"
                      size="sm"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                      @change="(val: any) => (action.value = val?.value || '')"
                    />
                    <Autocomplete
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Check'
                      "
                      :options="checkOptions"
                      :value="getCheckOption(action.value)"
                      size="sm"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                      @change="
                        (val: any) =>
                          (action.value = normalizeCheckValue(val?.value))
                      "
                    />
                    <Link
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Link'
                      "
                      :doctype="getFieldMeta(action.field)?.options"
                      :value="action.value"
                      :placeholder="__('Select')"
                      :disabled="readonly"
                      hide-clear-button
                      hide-me
                      @change="(val: string) => (action.value = val || '')"
                    />
                    <DatePicker
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Date'
                      "
                      v-model="action.value"
                      :format="dateFormat"
                      :placeholder="__('Select date')"
                      :disabled="readonly"
                    />
                    <DateTimePicker
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Datetime'
                      "
                      v-model="action.value"
                      :format="dateTimeFormat"
                      :placeholder="__('Select date and time')"
                      :disabled="readonly"
                    />
                    <TimePicker
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Time'
                      "
                      v-model="action.value"
                      :placeholder="__('Select time')"
                      :disabled="readonly"
                    />
                    <FormControl
                      v-else-if="isNumericField(action.field)"
                      v-model="action.value"
                      type="number"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                    />
                    <FormControl
                      v-else-if="isLongTextField(action.field)"
                      v-model="action.value"
                      type="textarea"
                      :rows="2"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                    />
                    <FormControl
                      v-else
                      v-model="action.value"
                      type="text"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                    />
                    <ErrorMessage
                      v-if="
                        action.field === 'raised_by' &&
                        action.value &&
                        !isValidEmail(action.value)
                      "
                      class="text-p-sm"
                      :message="__('Must be a valid email address')"
                    />
                  </div>
                </div>
                <Button
                  v-if="!readonly"
                  variant="ghost"
                  icon="trash-2"
                  size="sm"
                  theme="red"
                  @click="$emit('remove-action', idx)"
                />
              </div>
            </div>
          </div>

          <div
            v-if="macroData.actions.length > 0 && !readonly"
            class="flex items-center gap-2"
          >
            <Button
              icon-left="plus"
              :label="__('Add action')"
              size="sm"
              @click="$emit('add-action')"
            />
          </div>
        </div>

        <!-- Outside the collapsible body so the error shows while collapsed. -->
        <ErrorMessage class="text-p-sm" :message="errors.actions" />
      </div>
    </div>
  </div>

  <!-- Suggestions for {{ variables typed in the response editor. -->
  <JinjaDropdown
    :active="jinjaState.active"
    :items="jinjaState.items"
    :selected-index="jinjaState.selectedIndex"
    :anchor-rect="jinjaState.cursorRect"
    @select="jinjaInsertVariable"
    @hover="(i: number) => (jinjaState.selectedIndex = i)"
  />
</template>

<script setup lang="ts">
import { AttachmentItem, Autocomplete } from "@/components";
import Link from "@/components/frappe-ui/Link.vue";
import PersonAutocomplete from "@/components/PersonAutocomplete.vue";
import TagMultiSelect from "@/components/trigger/TagMultiSelect.vue";
import LinkMultiSelect from "@/components/frappe-ui/LinkMultiSelect.vue";
import { useJinjaVariables } from "@/composables/useJinjaVariables";
import { createJinjaSuggestion } from "@/components/trigger/JinjaSuggestion";
import JinjaDropdown from "@/components/jinja-variables/JinjaDropdown.vue";
import {
  Button,
  DatePicker,
  DateTimePicker,
  ErrorMessage,
  FeatherIcon,
  FileUploader,
  FormControl,
  Switch,
  TabButtons,
  TextEditor,
  TextEditorFixedMenu,
  TimePicker,
} from "frappe-ui";
import { computed, nextTick, ref, watch } from "vue";
import { __ } from "@/translation";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { canOfferMacroScope, macroTeamFilter } from "./macroPermissions";
import UserIcon from "~icons/lucide/user";
import UsersIcon from "~icons/lucide/users";
import GlobeIcon from "~icons/lucide/globe";

interface MacroAction {
  field: string;
  value: string;
}

interface FieldOption {
  label: string;
  value: string;
  description?: string;
}

interface TicketDocField {
  fieldname: string;
  label?: string;
  fieldtype?: string;
  options?: string | null;
}

const props = defineProps<{
  macroData: {
    title: string;
    description: string;
    available_for: string;
    enabled: boolean | number;
    teams: string[];
    actions: MacroAction[];
    has_response: boolean | number;
    response_type: string;
    response: string;
    name?: string;
  };
  errors: {
    title: string;
    teams: string;
    response: string;
    actions: string;
  };
  agentOptions: FieldOption[];
  ticketFieldOptions: FieldOption[];
  ticketFieldMeta: Record<string, TicketDocField>;
  readonly?: boolean;
  attachments?: { name: string; file_name: string; file_url: string }[];
  textEditorMenuButtons: string[][];
}>();

defineEmits<{
  validate: [key: string];
  "add-action": [];
  "remove-action": [idx: number];
  "action-field-change": [action: MacroAction, value: FieldOption | null];
  "response-change": [val: string];
  "add-attachment": [
    file: { name: string; file_name: string; file_url: string },
  ];
  "remove-attachment": [
    file: { name: string; file_name: string; file_url: string },
  ];
}>();

const { filterVars } = useJinjaVariables();
const {
  extension: jinjaExtension,
  state: jinjaState,
  insertVariable: jinjaInsertVariable,
} = createJinjaSuggestion(filterVars);

const actionsCardRef = ref<HTMLElement | null>(null);

// Field Actions starts collapsed; open it when it has an error to show.
const actionsOpen = ref(false);

watch(
  () => props.errors.actions,
  (message) => {
    if (message) actionsOpen.value = true;
  },
);

defineExpose({ scrollToLastAction });

const { perms } = useHdxPermissions();

const allScopeOptions = [
  { label: __("Personal"), value: "Personal", icon: UserIcon },
  { label: __("Team"), value: "Team", icon: UsersIcon },
  { label: __("Global"), value: "Global", icon: GlobeIcon },
];

const scopeDropdownOptions = computed(() => {
  const roles = perms.roles || [];
  return allScopeOptions.filter(
    (option) =>
      // The stored scope stays selectable even if the user may no longer pick it.
      option.value === props.macroData.available_for ||
      canOfferMacroScope(option.value, roles),
  );
});

const teamFilters = computed(() => macroTeamFilter(perms.roles || []));

const TAGS_ACTIONS = new Set(["_add_tags", "_remove_tags", "_set_tags"]);
const ASSIGNEE_ACTIONS = new Set(["_assignee"]);
const FOLLOWER_ACTIONS = new Set(["_add_follower"]);

const isTagsAction = (fieldname: string) => TAGS_ACTIONS.has(fieldname);
const isAssigneeAction = (fieldname: string) => ASSIGNEE_ACTIONS.has(fieldname);
const isFollowerAction = (fieldname: string) => FOLLOWER_ACTIONS.has(fieldname);

const isValidEmail = (value: string) =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);

async function scrollToLastAction() {
  actionsOpen.value = true;
  await nextTick();
  const rows = actionsCardRef.value?.querySelectorAll(".macro-action-row");
  const lastRow = rows?.[rows.length - 1] as HTMLElement | undefined;
  lastRow?.scrollIntoView({ behavior: "smooth", block: "end" });
}

const getFieldOption = (fieldname: string) => {
  return props.ticketFieldOptions.find((f) => f.value === fieldname) || null;
};

const getFieldMeta = (fieldname: string) => {
  return props.ticketFieldMeta[fieldname] || null;
};

const getSelectOptions = (fieldname: string) => {
  const meta = getFieldMeta(fieldname);
  if (!meta?.options) return [];
  return (meta.options as string)
    .split("\n")
    .map((option: string) => ({ label: option, value: option }));
};

const getSelectOption = (fieldname: string, value: string) => {
  return (
    getSelectOptions(fieldname).find((option) => option.value === value) || null
  );
};

const dateFormat =
  (window as unknown as Record<string, string>).date_format?.toUpperCase?.() ||
  "YYYY-MM-DD";
const dateTimeFormat = `${dateFormat} ${
  (window as unknown as Record<string, string>).time_format || "HH:mm:ss"
}`;

const checkOptions = [
  { label: __("Yes"), value: "1" },
  { label: __("No"), value: "0" },
];

const normalizeCheckValue = (value: unknown) => {
  if (value === 1 || value === "1" || value === true || value === "Yes")
    return "1";
  if (value === 0 || value === "0" || value === false || value === "No")
    return "0";
  return "";
};

const getCheckOption = (value: string) => {
  const normalized = normalizeCheckValue(value);
  return checkOptions.find((option) => option.value === normalized) || null;
};

const LONG_TEXT_FIELDTYPES = new Set([
  "Long Text",
  "Small Text",
  "Text",
  "Text Editor",
]);
const NUMERIC_FIELDTYPES = new Set(["Int", "Float", "Currency", "Percent"]);

const isLongTextField = (fieldname: string) => {
  return LONG_TEXT_FIELDTYPES.has(getFieldMeta(fieldname)?.fieldtype);
};

const isNumericField = (fieldname: string) => {
  return NUMERIC_FIELDTYPES.has(getFieldMeta(fieldname)?.fieldtype);
};
</script>
