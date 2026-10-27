<!-- New file (no stock equivalent): FormView child table field with add, delete and row edit dialog. -->
<template>
  <div class="space-y-3">
    <p v-if="field.label" class="block text-xs font-medium text-ink-gray-5">
      {{ field.label }}
    </p>
    <div class="overflow-x-auto border border-outline-gray-1 rounded-lg">
      <table class="w-full text-sm border-collapse table-fixed min-w-[40rem]">
        <thead class="bg-surface-gray-1">
          <tr>
            <th
              v-if="!isReadOnly"
              class="w-10 border-b border-r border-outline-gray-1 px-2 py-2 text-center"
            >
              <input
                type="checkbox"
                :checked="selectedAll"
                class="h-3.5 w-3.5 rounded border-outline-gray-2"
                @change="toggleSelectAll"
              />
            </th>
            <th
              class="w-12 border-b border-r border-outline-gray-1 px-2 py-2 text-center text-xs font-medium text-ink-gray-4"
            >
              #
            </th>
            <th
              v-for="meta in listViewMeta"
              :key="meta.fieldname"
              class="border-b border-r border-outline-gray-1 px-2 py-2 text-left text-xs font-medium text-ink-gray-4 truncate"
            >
              {{ meta.label }}
              <span v-if="meta.reqd === 1" class="text-ink-red-5 ml-0.5"
                >*</span
              >
            </th>
            <th
              v-if="!isReadOnly"
              class="w-10 border-b border-outline-gray-1"
            />
          </tr>
        </thead>
        <tbody>
          <tr v-if="!rows.length">
            <td
              :colspan="colSpan"
              class="py-6 text-center text-ink-gray-4 text-sm"
            >
              {{ __("No Data") }}
            </td>
          </tr>
          <tr
            v-for="row in rows"
            v-else
            :key="row.idx"
            class="hover:bg-surface-gray-1 cursor-pointer"
            @click="openEdit(row)"
          >
            <td
              v-if="!isReadOnly"
              class="border-b border-r border-outline-gray-1 px-2 py-2 text-center"
              @click.stop
            >
              <input
                type="checkbox"
                :checked="isSelected(row)"
                class="h-3.5 w-3.5 rounded border-outline-gray-2"
                @change="toggleSelect(row)"
              />
            </td>
            <td
              class="border-b border-r border-outline-gray-1 px-2 py-2 text-center text-xs font-mono text-ink-gray-4"
            >
              {{ row.idx }}
            </td>
            <td
              v-for="meta in listViewMeta"
              :key="meta.fieldname"
              class="border-b border-r border-outline-gray-1 px-2 py-2 truncate max-w-xs"
            >
              <template v-if="meta.fieldtype === 'Check'">
                <input
                  type="checkbox"
                  :checked="row[meta.fieldname] === 1"
                  disabled
                  class="h-3.5 w-3.5 rounded border-outline-gray-2 pointer-events-none"
                />
              </template>
              <template v-else-if="meta.fieldtype === 'Currency'">
                {{ currencySymbol }}{{ row[meta.fieldname] ?? "" }}
              </template>
              <template v-else>
                {{ row[meta.fieldname] ?? "" }}
              </template>
            </td>
            <td
              v-if="!isReadOnly"
              class="border-b border-outline-gray-1 px-2 py-2 text-center"
              @click.stop
            >
              <button
                class="text-ink-gray-4 hover:text-ink-gray-7"
                @click="openEdit(row)"
              >
                <FeatherIcon name="edit-2" class="h-3.5 w-3.5" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="!isReadOnly" class="flex gap-2">
      <Button
        :label="__('Add Row')"
        variant="outline"
        size="sm"
        @click="addRow"
      >
        <template #prefix>
          <FeatherIcon name="plus" class="h-3.5 w-3.5" />
        </template>
      </Button>
      <Button
        v-if="selected.length"
        :label="__('Delete')"
        variant="outline"
        size="sm"
        theme="red"
        @click="deleteSelected"
      >
        <template #prefix>
          <FeatherIcon name="trash-2" class="h-3.5 w-3.5" />
        </template>
      </Button>
    </div>

    <DynamicFormDialog
      v-if="editingRow"
      :open="!!editingRow"
      :row-index="editingRow.idx"
      :row-name="String(editingRow.name || '')"
      :field-meta="field.child_meta || []"
      :value="rows"
      :is-read-only="isReadOnly"
      @close="editingRow = null"
      @submit="handleSaveEdit"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { Button, FeatherIcon } from "frappe-ui";
import { __ } from "@/translation";
import DynamicFormDialog from "./DynamicFormDialog.vue";
import type { ChildRow, Field } from "./types";

const props = withDefaults(
  defineProps<{
    field: Field;
    currencySymbol?: string;
    isReadOnly?: boolean;
    value: ChildRow[];
  }>(),
  {
    currencySymbol: "",
    isReadOnly: false,
  }
);

const emit = defineEmits<{
  (e: "update:modelValue", rows: ChildRow[]): void;
}>();

const rows = ref<ChildRow[]>([...(props.value || [])]);
const selected = ref<ChildRow[]>([]);
const editingRow = ref<ChildRow | null>(null);

const listViewMeta = computed(() =>
  (props.field.child_meta || []).filter((meta) => meta.in_list_view === 1)
);

const colSpan = computed(
  () => listViewMeta.value.length + (props.isReadOnly ? 1 : 3)
);

const selectedAll = computed(
  () => rows.value.length > 0 && selected.value.length === rows.value.length
);

const isSelected = (row: ChildRow) =>
  selected.value.some((selectedRow) => selectedRow.idx === row.idx);

const toggleSelectAll = () => {
  selected.value = selectedAll.value ? [] : [...rows.value];
};

const toggleSelect = (row: ChildRow) => {
  if (isSelected(row)) {
    selected.value = selected.value.filter(
      (selectedRow) => selectedRow.idx !== row.idx
    );
  } else {
    selected.value = [...selected.value, row];
  }
};

const addRow = () => {
  const newIdx =
    rows.value.length > 0 ? rows.value[rows.value.length - 1].idx + 1 : 1;
  const newRow: ChildRow = {
    idx: newIdx,
    ...Object.fromEntries(
      (props.field.child_meta || []).map((meta) => [meta.fieldname, ""])
    ),
  };
  rows.value = [...rows.value, newRow];
  emit("update:modelValue", rows.value);
};

const deleteSelected = () => {
  rows.value = rows.value.filter((row) => !isSelected(row));
  selected.value = [];
  emit("update:modelValue", rows.value);
};

const openEdit = (row: ChildRow) => {
  editingRow.value = row;
};

const handleSaveEdit = (updated: Record<string, unknown>) => {
  if (editingRow.value) {
    const editedIdx = editingRow.value.idx;
    rows.value = rows.value.map((row) =>
      row.idx === editedIdx ? { ...row, ...updated } : row
    );
    emit("update:modelValue", rows.value);
    editingRow.value = null;
  }
};

watch(
  () => props.value,
  (value) => {
    rows.value = [...(value || [])];
  }
);
</script>
