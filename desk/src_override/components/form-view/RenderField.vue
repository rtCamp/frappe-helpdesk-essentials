<!-- New file (no stock equivalent): renders one FormView field by fieldtype. -->
<template>
  <div
    v-if="field.label || field.fieldtype === 'Check'"
    class="space-y-1.5 py-1"
  >
    <template v-if="field.fieldtype !== 'Check'">
      <label class="block text-xs font-medium text-ink-gray-5">
        {{ field.label }}
        <span v-if="isRequired" class="text-ink-red-6"> *</span>
      </label>
      <!-- TextEditor takes content and emits change instead of v-model. -->
      <div
        v-if="field.fieldtype === 'Text Editor'"
        class="rounded-lg border border-outline-gray-1 overflow-hidden"
      >
        <TextEditor
          :content="(modelValue as string) || ''"
          :editable="!isReadOnly"
          :editor-class="[
            'prose-sm',
            'max-w-none',
            'min-h-[8rem]',
            'max-h-[24rem]',
            'overflow-y-auto',
            'p-3',
            'text-sm',
          ]"
          :upload-args="{ private: false }"
          @change="handleChange"
        >
          <template v-if="!isReadOnly" #top>
            <TextEditorFixedMenu :buttons="noMediaTextEditorMenuButtons" />
          </template>
        </TextEditor>
      </div>

      <div
        v-else-if="
          field.fieldtype === 'Attach' || field.fieldtype === 'Attach Image'
        "
      >
        <template v-if="isReadOnly">
          <div v-if="modelValue" class="flex items-center gap-2">
            <img
              :src="String(modelValue)"
              class="h-7 w-7 rounded object-cover border border-outline-gray-1 shrink-0"
              alt=""
            />
            <a
              :href="String(modelValue)"
              target="_blank"
              rel="noopener noreferrer"
              class="text-xs text-ink-blue-7 hover:underline truncate"
              >{{ String(modelValue).split("/").pop() }}</a
            >
          </div>
          <span v-else class="text-sm text-ink-gray-4">{{
            __("No file")
          }}</span>
        </template>
        <template v-else>
          <FileUploader
            :file-types="
              field.fieldtype === 'Attach Image' ? 'image/*' : undefined
            "
            :upload-args="uploadArgs"
            @success="(file: Record<string, string>) => { handleChange(file.file_url); toast.success(file.file_name + ' ' + __('uploaded')); }"
            @failure="() => toast.error(__('File upload failed'))"
          >
            <template #default="{ openFileSelector, uploading }">
              <div v-if="modelValue" class="flex items-center gap-2">
                <img
                  :src="String(modelValue)"
                  class="h-7 w-7 rounded object-cover border border-outline-gray-1 shrink-0"
                  alt=""
                />
                <span class="text-xs text-ink-gray-5 truncate max-w-[14rem]">
                  {{ String(modelValue).split("/").pop() }}
                </span>
                <Dropdown
                  class="ml-auto"
                  :options="[
                    {
                      icon: 'upload',
                      label: __('Change file'),
                      onClick: openFileSelector,
                    },
                    {
                      icon: 'trash-2',
                      label: __('Remove file'),
                      onClick: () => handleChange(null),
                    },
                  ]"
                >
                  <button
                    type="button"
                    class="rounded border border-outline-gray-2 bg-surface-base p-1 text-ink-gray-4 hover:bg-surface-gray-1"
                  >
                    <svg
                      class="h-3.5 w-3.5"
                      viewBox="0 0 16 16"
                      fill="currentColor"
                    >
                      <circle cx="8" cy="3" r="1.5" />
                      <circle cx="8" cy="8" r="1.5" />
                      <circle cx="8" cy="13" r="1.5" />
                    </svg>
                  </button>
                </Dropdown>
                <div v-if="uploading" class="ml-1 text-xs text-ink-gray-4">
                  {{ __("Uploading…") }}
                </div>
              </div>
              <div v-else class="flex items-center gap-3">
                <button
                  type="button"
                  class="flex items-center gap-1.5 rounded border border-outline-gray-2 bg-surface-base px-3 py-1.5 text-xs text-ink-gray-7 hover:bg-surface-gray-1 disabled:opacity-50 disabled:cursor-not-allowed"
                  :disabled="uploading"
                  @click="openFileSelector()"
                >
                  {{ uploading ? __("Uploading…") : __("Choose file") }}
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
      <p v-if="charLimit !== null" class="text-xs text-ink-gray-4 text-right">
        {{ String(modelValue ?? "").length }} / {{ field.maxChars }}
      </p>
      <!-- eslint-disable-next-line vue/no-v-html -- content is trusted Frappe field metadata -->
      <p
        v-if="computedDescription"
        class="text-xs text-ink-gray-4"
        v-html="computedDescription"
      />
    </template>

    <!-- Check fields show their label inline. -->
    <template v-else>
      <!-- The #label slot keeps the label at text-sm; the built-in one is
           text-base and would outsize the labels of sibling fields. -->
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
      <p
        v-if="computedDescription"
        class="text-xs text-ink-gray-4"
        v-html="computedDescription"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, markRaw, type Component } from "vue";
