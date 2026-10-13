<!-- New file (no stock equivalent): meta-driven form: one field. -->
<template>
  <div v-if="field.label || field.fieldtype === 'Check'" class="space-y-1.5 py-1">
    <!-- Non-Check fields: label above input -->
    <template v-if="field.fieldtype !== 'Check'">
      <label class="block text-xs font-medium text-ink-gray-5">
        {{ field.label }}
        <span v-if="isRequired" class="text-ink-red-6"> *</span>
      </label>
      <!-- Text Editor uses content/change API instead of modelValue/update:modelValue -->
      <div v-if="field.fieldtype === 'Text Editor'" class="rounded-lg border border-outline-gray-1 overflow-hidden">
        <TextEditor
          :content="(modelValue as string) || ''"
          :editable="!isReadOnly"
          :editor-class="['prose-sm', 'max-w-none', 'min-h-[8rem]', 'max-h-[24rem]', 'overflow-y-auto', 'p-3', 'text-sm']"
          :upload-args="{ private: false }"
          @change="handleChange"
        >
          <template v-if="!isReadOnly" #top>
            <TextEditorFixedMenu :buttons="noMediaTextEditorMenuButtons" />
          </template>
        </TextEditor>
      </div>

      <!-- Attach / Attach Image -->
      <div v-else-if="field.fieldtype === 'Attach' || field.fieldtype === 'Attach Image'">
        <template v-if="isReadOnly">
          <div v-if="modelValue" class="flex items-center gap-2">
            <img
              v-if="field.fieldtype === 'Attach Image' || field.fieldtype === 'Attach'"
              :src="String(modelValue)"
              class="h-7 w-7 rounded object-cover border border-outline-gray-1 shrink-0"
              alt=""
            >
            <a
              :href="String(modelValue)"
              target="_blank"
              rel="noopener noreferrer"
              class="text-xs text-ink-blue-7 hover:underline truncate"
            >{{ String(modelValue).split('/').pop() }}</a>
          </div>
          <span v-else class="text-sm text-ink-gray-4">{{ __('No file') }}</span>
        </template>
        <template v-else>
          <FileUploader
            :file-types="field.fieldtype === 'Attach Image' ? 'image/*' : undefined"
            :upload-args="uploadArgs"
            @success="(f: Record<string, string>) => { handleChange(f.file_url); toast.success(f.file_name + ' ' + __('uploaded')); }"
            @failure="() => toast.error(__('File upload failed'))"
          >
            <template #default="{ openFileSelector, uploading }">
              <!-- File already attached: show preview + dropdown with Change / Remove -->
              <div v-if="modelValue" class="flex items-center gap-2">
                <img
                  v-if="field.fieldtype === 'Attach Image' || field.fieldtype === 'Attach'"
                  :src="String(modelValue)"
                  class="h-7 w-7 rounded object-cover border border-outline-gray-1 shrink-0"
                  alt=""
                >
                <span class="text-xs text-ink-gray-5 truncate max-w-[14rem]">
                  {{ String(modelValue).split('/').pop() }}
                </span>
                <Dropdown
                  class="ml-auto"
                  :options="[
                    { icon: 'upload', label: __('Change file'), onClick: openFileSelector },
                    { icon: 'trash-2', label: __('Remove file'), onClick: () => handleChange(null) },
                  ]"
                >
                  <button
                    type="button"
                    class="rounded border border-outline-gray-2 bg-surface-base p-1 text-ink-gray-4 hover:bg-surface-gray-1"
                  >
                    <svg class="h-3.5 w-3.5" viewBox="0 0 16 16" fill="currentColor">
                      <circle cx="8" cy="3" r="1.5" />
                      <circle cx="8" cy="8" r="1.5" />
                      <circle cx="8" cy="13" r="1.5" />
                    </svg>
                  </button>
                </Dropdown>
                <div
                  v-if="uploading"
                  class="ml-1 text-xs text-ink-gray-4"
                >
                  {{ __('Uploading…') }}
                </div>
              </div>
              <!-- No file: simple Choose file button -->
              <div v-else class="flex items-center gap-3">
                <button
                  type="button"
                  class="flex items-center gap-1.5 rounded border border-outline-gray-2 bg-surface-base px-3 py-1.5 text-xs text-ink-gray-7 hover:bg-surface-gray-1 disabled:opacity-50 disabled:cursor-not-allowed"
                  :disabled="uploading"
                  @click="openFileSelector()"
                >
                  {{ uploading ? __('Uploading…') : __('Choose file') }}
                </button>
              </div>
            </template>
          </FileUploader>
        </template>
      </div>

      <component
        :is="fieldComponent"
        v-else
        v-bind="fieldProps"
        :model-value="modelValue"
        @update:model-value="handleChange"
      />
      <p v-if="charCount !== null" class="text-xs text-ink-gray-4 text-right">
        {{ String(modelValue ?? '').length }} / {{ field.maxChars }}
      </p>
      <!-- eslint-disable-next-line vue/no-v-html -- content is trusted Frappe field metadata -->
      <p v-if="computedDescription" class="text-xs text-ink-gray-4" v-html="computedDescription" />
      <p v-if="error" class="text-xs text-ink-red-6">
        {{ error }}
      </p>
    </template>

    <!-- Check fields carry their label inline instead of above the control -->
    <template v-else>
      <!--
        frappe-ui's Checkbox rather than a hand-rolled input, so the box matches
        every other checkbox in the app (size, radius, hover/focus/disabled) in
        both themes. The #label slot only exists to keep the label at text-sm —
        the built-in one is text-base, which would outsize the text-xs labels
        the sibling fields render above their inputs.
      -->
      <Checkbox
        size="sm"
        :model-value="!!modelValue"
        :disabled="isReadOnly"
        :required="isRequired"
        @update:model-value="(checked: boolean) => handleChange(checked ? 1 : 0)"
      >
        <template #label="{ required }">
          <span class="text-sm cursor-pointer">
            {{ field.label }}
            <span v-if="required" class="text-ink-red-6"> *</span>
          </span>
        </template>
      </Checkbox>
      <!-- eslint-disable-next-line vue/no-v-html -- content is trusted Frappe field metadata -->
      <p v-if="computedDescription" class="text-xs text-ink-gray-4" v-html="computedDescription" />
      <p v-if="error" class="text-xs text-ink-red-6">
        {{ error }}
      </p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, markRaw, type Component } from "vue";
