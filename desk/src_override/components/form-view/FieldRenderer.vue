<!-- New file (no stock equivalent): meta-driven form: field layout. -->
<template>
  <div v-if="!filteredSections.length" class="flex items-center justify-center h-52 text-sm text-ink-gray-4">
    {{ __("Nothing to show") }}
  </div>
  <!-- Note: Using div instead of form to prevent buttons inside child components
       (e.g. Link dropdown trigger, TextEditor toolbar) that lack type="button"
       from accidentally triggering submission. Submit is handled imperatively
       via defineExpose({ submitForm }). -->
  <div v-else :class="fieldRendererClassName" class="flex flex-col gap-4 p-4 py-2">
    <div v-for="(section, sIdx) in filteredSections" :key="sIdx">
      <!-- Section with title (collapsible) -->
      <template v-if="section.title">
        <details :open="!section.collapsible" class="group">
          <summary
            class="flex cursor-pointer items-center gap-2 py-3 text-sm font-semibold tracking-wide text-ink-gray-7 select-none"
            :class="className"
          >
            <FeatherIcon name="chevron-right" class="h-4 w-4 text-ink-gray-4 transition-transform group-open:rotate-90" />
            {{ section.title }}
          </summary>
          <div :class="className">
            <div
              class="flex flex-col lg:grid gap-4"
              :style="{ gridTemplateColumns: `repeat(${section.columns.length}, minmax(0, 1fr))` }"
            >
              <div v-for="(column, cIdx) in section.columns" :key="cIdx" class="space-y-2 overflow-hidden">
                <template v-for="field in column" :key="field.fieldname">
                  <TableMultiSelect
                    v-if="field.fieldtype === 'Table MultiSelect'"
                    :field="field"
                    :value="(formData[field.fieldname] as ChildRow[]) || []"
                    :is-read-only="readOnly"
                    :search-url="String(fieldConfig?.[field.fieldname]?.searchUrl || '')"
                    @update:model-value="(val) => setFieldValue(field.fieldname, val)"
                  />
                  <ChildTable
                    v-else-if="field.fieldtype === 'Table'"
                    :field="field"
                    :value="(formData[field.fieldname] as ChildRow[]) || []"
                    :is-read-only="readOnly"
                    :currency-symbol="currencySymbol"
                    @update:model-value="(val) => setFieldValue(field.fieldname, val)"
                  />
                  <RenderField
                    v-else
                    :field="resolveField(field)"
                    :model-value="formData[field.fieldname]"
                    :form-values="formData"
                    :read-only="readOnly"
                    :currency-symbol="currencySymbol"
                    :field-config="fieldConfig"
                    :dynamic-link-doctype="field.fieldtype === 'Dynamic Link' ? String(formData[field.options as string] || '') : ''"
                    @update:model-value="(val) => setFieldValue(field.fieldname, val)"
                  />
                </template>
              </div>
            </div>
          </div>
        </details>
      </template>

      <!-- Section without title -->
      <template v-else>
        <div :class="className">
          <div
            class="flex flex-col lg:grid gap-4"
            :style="{ gridTemplateColumns: `repeat(${section.columns.length}, minmax(0, 1fr))` }"
          >
            <div v-for="(column, cIdx) in section.columns" :key="cIdx" class="space-y-2 overflow-hidden">
              <template v-for="field in column" :key="field.fieldname">
                <TableMultiSelect
                  v-if="field.fieldtype === 'Table MultiSelect'"
                  :field="field"
                  :value="(formData[field.fieldname] as ChildRow[]) || []"
                  :is-read-only="readOnly"
                  :search-url="String(fieldConfig?.[field.fieldname]?.searchUrl || '')"
                  @update:model-value="(val) => setFieldValue(field.fieldname, val)"
                />
                <ChildTable
                  v-else-if="field.fieldtype === 'Table'"
                  :field="field"
                  :value="(formData[field.fieldname] as ChildRow[]) || []"
                  :is-read-only="readOnly"
                  :currency-symbol="currencySymbol"
                  @update:model-value="(val) => setFieldValue(field.fieldname, val)"
                />
                <RenderField
                  v-else
                  :field="resolveField(field)"
                  :model-value="formData[field.fieldname]"
                  :form-values="formData"
                  :read-only="readOnly"
                  :currency-symbol="currencySymbol"
                  :field-config="fieldConfig"
                  :dynamic-link-doctype="field.fieldtype === 'Dynamic Link' ? String(formData[field.options as string] || '') : ''"
                  @update:model-value="(val) => setFieldValue(field.fieldname, val)"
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

// ---------- Reactive form data ----------
const formData = ref<Record<string, unknown>>({});

// Build baseline from ALL tabs
const baseline = computed(() => {
  const result: Record<string, unknown> = {};
  for (const fields of Object.values(props.tabs)) {
    for (const f of fields) {
      const v = f.value;
      result[f.fieldname] = Array.isArray(v) ? v : v ?? "";
    }
  }
  return result;
});

// Initialize/reset form data when baseline changes
watch(
  baseline,
  (b) => {
    formData.value = { ...b };
  },
  { immediate: true }
);

const setFieldValue = (fieldname: string, value: unknown) => {
  formData.value = { ...formData.value, [fieldname]: value };
  emitChange();
};

const emitChange = () => {
  const diff: Record<string, unknown> = {};
  for (const key of Object.keys(formData.value)) {
    if (!isEqual(formData.value[key], baseline.value[key])) {
      diff[key] = formData.value[key];
    }
  }
  emit("change", Object.keys(diff).length > 0 ? diff : null);
};

const handleSubmit = () => {
  if (props.readOnly) return;
  const diff: Record<string, unknown> = {};
  for (const key of Object.keys(formData.value)) {
    if (!isEqual(formData.value[key], baseline.value[key])) {
      diff[key] = formData.value[key];
    }
  }
  emit("submit", diff);
};

// Expose submit and reset for parent formRef
defineExpose({
  submitForm: () => handleSubmit(),
  resetForm: () => {
    formData.value = { ...baseline.value };
    emit("change", null);
  },
});

// ---------- Resolve dynamic link_filters ----------
const resolveField = (field: Field): Field => {
  if (!field.link_filters?.length) return field;
  const resolved = field.link_filters
    .map(([col, op, val]): [string, string, string | number | string[]] | null => {
      if (typeof val === "string" && val.startsWith("eval:doc.")) {
        const depName = val.slice(9);
        const depVal = formData.value[depName];
        if (!depVal) return null;
        return [col, op, depVal as string];
      }
      return [col, op, val];
    })
    .filter((f): f is [string, string, string | number | string[]] => f !== null);
  return { ...field, link_filters: resolved };
};

// ---------- Parse fields into sections ----------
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
      const hidden = props.fieldConfig?.[field.fieldname]?.hidden || field.hidden === 1;
      const depMet = !field.depends_on || evaluateDependsOn(field.depends_on, evaluationContext.value);
      sectionVisible = !hidden && depMet;
      continue;
    }

    if (!sectionVisible) continue;
    if (props.fieldConfig?.[field.fieldname]?.hidden || field.hidden === 1) continue;
    if (field.depends_on && !evaluateDependsOn(field.depends_on, evaluationContext.value)) continue;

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
    .filter((s) => s.columns.some((col) => col.length > 0))
    .map((s) => ({
      ...s,
      columns: s.columns.filter((col) => col.length > 0),
    }));
});
</script>
