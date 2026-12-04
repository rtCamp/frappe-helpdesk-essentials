<!-- New file (no stock equivalent): Settings > Views editor for one HD View (name, icon, visibility, filters, columns). -->
<template>
  <SettingsLayoutBase>
    <template #title>
      <div class="flex items-center gap-2">
        <Button
          variant="ghost"
          icon-left="lucide-chevron-left"
          :label="view.label || (isNewView ? __('New View') : __('Edit View'))"
          size="md"
          class="cursor-pointer -ml-4 hover:bg-transparent focus:bg-transparent focus:outline-none focus:ring-0 focus-visible:none active:bg-transparent font-semibold text-lg hover:opacity-70 !pr-0 !max-w-96 !justify-start"
          @click="goBack"
        />
        <Badge
          v-if="isDirty"
          variant="subtle"
          theme="amber"
          size="sm"
          :label="__('Unsaved')"
        />
      </div>
    </template>
    <template #header-actions>
      <Button
        :label="isNewView ? __('Create') : __('Save')"
        variant="solid"
        :loading="saving"
        :disabled="isNewView ? !view.label?.trim() : !isDirty || !canEdit"
        @click="saveView"
      />
    </template>
    <template #content>
      <div v-if="loading" class="flex items-center justify-center h-full">
        <LoadingIndicator class="w-4" />
      </div>
      <div v-else class="flex flex-col gap-6 max-w-2xl">
        <div
          v-if="!canEdit"
          class="rounded-6 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-8"
        >
          {{ __("You do not have permission to edit this view.") }}
        </div>
        <div>
          <div class="mb-1.5 text-base text-ink-gray-5">
            {{ __("View Name") }} <span class="text-ink-red-3">*</span>
          </div>
          <FormControl
            v-model="view.label"
            size="md"
            type="text"
            :placeholder="__('My Open Tickets')"
            :disabled="!canEdit"
          />
        </div>

        <ViewIconField v-model="view.icon" />

        <ViewVisibilityField v-model="visibility" :disabled="!canEdit" />

        <div class="flex gap-6">
          <div class="flex items-center gap-2">
            <Switch
              size="sm"
              :disabled="!canEdit"
              :model-value="!view.hdx_disabled"
              @update:model-value="(enabled) => (view.hdx_disabled = !enabled)"
            />
            <span class="text-base text-ink-gray-7">{{ __("Enabled") }}</span>
          </div>
        </div>

        <div>
          <div class="mb-1.5 text-base text-ink-gray-5">
            {{ __("Filters") }}
          </div>
          <div
            v-if="!filterableFields.data || !mockList.data"
            class="flex items-center gap-2 py-2 text-sm text-ink-gray-5"
          >
            <LoadingIndicator class="w-3" />
            {{ __("Loading fields…") }}
          </div>
          <Filter v-else />
        </div>

        <div>
          <div class="mb-1.5 text-base text-ink-gray-5">
            {{ __("Columns") }}
          </div>
          <div
            v-if="!filterableFields.data || !mockList.data"
            class="flex items-center gap-2 py-2 text-sm text-ink-gray-5"
          >
            <LoadingIndicator class="w-3" />
            {{ __("Loading fields…") }}
          </div>
          <ColumnSettingsInline v-else />
        </div>
      </div>
    </template>
  </SettingsLayoutBase>

  <Dialog
    v-model:open="showBackConfirm"
    :title="__('Unsaved Changes')"
    :message="__('You have unsaved changes. Are you sure you want to go back?')"
    :actions="[
      {
        label: __('Discard & Go Back'),
        variant: 'solid',
        theme: 'red',
        onClick: discardAndGoBack,
      },
      {
        label: __('Keep Editing'),
        onClick: cancelBack,
      },
    ]"
  />
</template>

<script setup lang="ts">
import {
  ref,
  reactive,
  computed,
  watch,
  provide,
  inject,
  onMounted,
  onUnmounted,
  type Ref,
} from "vue";
import {
  Button,
  Badge,
  Dialog,
  FormControl,
  LoadingIndicator,
  Switch,
  createResource,
  toast,
  call,
} from "frappe-ui";
import { Filter, normalizeFilters } from "@helpdesk/shared/filter";
import type { FilterCondition } from "@helpdesk/shared/filter";
import ViewIconField from "@helpdesk/shared/ViewIconField.vue";
import { getErrorMessage } from "@helpdesk/shared/utils";
import SettingsLayoutBase from "@/components/layouts/SettingsLayoutBase.vue";
import ColumnSettingsInline from "@/components/view-controls/ColumnSettingsInline.vue";
import ViewVisibilityField from "@/components/views/ViewVisibilityField.vue";
import { __ } from "@/translation";
import type { ViewsActiveScreen } from "./Views.vue";
import { disableSettingModalOutsideClick } from "../settingsModal";
import { useAuthStore } from "@/stores/auth";
import { views } from "@/composables/useView";
import {
  canManageView,
  isSharedView,
  isVisibilityComplete,
  toViewVisibility,
  visibilityChoice,
} from "@/composables/viewPermissions";
import type { ViewVisibility } from "@/composables/viewPermissions";

