<!-- New file (no stock equivalent): meta-driven form: Table MultiSelect field. -->
<template>
  <div class="space-y-1.5">
    <label v-if="field.label && showLabel" class="block text-xs font-medium text-ink-gray-5">
      {{ field.label }}
      <span v-if="field.reqd" class="text-ink-red-5 ml-0.5">*</span>
    </label>

    <!-- Chips live inside the Autocomplete's target, matching the member picker
         on the Teams and User Groups screens (see TeamList.vue) so every
         multi-value control in the app reads the same. -->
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
            <Button variant="ghost" class="rounded-full !size-4 m-1" @click.stop="removeRow(row)">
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
        <LinkOptionLabel :label="option.label" :description="option.description" />
      </template>
    </Autocomplete>

    <!-- Read-only: chips with no picker and no remove affordance. -->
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
    showLabel?: boolean;
    /**
     * Endpoint to search for options, in place of frappe's search_link. It must
     * answer in search_link's shape ({ value, label?, description? }) and take
     * `txt` plus `limit`; the doctype and its link filters are the endpoint's
     * own business, so neither is sent. Set per field through FormView's
     * fieldConfig — see TeamDetail, whose members come from HD Agent.
     */
    searchUrl?: string;
  }>(),
  {
    isReadOnly: false,
    showLabel: true,
    searchUrl: "",
  }
);

const emit = defineEmits<{
  (e: "update:modelValue", rows: ChildRow[]): void;
}>();

const rows = ref<ChildRow[]>([...(props.value || [])]);
// Key to reset autocomplete after selection
const autocompleteKey = ref(0);

watch(
  () => props.value,
  (val) => {
    rows.value = [...(val || [])];
  }
);

/** The Link field inside child_meta — its options is the target doctype. */
const linkField = computed(() => (props.field.child_meta || []).find((m) => m.fieldtype === "Link"));

/** The doctype to search when adding new values. */
const linkDoctype = computed(() => linkField.value?.options || "");

/** Optional custom query method name passed to `search_link` as query. */
const customQuery = computed(() => linkField.value?.query || "");

/** The fieldname in each child row that holds the linked value. */
const valueFieldname = computed(() => linkField.value?.fieldname || "value");

function getValue(row: ChildRow): string {
  return String(row[valueFieldname.value] ?? "");
}

// Chips store only the linked name, so look its title up: first from the
// options already fetched, then from the server for rows loaded with the doc.
const titles = ref<Record<string, string>>({});

function getLabel(row: ChildRow): string {
  const value = getValue(row);
  return titles.value[value] || value;
}

const titleLookup = createResource({
  url: "frappe_helpdesk_extended.common.api.get_link_titles",
  method: "GET",
});

watch(
  [rows, linkDoctype],
  ([current, doctype]) => {
    if (!doctype) return;
    const missing = current.map(getValue).filter((v) => v && !(v in titles.value));
    if (!missing.length) return;
    titleLookup.submit({ doctype, names: JSON.stringify(missing) }).then((found: Record<string, string>) => {
      titles.value = { ...titles.value, ...(found || {}) };
    });
  },
  { immediate: true }
);

/** Filters from the Link field's link_filters meta, serialised for search_link. */
const linkFilters = computed(() => {
  const raw = linkField.value?.link_filters;
  if (!raw) return undefined;
  const parsed: [string, string, unknown][] = typeof raw === "string" ? JSON.parse(raw) : raw;
  if (!parsed?.length) return undefined;
  const dict = parse_filters(parsed);
  return dict;
});

// ── Search ────────────────────────────────────────────────────────────────────

function parse_filters(link_filters: [string, string, unknown][]) {
  const filters: Record<string, [string, unknown]> = {};
  link_filters.forEach(([, fieldname, operator, value]) => {
    filters[fieldname] = [operator, value];
  });
  return filters;
}

const searchText = ref("");
const isFetching = ref(false);

const options = createResource({
  url: props.searchUrl || "frappe.desk.search.search_link",
  method: props.searchUrl ? "GET" : "POST",
  params: { txt: "", doctype: linkDoctype.value, query: customQuery.value, page_length: 10 },
  // A doctype with show_title_field_in_link labels each row with its title
  // and moves the name into description; otherwise label is just the name
  // and description carries the search fields, so fall through in that order.
  transform: (data: Array<{ value: string; label?: string; description?: string }>) =>
    data.map((d) => {
      const label = (d.label && d.label !== d.value ? d.label : d.description) || d.value;
      if (label !== d.value) titles.value = { ...titles.value, [d.value]: label };
      return { value: d.value, label, description: label !== d.value ? d.value : "" };
    }),
});

watch(
  linkDoctype,
  (dt) => {
    if (dt) reload("");
  },
  { immediate: true }
);

watchDebounced(searchText, (val) => reload(val), { debounce: 300 });

function onSearch(val: string) {
  searchText.value = val ?? "";
}

function reload(txt: string) {
  if (!linkDoctype.value) return;
  if (isFetching.value) return;
  isFetching.value = true;
  const params: Record<string, unknown> = props.searchUrl
    ? { txt, limit: 10 }
    : { txt, doctype: linkDoctype.value, query: customQuery.value, page_length: 10 };
  if (!props.searchUrl && linkFilters.value) params.filters = linkFilters.value;
  options.update({ params });
  options.reload().finally(() => {
    isFetching.value = false;
  });
}

// ── Select / Remove ───────────────────────────────────────────────────────────

function onSelect(option: { value: string; label: string; description?: string } | null) {
  if (!option?.value) return;
  const already = rows.value.some((r) => getValue(r) === option.value);
  if (already) return;

  const newIdx = rows.value.length > 0 ? (rows.value[rows.value.length - 1].idx as number) + 1 : 1;

  rows.value = [...rows.value, { idx: newIdx, [valueFieldname.value]: option.value } as ChildRow];
  emit("update:modelValue", rows.value);
  // Reset autocomplete
  autocompleteKey.value++;
}

function removeRow(row: ChildRow) {
  rows.value = rows.value.filter((r) => r.idx !== row.idx);
  emit("update:modelValue", rows.value);
}
</script>
