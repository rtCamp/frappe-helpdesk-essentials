<!-- New file (no stock equivalent): meta-driven form: dialog. -->
<template>
  <Dialog v-model="dialogOpen" :options="{ title: __('Editing Row #') + rowIndex, size: 'xl' }">
    <template #body-content>
      <div class="space-y-4 max-h-[60vh] overflow-y-auto py-2">
        <RenderField
          v-for="meta in visibleFields"
          :key="meta.fieldname"
          :field="meta"
          :model-value="localData[meta.fieldname] ?? ''"
          :form-values="localData"
          :read-only="isReadOnly"
          :currency-symbol="currencySymbol"
          :field-config="{}"
          @update:model-value="(val) => updateLocal(meta.fieldname, val)"
        />
      </div>
      <div v-if="!isReadOnly" class="flex justify-end gap-3 border-t border-outline-gray-1 pt-3 mt-3">
        <Button :label="__('Save')" variant="solid" @click="handleSave" />
        <Button :label="__('Cancel')" variant="subtle" @click="handleClose" />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { Button, Dialog } from "frappe-ui";
import { __ } from "@/translation";
import RenderField from "./RenderField.vue";
import { enrichChildMeta, evaluateDependsOn, mapFieldsToObject } from "./utils";
import type { ChildMetaField, ChildRow, Field } from "./types";

const props = defineProps<{
  open: boolean;
  rowIndex: number;
  rowName: string;
  fieldMeta: ChildMetaField[];
  value: ChildRow[];
  currencySymbol: string;
  isReadOnly?: boolean;
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "submit", values: Record<string, unknown>): void;
}>();

const dialogOpen = computed({
  get: () => props.open,
  set: (val) => {
    if (!val) emit("close");
  },
});

const localData = ref<Record<string, unknown>>({});

const filteredMeta = computed<Field[]>(() =>
  enrichChildMeta(props.fieldMeta, props.value, props.rowName, props.rowIndex).filter(
    (f) => f.label
  )
);

const visibleFields = computed<Field[]>(() => {
  const ctx =
    Object.keys(localData.value).length > 0
      ? localData.value
      : mapFieldsToObject(
          filteredMeta.value.map((f) => ({
            fieldname: f.fieldname,
            fieldtype: f.fieldtype,
            value: Array.isArray(f.value) ? null : f.value ?? "",
          }))
        );

  let sectionVisible = true;
  const result: Field[] = [];

  for (const field of filteredMeta.value) {
    if (field.fieldtype === "Section Break") {
      sectionVisible = field.depends_on
        ? evaluateDependsOn(field.depends_on, ctx as Record<string, unknown>)
        : true;
      continue;
    }
    if (field.fieldtype === "Column Break") continue;
    const fieldVisible = field.depends_on
      ? evaluateDependsOn(field.depends_on, ctx as Record<string, unknown>)
      : true;
    if (sectionVisible && fieldVisible) result.push(field);
  }
  return result;
});

const updateLocal = (fieldname: string, val: unknown) => {
  localData.value = { ...localData.value, [fieldname]: val };
};

const handleSave = () => {
  emit("submit", { ...localData.value });
  emit("close");
};

const handleClose = () => {
  emit("close");
};

// Reset local data whenever dialog opens with a new row
watch(
  () => [props.open, props.rowIndex],
  () => {
    if (props.open) {
      const defaults = mapFieldsToObject(
        filteredMeta.value.map((f) => ({
          fieldname: f.fieldname,
          fieldtype: f.fieldtype,
          value: Array.isArray(f.value) ? null : f.value ?? "",
        }))
      );
      localData.value = { ...defaults };
    }
  },
  { immediate: true }
);
</script>
