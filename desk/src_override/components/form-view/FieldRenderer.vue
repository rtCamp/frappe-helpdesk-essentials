<!-- New file (no stock equivalent): lays out FormView fields into sections and columns and tracks changed values. -->
<template>
  <div
    v-if="!filteredSections.length"
    class="flex items-center justify-center h-52 text-sm text-ink-gray-4"
  >
    {{ __("Nothing to show") }}
  </div>
  <!-- A div, not a form: child buttons without type="button" (Link trigger,
       TextEditor toolbar) would otherwise submit it. Submit goes through the
       exposed submitForm. -->
  <div
    v-else
    :class="fieldRendererClassName"
    class="flex flex-col gap-4 p-4 py-2"
  >
    <div
      v-for="(section, sectionIndex) in filteredSections"
      :key="sectionIndex"
    >
      <template v-if="section.title">
        <details :open="!section.collapsible" class="group">
          <summary
            class="flex cursor-pointer items-center gap-2 py-3 text-sm font-semibold tracking-wide text-ink-gray-7 select-none"
            :class="className"
          >
            <FeatherIcon
              name="chevron-right"
              class="h-4 w-4 text-ink-gray-4 transition-transform group-open:rotate-90"
            />
            {{ section.title }}
          </summary>
          <div :class="className">
            <div
              class="flex flex-col lg:grid gap-4"
              :style="{
                gridTemplateColumns: `repeat(${section.columns.length}, minmax(0, 1fr))`,
              }"
            >
              <div
                v-for="(column, columnIndex) in section.columns"
                :key="columnIndex"
                class="space-y-2 overflow-hidden"
              >
                <template v-for="field in column" :key="field.fieldname">
                  <TableMultiSelect
                    v-if="field.fieldtype === 'Table MultiSelect'"
                    :field="field"
                    :value="(formData[field.fieldname] as ChildRow[]) || []"
                    :is-read-only="readOnly"
                    :search-url="
                      String(fieldConfig?.[field.fieldname]?.searchUrl || '')
                    "
                    @update:model-value="
                      (val) => setFieldValue(field.fieldname, val)
                    "
                  />
                  <ChildTable
                    v-else-if="field.fieldtype === 'Table'"
                    :field="field"
                    :value="(formData[field.fieldname] as ChildRow[]) || []"
                    :is-read-only="readOnly"
                    :currency-symbol="currencySymbol"
                    @update:model-value="
                      (val) => setFieldValue(field.fieldname, val)
                    "
                  />
                  <RenderField
                    v-else
                    :field="resolveField(field)"
                    :model-value="formData[field.fieldname]"
                    :form-values="formData"
                    :read-only="readOnly"
                    :field-config="fieldConfig"
                    :dynamic-link-doctype="field.fieldtype === 'Dynamic Link' ? String(formData[field.options as string] || '') : ''"
                    @update:model-value="
                      (val) => setFieldValue(field.fieldname, val)
                    "
                  />
                </template>
              </div>
            </div>
          </div>
        </details>
      </template>

      <template v-else>
        <div :class="className">
          <div
            class="flex flex-col lg:grid gap-4"
            :style="{
              gridTemplateColumns: `repeat(${section.columns.length}, minmax(0, 1fr))`,
            }"
          >
            <div
              v-for="(column, columnIndex) in section.columns"
              :key="columnIndex"
              class="space-y-2 overflow-hidden"
            >
              <template v-for="field in column" :key="field.fieldname">
                <TableMultiSelect
                  v-if="field.fieldtype === 'Table MultiSelect'"
                  :field="field"
                  :value="(formData[field.fieldname] as ChildRow[]) || []"
                  :is-read-only="readOnly"
                  :search-url="
                    String(fieldConfig?.[field.fieldname]?.searchUrl || '')
                  "
                  @update:model-value="
                    (val) => setFieldValue(field.fieldname, val)
                  "
                />
                <ChildTable
                  v-else-if="field.fieldtype === 'Table'"
                  :field="field"
                  :value="(formData[field.fieldname] as ChildRow[]) || []"
                  :is-read-only="readOnly"
                  :currency-symbol="currencySymbol"
                  @update:model-value="
                    (val) => setFieldValue(field.fieldname, val)
                  "
                />
                <RenderField
                  v-else
                  :field="resolveField(field)"
                  :model-value="formData[field.fieldname]"
                  :form-values="formData"
                  :read-only="readOnly"
                  :field-config="fieldConfig"
                  :dynamic-link-doctype="field.fieldtype === 'Dynamic Link' ? String(formData[field.options as string] || '') : ''"
                  @update:model-value="
                    (val) => setFieldValue(field.fieldname, val)
                  "
                />
              </template>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { __ } from "@/translation";
