<!-- New file (no stock equivalent): FormView Table MultiSelect field shown as removable chips. -->
<template>
  <div class="space-y-1.5">
    <label v-if="field.label" class="block text-xs font-medium text-ink-gray-5">
      {{ field.label }}
      <span v-if="field.reqd" class="text-ink-red-5 ml-0.5">*</span>
    </label>

    <!-- Chips sit inside the Autocomplete target, like the member picker in
         TeamList.vue. -->
    <Autocomplete
      v-if="!isReadOnly && linkDoctype"
      :key="autocompleteKey"
      :options="options.data || []"
      :filterable="false"
      size="sm"
      :placeholder="__('Add...')"
      @update:query="onSearch"
      @update:model-value="onSelect"
    >
      <template #target="{ togglePopover }">
        <div
          class="w-full min-h-12 flex flex-wrap items-center gap-1.5 p-1.5 rounded-lg bg-surface-gray-2 cursor-text"
          @click.stop="togglePopover"
        >
          <div
            v-for="row in rows"
            :key="row.idx"
            class="flex items-center text-sm py-0.5 pl-2 pr-0.5 text-ink-gray-6 border border-outline-gray-1 bg-surface-elevation-2 rounded-full"
            @click.stop
          >
            <span>{{ getLabel(row) }}</span>
            <Button
              variant="ghost"
              class="rounded-full !size-4 m-1"
              @click.stop="removeRow(row)"
            >
              <template #icon>
                <FeatherIcon name="x" class="h-3 w-3 text-ink-gray-6" />
              </template>
            </Button>
          </div>

          <span v-if="!rows.length" class="text-sm text-ink-gray-4 pl-1">
            {{ __("Add...") }}
          </span>
        </div>
      </template>
      <template #item-label="{ option }">
        <LinkOptionLabel
          :label="option.label"
          :description="option.description"
        />
      </template>
    </Autocomplete>

    <!-- Read-only chips without picker or remove buttons. -->
    <div
      v-else
      class="w-full min-h-12 flex flex-wrap items-center gap-1.5 p-1.5 rounded-lg bg-surface-gray-1 cursor-not-allowed"
    >
      <span
        v-for="row in rows"
        :key="row.idx"
        class="flex items-center text-sm py-1 px-2 text-ink-gray-6 border border-outline-gray-1 bg-surface-elevation-2 rounded-full"
      >
        {{ getLabel(row) }}
      </span>
      <span v-if="!rows.length" class="text-sm text-ink-gray-4 pl-1">
        {{ __("None") }}
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { watchDebounced } from "@vueuse/core";
import { Button, createResource, FeatherIcon } from "frappe-ui";
import Autocomplete from "@/components/frappe-ui/Autocomplete.vue";
import LinkOptionLabel from "@/components/LinkOptionLabel.vue";
import { __ } from "@/translation";
import type { ChildRow, Field } from "./types";

const props = withDefaults(
  defineProps<{
    field: Field;
    value: ChildRow[];
    isReadOnly?: boolean;
    /**
     * Method to search options with instead of Frappe's search_link. It gets
     * only `txt` and `limit` and must return search_link's shape
     * ({ value, label?, description? }). Set per field via fieldConfig.
     */
    searchUrl?: string;
  }>(),
  {
    isReadOnly: false,
    searchUrl: "",
  },
);

const emit = defineEmits<{
  (e: "update:modelValue", rows: ChildRow[]): void;
}>();

const rows = ref<ChildRow[]>([...(props.value || [])]);
// Bumped after each selection to remount and clear the Autocomplete.
const autocompleteKey = ref(0);

watch(
  () => props.value,
  (value) => {
    rows.value = [...(value || [])];
  },
);

// The child doctype's Link field; its options is the doctype to search.
const linkField = computed(() =>
  (props.field.child_meta || []).find((meta) => meta.fieldtype === "Link"),
);

const linkDoctype = computed(() => linkField.value?.options || "");

const customQuery = computed(() => linkField.value?.query || "");