import {
  Checkbox,
  FormControl,
  DatePicker,
  DateTimePicker,
  TextEditor,
  TextEditorFixedMenu,
  FileUploader,
  Dropdown,
  toast,
} from "frappe-ui";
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
    fieldConfig?: FieldConfigType;
    dynamicLinkDoctype?: string;
  }>(),
  {
    readOnly: false,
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

// fieldConfig.readOnly, when set, wins over the form and field flags.
const isReadOnly = computed(() => {
  const configReadOnly = props.fieldConfig?.[props.field.fieldname]?.readOnly;
  if (typeof configReadOnly !== "undefined") return !!configReadOnly;
  return (
    props.readOnly ||
    props.field.read_only === 1 ||
    props.field.read_only === "1"
  );
});

const charLimit = computed(() =>
  props.field.maxChars &&
  (props.field.fieldtype === "Text" ||
    props.field.fieldtype === "Small Text" ||
    props.field.fieldtype === "Long Text")
    ? props.field.maxChars
    : null
);

const computedDescription = computed(() => {
  if (props.field.dynamicDescription) {
    return props.field
      .dynamicDescription(
        props.modelValue as string | number | null,
        props.formValues
      )
      ?.replace(/\n/g, "<br>");
  }
  return props.field.description || "";
});

const handleChange = (value: unknown) => {
  emit("update:modelValue", value);
};

const { doctype: formDoctype, docname: formDocname } = useFormView();

// Uploads attach to the form's document when there is one. Files are private
// unless the field sets make_attachment_public.
const uploadArgs = computed(() => {
  const makePublic = props.field?.make_attachment_public;
  const isPublic = makePublic === 1 || makePublic === "1";

  if (formDoctype.value && formDocname.value) {
    return {
      doctype: formDoctype.value,
      docname: formDocname.value,
      private: !isPublic,
    };
  }

  return { folder: "Home", private: !isPublic };
});

// Text Editor, Attach and Check are rendered directly in the template.
const fieldComponent = computed<Component>(() => {
  switch (props.field.fieldtype) {
    case "Date":
      return markRaw(DatePicker);
    case "Datetime":
      return markRaw(DateTimePicker);
    case "Link":
    case "Dynamic Link":
      return markRaw(Link);
    case "Color":
      return markRaw(ColorPicker);
    default:
      return markRaw(FormControl);
  }
});

const fieldProps = computed(() => {
  const fieldtype = props.field.fieldtype;
  const disabled = isReadOnly.value;

  switch (fieldtype) {
    case "Select":
      return {
        type: "select",
        options: (props.field.options || "")
          .split("\n")
          .map((option: string) => ({
            label: option.trim(),
            value: option.trim(),
          })),
        disabled,
      };
    case "Date":
      return { format: "YYYY-MM-DD", disabled };
    case "Datetime":
      return { format: "YYYY-MM-DD HH:mm", disabled };
    case "Link":
      return {
        doctype: props.field.options || "",
        query: props.field.query || undefined,
        disabled,
      };
    case "Dynamic Link":
      return { doctype: props.dynamicLinkDoctype || "", disabled };
    case "Text":
    case "Small Text":
    case "Long Text":
      return {
        type: "textarea",
        rows: fieldtype === "Small Text" ? 3 : 5,
        disabled,
        ...(props.field.maxChars ? { maxlength: props.field.maxChars } : {}),
      };
    case "Code":
    case "JSON":
    case "HTML Editor":
    case "HTML":
    case "Markdown Editor":
      return { type: "textarea", rows: 6, disabled };
    case "Int":
      return { type: "number", disabled };
    case "Float":
    case "Percent":
    case "Currency":
      return { type: "number", step: "any", disabled };
    case "Password":
      return { type: "password", disabled };
    case "Color":
      return { disabled };
    default:
      return { type: "text", disabled };
  }
});
</script>