const viewsActiveScreen = inject<Ref<ViewsActiveScreen>>("viewsActiveScreen")!;
const auth = useAuthStore();

const showBackConfirm = ref(false);

const isNewView = computed(() => !viewsActiveScreen.value.data?.name);

const loading = ref(true);
const saving = ref(false);

const view = reactive({
  label: "",
  icon: "",
  hdx_disabled: false,
});

const visibility = ref<ViewVisibility>(toViewVisibility("private"));

// Owner and visibility as saved. canEdit reads these instead of the live form
// state so permission does not change while the user edits the visibility.
const docOwner = ref("");
const savedVisibility = ref<ViewVisibility>(visibility.value);

const canEdit = computed(
  () =>
    isNewView.value ||
    canManageView({ user: docOwner.value, ...savedVisibility.value })
);

const initialSnapshot = ref("");
const isDirty = computed(() => {
  if (loading.value) return false;
  return JSON.stringify(getSnapshot()) !== initialSnapshot.value;
});
// As in stock's settings editors, a click outside does not close the modal
// over unsaved changes.
watch(isDirty, (dirty) => (disableSettingModalOutsideClick.value = dirty));
onUnmounted(() => (disableSettingModalOutsideClick.value = false));

function getSnapshot() {
  return {
    label: view.label,
    icon: view.icon,
    visibility: visibility.value,
    hdx_disabled: view.hdx_disabled,
    filters: mockList.params.filters,
    columns: mockList.data?.columns ?? [],
    rows: mockList.data?.rows ?? [],
  };
}

// Filter and ColumnSettingsInline read the injected listViewData, so a
// local stand-in list holds this view's filters and columns.
type MockColumn = {
  label: string;
  type: string;
  key: string;
  width?: string;
  align?: string;
};
interface HDField {
  label: string;
  fieldname: string;
  fieldtype: string;
  value?: string;
  options?: string | null;
  [key: string]: unknown;
}

const mockList = reactive<{
  params: { filters: FilterCondition[] };
  data: {
    columns: MockColumn[];
    rows: string[];
    fields: Array<{
      label: string;
      type: string;
      value: string;
      options: string | null;
    }>;
    is_default: boolean;
  } | null;
}>({
  params: { filters: [] },
  data: null,
});

const filterableFields = createResource({
  url: "helpdesk.api.doc.get_filterable_fields",
  cache: ["DocField", "HD Ticket"],
  auto: true,
  params: {
    doctype: "HD Ticket",
    show_customer_portal_fields: false,
  },
  transform: (data: HDField[]) =>
    data.map((field) => ({
      label: field.label,
      value: field.fieldname,
      ...field,
    })),
});

function toListFields(fields: unknown) {
  if (!fields) return [];
  return (fields as HDField[]).map((field) => ({
    label: field.label,
    type: field.fieldtype,
    value: field.fieldname,
    options: (field.options ?? null) as string | null,
  }));
}

watch(
  () => filterableFields.data,
  (fields) => {
    if (!fields || !mockList.data) return;
    mockList.data.fields = toListFields(fields);
  }
);

provide("listViewData", { list: mockList, filterableFields });
provide("listViewActions", {
  applyFilters(filters: unknown) {
    mockList.params.filters = normalizeFilters(filters);
  },
  applySort: () => {},
  updateColumns({ columns, rows }: { columns: MockColumn[]; rows: string[] }) {
    if (mockList.data) {
      mockList.data.columns = columns;
      mockList.data.rows = rows;
    }
  },
  reload: () => {},
});