import { Checkbox, FormControl, DatePicker, DateTimePicker, TextEditor, TextEditorFixedMenu, FileUploader, Dropdown, toast } from "frappe-ui";
import Link from "@/components/frappe-ui/Link.vue";
import ColorPicker from "@/components/ColorPicker.vue";
import { noMediaTextEditorMenuButtons } from "@/utils/hdxConstants";
import { __ } from "@/translation";
import { useFormView } from "./useFormView";
import type { Field, FieldConfigType } from "./types";

const props = withDefaults(
  defineProps<{
    field: Field;
    modelValue: unknown;
    formValues: Record<string, unknown>;
    readOnly?: boolean;
    currencySymbol?: string;
    fieldConfig?: FieldConfigType;
    dynamicLinkDoctype?: string;
  }>(),
  {
    readOnly: false,
    currencySymbol: "",
    fieldConfig: () => ({}),
    dynamicLinkDoctype: "",
  }
);

const emit = defineEmits<{
  (e: "update:modelValue", value: unknown): void;
}>();

const isRequired = computed(
  () =>
    props.field.reqd === 1 ||
    props.field.reqd === "1" ||
    !!props.fieldConfig?.[props.field.fieldname]?.reqd
);

const isReadOnly = computed(() => {
  const configRO = props.fieldConfig?.[props.field.fieldname]?.readOnly;
  if (typeof configRO !== "undefined") return !!configRO;
  return (
    props.readOnly ||
    props.field.read_only === 1 ||
    props.field.read_only === "1"
  );
});

const charCount = computed(() =>
  props.field.maxChars &&
  (props.field.fieldtype === "Text" ||
    props.field.fieldtype === "Small Text" ||
    props.field.fieldtype === "Long Text")
    ? props.field.maxChars
    : null
);

const error = computed(() => {
  if (
    isRequired.value &&
    (props.modelValue === "" ||
      props.modelValue === null ||
      props.modelValue === undefined)
  ) {
    return null; // Don't show error unless form was submitted
  }
  return null;
});