const valueFieldname = computed(() => linkField.value?.fieldname || "value");

function getValue(row: ChildRow): string {
  return String(row[valueFieldname.value] ?? "");
}

// Rows store only the linked name. Titles come from fetched options, and from
// the server for rows loaded with the doc.
const titles = ref<Record<string, string>>({});

function getLabel(row: ChildRow): string {
  const value = getValue(row);
  return titles.value[value] || value;
}

const titleLookup = createResource({
  url: "frappe_helpdesk_essentials.common.api.get_link_titles",
  method: "GET",
});

watch(
  [rows, linkDoctype],
  ([current, doctype]) => {
    if (!doctype) return;
    const missing = current
      .map(getValue)
      .filter((name) => name && !(name in titles.value));
    if (!missing.length) return;
    titleLookup
      .submit({ doctype, names: JSON.stringify(missing) })
      .then((found: Record<string, string>) => {
        titles.value = { ...titles.value, ...(found || {}) };
      });
  },
  { immediate: true },
);

// The Link field's link_filters as a search_link filters dict.
const linkFilters = computed(() => {
  const raw = linkField.value?.link_filters;
  if (!raw) return undefined;
  const parsed: [string, string, unknown][] =
    typeof raw === "string" ? JSON.parse(raw) : raw;
  if (!parsed?.length) return undefined;
  return toFiltersDict(parsed);
});

// link_filters rows are [doctype, fieldname, operator, value].
function toFiltersDict(linkFilterRows: [string, string, unknown][]) {
  const filters: Record<string, [string, unknown]> = {};
  linkFilterRows.forEach(([, fieldname, operator, value]) => {
    filters[fieldname] = [operator, value];
  });
  return filters;
}

const searchText = ref("");
const isFetching = ref(false);

const options = createResource({
  url: props.searchUrl || "frappe.desk.search.search_link",
  method: props.searchUrl ? "GET" : "POST",
  params: {
    txt: "",
    doctype: linkDoctype.value,
    query: customQuery.value,
    page_length: 10,
  },
  // With show_title_field_in_link, label is the title. Otherwise label is the
  // name and description holds the search fields, so prefer them in that order.
  transform: (
    data: Array<{ value: string; label?: string; description?: string }>,
  ) =>
    data.map((result) => {
      const label =
        (result.label && result.label !== result.value
          ? result.label
          : result.description) || result.value;
      if (label !== result.value)
        titles.value = { ...titles.value, [result.value]: label };
      return {
        value: result.value,
        label,
        description: label !== result.value ? result.value : "",
      };
    }),
});

watch(
  linkDoctype,
  (doctype) => {
    if (doctype) reload("");
  },
  { immediate: true },
);

watchDebounced(searchText, (text) => reload(text), { debounce: 300 });

function onSearch(text: string) {
  searchText.value = text ?? "";
}

function reload(txt: string) {
  if (!linkDoctype.value) return;
  if (isFetching.value) return;
  isFetching.value = true;
  const params: Record<string, unknown> = props.searchUrl
    ? { txt, limit: 10 }
    : {
        txt,
        doctype: linkDoctype.value,
        query: customQuery.value,
        page_length: 10,
      };
  if (!props.searchUrl && linkFilters.value) params.filters = linkFilters.value;
  options.update({ params });
  options.reload().finally(() => {
    isFetching.value = false;
  });
}

function onSelect(
  option: { value: string; label: string; description?: string } | null,
) {
  if (!option?.value) return;
  if (rows.value.some((row) => getValue(row) === option.value)) return;

  const newIdx =
    rows.value.length > 0
      ? (rows.value[rows.value.length - 1].idx as number) + 1
      : 1;

  rows.value = [
    ...rows.value,
    { idx: newIdx, [valueFieldname.value]: option.value } as ChildRow,
  ];
  emit("update:modelValue", rows.value);
  autocompleteKey.value++;
}

function removeRow(row: ChildRow) {
  rows.value = rows.value.filter((existing) => existing.idx !== row.idx);
  emit("update:modelValue", rows.value);
}
</script>