onMounted(async () => {
  const name = viewsActiveScreen.value.data?.name;
  if (!name) {
    // Fields fill in now if already loaded, otherwise from the watcher above.
    mockList.data = {
      columns: [],
      rows: [],
      fields: toListFields(filterableFields.data),
      is_default: false,
    };
    loading.value = false;
    initialSnapshot.value = JSON.stringify(getSnapshot());
    return;
  }
  try {
    const doc = await call("frappe.client.get", {
      doctype: "HD View",
      name,
    });

    view.label = doc.label || "";
    view.icon = doc.icon || "";
    view.hdx_disabled = !!doc.hdx_disabled;

    visibility.value = toViewVisibility(
      visibilityChoice(doc),
      (doc.hdx_teams || []).map((row: { team: string }) => row.team)
    );
    docOwner.value = doc.user || "";
    savedVisibility.value = visibility.value;

    let parsedFilters: FilterCondition[] = [];
    let parsedColumns: MockColumn[] = [];
    let parsedRows: string[] = [];

    // Saved filters are either a dict or a list of conditions; both are read as conditions.
    try {
      parsedFilters = normalizeFilters(JSON.parse(doc.filters || "[]"));
    } catch {
      parsedFilters = [];
    }
    try {
      parsedColumns = (JSON.parse(doc.columns || "[]") as MockColumn[]) || [];
    } catch {
      parsedColumns = [];
    }
    try {
      parsedRows = JSON.parse(doc.rows || "[]") || [];
    } catch {
      parsedRows = [];
    }

    mockList.params.filters = parsedFilters;
    mockList.data = {
      columns: parsedColumns,
      rows: parsedRows,
      fields: toListFields(filterableFields.data),
      // Controls ColumnSettingsInline's "Reset to Default" button, not the
      // HD View is_default field.
      is_default: false,
    };
  } catch (err) {
    toast.error(getErrorMessage(err, false, __("Failed to load view")));
  } finally {
    loading.value = false;
    initialSnapshot.value = JSON.stringify(getSnapshot());
  }
});

async function saveView() {
  if (!canEdit.value) {
    toast.error(__("You do not have permission to edit this view."));
    return;
  }
  if (!view.label?.trim()) {
    toast.error(__("View name is required."));
    return;
  }
  if (!isVisibilityComplete(visibility.value)) {
    toast.error(__("Please select at least one team."));
    return;
  }

  saving.value = true;
  try {
    if (isNewView.value) {
      const newDoc = await call("frappe.client.insert", {
        doc: {
          doctype: "HD View",
          label: view.label,
          icon: view.icon,
          dt: "HD Ticket",
          type: "list",
          route_name: "TicketsAgent",
          ...visibility.value,
          pinned: isSharedView(visibility.value) ? 0 : 1,
          hdx_disabled: view.hdx_disabled ? 1 : 0,
          is_customer_portal: 0,
          user: auth.userId,
          filters: JSON.stringify(mockList.params.filters || []),
          columns: JSON.stringify(mockList.data?.columns || []),
          rows: JSON.stringify(mockList.data?.rows || []),
        },
      });
      toast.success(__("View created"));
      views.reload();
      // The screen is already "view", so setting data does not remount and
      // onMounted does not rerun. Seed the saved state here for canEdit.
      viewsActiveScreen.value = { screen: "view", data: newDoc };
      docOwner.value = newDoc.user || "";
      savedVisibility.value = visibility.value;
      initialSnapshot.value = JSON.stringify(getSnapshot());
      return;
    }

    // Save on top of the latest doc so fields this form does not edit survive.
    const name = viewsActiveScreen.value.data?.name;
    const doc = await call("frappe.client.get", {
      doctype: "HD View",
      name,
    });

    doc.label = view.label;
    doc.icon = view.icon;
    Object.assign(doc, visibility.value, {
      pinned: isSharedView(visibility.value) ? 0 : 1,
    });
    doc.hdx_disabled = view.hdx_disabled ? 1 : 0;
    doc.filters = JSON.stringify(mockList.params.filters || []);
    doc.columns = JSON.stringify(mockList.data?.columns || []);
    doc.rows = JSON.stringify(mockList.data?.rows || []);

    await call("frappe.client.save", { doc });

    // The saved visibility is the new baseline for canEdit.
    savedVisibility.value = visibility.value;

    toast.success(__("View updated"));
    initialSnapshot.value = JSON.stringify(getSnapshot());
    views.reload();
  } catch (err) {
    toast.error(getErrorMessage(err, false, __("Failed to save view")));
  } finally {
    saving.value = false;
  }
}

function goBack() {
  if (isDirty.value) {
    showBackConfirm.value = true;
  } else {
    viewsActiveScreen.value = { screen: "list", data: null };
  }
}

function discardAndGoBack() {
  showBackConfirm.value = false;
  viewsActiveScreen.value = { screen: "list", data: null };
}

function cancelBack() {
  showBackConfirm.value = false;
}
</script>
