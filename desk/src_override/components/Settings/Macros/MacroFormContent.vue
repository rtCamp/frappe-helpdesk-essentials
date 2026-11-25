<!-- New file (no stock equivalent): macro form body shared by the create dialog and the edit page. -->
<template>
  <div
    v-if="readonly"
    class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-6"
  >
    {{ __("You do not have permission to edit this macro.") }}
  </div>
  <!-- The card scrolls internally so added actions never grow the page or dialog. -->
  <div
    class="border border-outline-gray-1 rounded-6 bg-surface-base flex flex-col flex-1 min-h-0 overflow-hidden"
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
              maxlength="140"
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
            :options="[
              {
                label: __('Communication'),
                value: 'Communication',
                disabled: readonly,
              },
              { label: __('Comment'), value: 'Comment', disabled: readonly },
            ]"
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
          <TemplateEditor
            v-model="macroData.response"
            :placeholder="__('Response body — type {{ to insert variables')"
            :editable="!readonly"
            editor-class="min-h-80 max-h-80 overflow-auto py-3 px-4 bg-surface-gray-2"
            class="border border-outline-gray-2 rounded-5"
            @update:model-value="$emit('validate', 'response')"
          />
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
                  <LucideX
                    class="h-3.5 cursor-pointer"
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
                doctype="HDX Macro"
                :docname="macroData.name"
                :private="true"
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
                      <LucidePaperclip class="h-3.5 w-3.5" />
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
          <LucideChevronDown
            class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
            :class="{ 'rotate-180': actionsOpen }"
          />
        </button>

        <div v-show="actionsOpen" class="flex flex-col gap-3">
          <div
            v-if="macroData.actions.length === 0 && !readonly"
            class="flex p-4 items-center cursor-pointer justify-center gap-2 text-sm border border-dashed border-outline-gray-2 text-ink-gray-4 rounded-5 hover:bg-surface-gray-1 transition"
            @click="addAction"
          >
            <LucidePlus class="h-4 w-4" />
            {{ __("Add an action") }}
          </div>

          <div
            v-else-if="macroData.actions.length === 0 && readonly"
            class="flex p-4 items-center justify-center gap-2 text-sm border border-dashed border-outline-gray-1 text-ink-gray-4 rounded-5"
          >
            {{ __("No field actions") }}
          </div>

          <div
            v-for="(action, idx) in macroData.actions"
            :key="idx"
            class="macro-action-row flex flex-col gap-3 border border-outline-gray-1 rounded-6 p-4"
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
                    <Combobox
                      class="w-full"
                      trigger="button"
                      :options="ticketFieldOptions"
                      :model-value="getFieldOption(action.field)?.value ?? null"
                      size="sm"
                      :placeholder="__('Select field')"
                      :disabled="readonly"
                      @update:selected-option="
                        (val: any) => onActionFieldChange(action, val)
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
                      v-else-if="
                        isAssigneeAction(action.field) ||
                        isFollowerAction(action.field)
                      "
                      :value="action.value"
                      :options="agentOptions"
                      size="sm"
                      :placeholder="
                        isAssigneeAction(action.field)
                          ? __('Select assignee')
                          : __('Select agent')
                      "
                      :disabled="readonly"
                      @change="
                        (opt: { value: string } | null) =>
                          (action.value = opt?.value || '')
                      "
                    />
                    <Combobox
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Select'
                      "
                      class="w-full"
                      trigger="button"
                      :options="getSelectOptions(action.field)"
                      :model-value="
                        getSelectOption(action.field, action.value)?.value ??
                        null
                      "
                      size="sm"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                      @update:selected-option="
                        (val: any) => (action.value = val?.value || '')
                      "
                    />
                    <Combobox
                      v-else-if="
                        getFieldMeta(action.field)?.fieldtype === 'Check'
                      "
                      class="w-full"
                      trigger="button"
                      :options="checkOptions"
                      :model-value="getCheckOption(action.value)?.value ?? null"
                      size="sm"
                      :placeholder="__('Value')"
                      :disabled="readonly"
                      @update:selected-option="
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
                  icon="lucide-trash-2"
                  size="sm"
                  theme="red"
                  @click="macroData.actions.splice(idx, 1)"
                />
              </div>
            </div>
          </div>

          <div
            v-if="macroData.actions.length > 0 && !readonly"
            class="flex items-center gap-2"
          >
            <Button
              icon-left="lucide-plus"
              :label="__('Add action')"
              size="sm"
              @click="addAction"
            />
          </div>
        </div>

        <!-- Outside the collapsible body so the error shows while collapsed. -->
        <ErrorMessage class="text-p-sm" :message="errors.actions" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { AttachmentItem } from "@/components";