const computedDescription = computed(() => {
  if (props.field.dynamicDescription) {
    return props.field
      .dynamicDescription(
        props.modelValue as string | number | null,
        props.formValues
      )
      ?.replace(/\n/g, "<br>");
  }
  return (props.field.description || "");
});

const handleChange = (val: unknown) => {
  emit("update:modelValue", val);
};

// Inject doc context so FileUploader can attach files to the correct document
const { doctype: ctxDoctype, docname: ctxDocname } = useFormView();

/** upload-args for FileUploader: attach to the document when doctype+docname are set
 * Determine privacy from the field's `make_attachment_public` flag (default: private).
 */
const uploadArgs = computed(() => {
  // props.field is the current Field metadata; some Doctypes (eg. HDX Settings)
  // mark attachment fields with `make_attachment_public: 1` or `"1"`. Use that to decide
  // whether the uploaded file should be public (true) or private (false).
  const mapVal = props.field?.make_attachment_public;
  const isPublic = mapVal === 1 || mapVal === "1";

  if (ctxDoctype.value && ctxDocname.value) {
    return { doctype: ctxDoctype.value, docname: ctxDocname.value, private: !isPublic };
  }

  return { folder: "Home", private: !isPublic };
});

/** Map fieldtype → component + props */
const fieldComponent = computed<Component>(() => {
  switch (props.field.fieldtype) {
    case "Select":
      return markRaw(FormControl);
    case "Date":
      return markRaw(DatePicker);
    case "Datetime":
      return markRaw(DateTimePicker);
    case "Link":
    case "Dynamic Link":
      return markRaw(Link);
    case "Text":
    case "Small Text":
    case "Long Text":
      return markRaw(FormControl);
    case "Code":
    case "JSON":
      return markRaw(FormControl);
    case "Text Editor":
      // Handled directly in template via <TextEditor> (content/change API)
      return markRaw({ render: () => null });
    case "Attach":
    case "Attach Image":
      // Handled directly in template via <FileUploader> (independent of form)
      return markRaw({ render: () => null });
    case "HTML Editor":
    case "HTML":
    case "Markdown Editor":
      return markRaw(FormControl);
    case "Int":
    case "Float":
    case "Percent":
    case "Currency":
      return markRaw(FormControl);
    case "Password":
      return markRaw(FormControl);
    case "Color":
      return markRaw(ColorPicker);
    case "Check":
      // Handled inline in template
      return markRaw({ render: () => null });
    default:
      return markRaw(FormControl);
  }
});

const fieldProps = computed(() => {
  const ft = props.field.fieldtype;
  const disabled = isReadOnly.value;

  switch (ft) {
    case "Select":
      return {
        type: "select",
        options: (props.field.options || "")
          .split("\n")
          .map((o: string) => ({ label: o.trim(), value: o.trim() })),
        disabled,
      };
    case "Date":
      return {
        format: "YYYY-MM-DD",
        disabled,
      };
    case "Datetime":
      return {
        format: "YYYY-MM-DD HH:mm",
        disabled,
      };
    case "Link":
      return {
        doctype: props.field.options || "",
        query: props.field.query || undefined,
        disabled,
      };
    case "Dynamic Link":
      return {
        doctype: props.dynamicLinkDoctype || "",
        disabled,
      };
    case "Text":
    case "Small Text":
    case "Long Text":
      return {
        type: "textarea",
        rows: ft === "Small Text" ? 3 : 5,
        disabled,
        ...(props.field.maxChars ? { maxlength: props.field.maxChars } : {}),
      };
    case "Code":
    case "JSON":
      return {
        type: "textarea",
        rows: 6,
        disabled,
      };
    case "Text Editor":
      return {};
    case "Attach":
    case "Attach Image":
      return {};
    case "HTML Editor":
    case "HTML":
    case "Markdown Editor":
      return {
        type: "textarea",
        rows: 6,
        disabled,
      };
    case "Int":
      return {
        type: "number",
        disabled,
      };
    case "Float":
    case "Percent":
      return {
        type: "number",
        step: "any",
        disabled,
      };
    case "Currency":
      return {
        type: "number",
        step: "any",
        disabled,
      };
    case "Password":
      return {
        type: "password",
        disabled,
      };
    case "Color":
      return { disabled };
    case "Check":
      return {};
    default:
      return {
        type: "text",
        disabled,
      };
  }
});
</script>