import { FeatherIcon } from "frappe-ui";
import RenderField from "./RenderField.vue";
import ChildTable from "./ChildTable.vue";
import TableMultiSelect from "./TableMultiSelect.vue";
import { evaluateDependsOn, isEqual } from "./utils";
import type { Field, FieldConfigType, Section, ChildRow } from "./types";

const props = withDefaults(
  defineProps<{
    fields: Field[];
    tabs: Record<string, Field[]>;
    readOnly?: boolean;
    currencySymbol?: string;
    fieldConfig?: FieldConfigType;
    className?: string;
    fieldRendererClassName?: string;
  }>(),
  {
    readOnly: false,
    currencySymbol: "",
    fieldConfig: () => ({}),
    className: "",
    fieldRendererClassName: "",
  }
);

const emit = defineEmits<{
  (e: "change", values: Record<string, unknown> | null): void;
  (e: "submit", values: Record<string, unknown>): void;
}>();

const formData = ref<Record<string, unknown>>({});

// Baseline values from every tab, so changes are diffed across the whole doc.
const baseline = computed(() => {
  const result: Record<string, unknown> = {};
  for (const fields of Object.values(props.tabs)) {
    for (const field of fields) {
      const value = field.value;
      result[field.fieldname] = Array.isArray(value) ? value : value ?? "";
    }
  }
  return result;
});

watch(
  baseline,
  (values) => {
    formData.value = { ...values };
  },
  { immediate: true }
);

const setFieldValue = (fieldname: string, value: unknown) => {
  formData.value = { ...formData.value, [fieldname]: value };
  emitChange();
};

const changedValues = () => {
  const diff: Record<string, unknown> = {};
  for (const key of Object.keys(formData.value)) {
    if (!isEqual(formData.value[key], baseline.value[key])) {
      diff[key] = formData.value[key];
    }
  }
  return diff;
};

const emitChange = () => {
  const diff = changedValues();
  emit("change", Object.keys(diff).length > 0 ? diff : null);
};

const handleSubmit = () => {
  if (props.readOnly) return;
  emit("submit", changedValues());
};

defineExpose({
  submitForm: () => handleSubmit(),
  resetForm: () => {
    formData.value = { ...baseline.value };
    emit("change", null);
  },
});

// A link filter value of "eval:doc.<field>" takes that field's current value;
// the filter is dropped while the field is empty.
const resolveField = (field: Field): Field => {
  if (!field.link_filters?.length) return field;
  const resolved = field.link_filters
    .map(
      ([column, operator, value]):
        | [string, string, string | number | string[]]
        | null => {
        if (typeof value === "string" && value.startsWith("eval:doc.")) {
          const sourceValue = formData.value[value.slice(9)];
          if (!sourceValue) return null;
          return [column, operator, sourceValue as string];
        }
        return [column, operator, value];
      }
    )
    .filter(
      (filter): filter is [string, string, string | number | string[]] =>
        filter !== null
    );
  return { ...field, link_filters: resolved };
};

const evaluationContext = computed<Record<string, unknown>>(() =>
  Object.keys(formData.value).length > 0 ? formData.value : baseline.value
);

const filteredSections = computed(() => {
  const sections: Section[] = [];
  let currentSection: Section = { title: "", columns: [[]] };
  let colIndex = 0;
  let sectionVisible = true;

  for (const field of props.fields) {
    if (field.fieldtype === "Section Break") {
      if (currentSection.columns.some((col) => col.length > 0)) {
        sections.push(currentSection);
      }
      currentSection = {
        title: field.label || "",
        collapsible: field.collapsible || 0,
        columns: [[]],
      };
      colIndex = 0;
      const hidden =
        props.fieldConfig?.[field.fieldname]?.hidden || field.hidden === 1;
      const dependsOnMet =
        !field.depends_on ||
        evaluateDependsOn(field.depends_on, evaluationContext.value);
      sectionVisible = !hidden && dependsOnMet;
      continue;
    }

    if (!sectionVisible) continue;
    if (props.fieldConfig?.[field.fieldname]?.hidden || field.hidden === 1)
      continue;
    if (
      field.depends_on &&
      !evaluateDependsOn(field.depends_on, evaluationContext.value)
    )
      continue;

    if (field.fieldtype === "Column Break") {
      colIndex++;
      if (!currentSection.columns[colIndex]) {
        currentSection.columns[colIndex] = [];
      }
    } else {
      if (!currentSection.columns[colIndex]) {
        currentSection.columns[colIndex] = [];
      }
      currentSection.columns[colIndex].push(field);
    }
  }

  if (currentSection.columns.some((col) => col.length > 0)) {
    sections.push(currentSection);
  }

  return sections
    .filter((section) => section.columns.some((col) => col.length > 0))
    .map((section) => ({
      ...section,
      columns: section.columns.filter((col) => col.length > 0),
    }));
});
</script>