import Link from "@/components/frappe-ui/Link.vue";
import PersonAutocomplete from "@/components/PersonAutocomplete.vue";
import TemplateEditor from "@/components/rules/TemplateEditor.vue";
import TagMultiSelect from "@/components/trigger/TagMultiSelect.vue";
import LinkMultiSelect from "@/components/frappe-ui/LinkMultiSelect.vue";
import { usePersonOptions } from "@/composables/usePersonOptions";
import {
  Button,
  Combobox,
  DatePicker,
  DateTimePicker,
  ErrorMessage,
  FileUploader,
  FormControl,
  Switch,
  TabButtons,
  TimePicker,
} from "frappe-ui";
import { computed, nextTick, ref, watch } from "vue";
import { __ } from "@/translation";
import { getDateFormat, getTimeFormat } from "@/utils";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import {
  isMacroAdmin,
  MACRO_SCOPE_ICONS,
  useMacroActionFields,
  type MacroAction,
  type MacroForm,
} from "./useMacroForm";
import LucideChevronDown from "~icons/lucide/chevron-down";
import LucidePaperclip from "~icons/lucide/paperclip";
import LucidePlus from "~icons/lucide/plus";
import LucideX from "~icons/lucide/x";

type Attachment = { name: string; file_name: string; file_url: string };

const props = defineProps<{
  macroData: MacroForm;
  errors: Record<"title" | "teams" | "response" | "actions", string>;
  readonly?: boolean;
  /** The edit page's attachments; the create dialog has none. */
  attachments?: Attachment[];
}>();

const emit = defineEmits<{
  validate: [key: "title" | "teams" | "response" | "actions"];
  "add-attachment": [file: Attachment];
  "remove-attachment": [file: Attachment];
}>();

const { options: ticketFieldOptions, meta: ticketFieldMeta } =
  useMacroActionFields();
const { agentOptions } = usePersonOptions();

const actionsCardRef = ref<HTMLElement | null>(null);

// Field Actions starts collapsed; open it when it has an error to show.
const actionsOpen = ref(false);

watch(
  () => props.errors.actions,
  (message) => {
    if (message) actionsOpen.value = true;
  }
);

const { perms } = useHdxPermissions();
const isAdmin = computed(() => isMacroAdmin(perms.roles || []));

const scopeDropdownOptions = computed(() =>
  [
    { label: __("Personal"), value: "Personal" },
    { label: __("Team"), value: "Team" },
    { label: __("Global"), value: "Global" },
  ]
    .map((option) => ({ ...option, icon: MACRO_SCOPE_ICONS[option.value] }))
    .filter(
      (option) =>
        // Shared scopes are for managers; the stored scope always stays listed.
        isAdmin.value ||
        option.value === "Personal" ||
        option.value === props.macroData.available_for
    )
);

// Teams are offered to managers only.
const teamFilters = computed(() =>
  isAdmin.value ? undefined : { name: ["in", []] }
);

const isTagsAction = (fieldname: string) =>
  ["_add_tags", "_remove_tags", "_set_tags"].includes(fieldname);
const isAssigneeAction = (fieldname: string) => fieldname === "_assignee";
const isFollowerAction = (fieldname: string) => fieldname === "_add_follower";

const isValidEmail = (value: string) =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);

async function addAction() {
  props.macroData.actions.push({ field: "", value: "" });
  actionsOpen.value = true;
  await nextTick();
  const rows = actionsCardRef.value?.querySelectorAll(".macro-action-row");
  rows?.[rows.length - 1]?.scrollIntoView({ behavior: "smooth", block: "end" });
}

function onActionFieldChange(
  action: MacroAction,
  option: { value?: string } | null
) {
  const field = option?.value || "";
  if (action.field !== field) action.value = "";
  action.field = field;
  emit("validate", "actions");
}

const getFieldOption = (fieldname: string) =>
  ticketFieldOptions.value.find((f) => f.value === fieldname) || null;

const getFieldMeta = (fieldname: string) =>
  ticketFieldMeta.value[fieldname] || null;

const getSelectOptions = (fieldname: string) => {
  const meta = getFieldMeta(fieldname);
  if (!meta?.options) return [];
  return meta.options
    .split("\n")
    .map((option: string) => ({ label: option, value: option }));
};

const getSelectOption = (fieldname: string, value: string) => {
  return (
    getSelectOptions(fieldname).find((option) => option.value === value) || null
  );
};

const dateFormat = getDateFormat();
const dateTimeFormat = `${getDateFormat()} ${getTimeFormat()}`;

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
  return LONG_TEXT_FIELDTYPES.has(getFieldMeta(fieldname)?.fieldtype || "");
};

const isNumericField = (fieldname: string) => {
  return NUMERIC_FIELDTYPES.has(getFieldMeta(fieldname)?.fieldtype || "");
};
</script>
