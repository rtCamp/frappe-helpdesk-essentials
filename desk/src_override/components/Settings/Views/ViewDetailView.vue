<!-- New file (no stock equivalent): Settings > Views editor for one HD View (name, icon, visibility, filters, columns). -->
<template>
  <SettingsLayoutBase>
    <template #title>
      <div class="flex items-center gap-2">
        <Button
          variant="ghost"
          icon-left="chevron-left"
          :label="view.label || (isNewView ? __('New View') : __('Edit View'))"
          size="md"
          class="cursor-pointer -ml-4 hover:bg-transparent focus:bg-transparent focus:outline-none focus:ring-0 focus-visible:none active:bg-transparent font-semibold text-lg hover:opacity-70 !pr-0 !max-w-96 !justify-start"
          @click="goBack"
        />
        <Badge
          v-if="isDirty"
          variant="subtle"
          theme="orange"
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
          class="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-700"
        >
          {{ __("You do not have permission to edit this view.") }}
        </div>
        <div>
          <div class="mb-1.5 block text-base font-medium text-ink-gray-7">
            {{ __("View Name") }}
            <span class="text-ink-red-6">*</span>
          </div>
          <FormControl
            v-model="view.label"
            size="md"
            type="text"
            :placeholder="__('My Open Tickets')"
            :disabled="!canEdit"
          />
        </div>

        <div>
          <div class="mb-1.5 block text-base font-medium text-ink-gray-7">
            {{ __("Icon") }}
          </div>
          <div class="flex items-center gap-2">
            <div
              v-if="currentIsEmoji"
              class="grid size-8 shrink-0 place-items-center rounded bg-surface-gray-3 text-base leading-none"
              :title="__('Current icon')"
            >
              {{ view.icon }}
            </div>
            <IconPicker
              v-model="pickerIcon"
              :max-icons="1000"
              class="flex-1"
              :placeholder="
                currentIsEmoji
                  ? __('Replace with an icon...')
                  : __('Select an icon...')
              "
            />
          </div>
        </div>

        <div>
          <div class="mb-1.5 block text-base font-medium text-ink-gray-7">
            {{ __("Visibility") }}
          </div>
          <div class="mb-2 flex gap-4">
            <label
              v-for="option in visibilityOptions"
              :key="option.value"
              class="flex items-center gap-1 cursor-pointer"
            >
              <input
                v-model="visibility"
                type="radio"
                :value="option.value"
                :disabled="!canEdit"
              />
              <span>{{ option.label }}</span>
            </label>
          </div>
          <div v-if="visibility === 'team'">
            <div
              class="mb-1.5 mt-4 block text-base font-medium text-ink-gray-7"
            >
              {{ __("Teams") }}
              <span class="text-ink-red-6">*</span>
            </div>
            <LinkMultiSelect
              v-model="viewTeams"
              doctype="HD Team"
              :filters="{ disabled: 0 }"
              :placeholder="__('Select Teams')"
              class="border border-outline-gray-3 rounded px-1 py-1"
              :disabled="!canEdit"
            />
          </div>
        </div>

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
          <div class="mb-2 block text-base font-medium text-ink-gray-7">
            {{ __("Filters") }}
          </div>
          <div
            v-if="!filterableFields.data || !mockList.data"
            class="flex items-center gap-2 py-2 text-sm text-ink-gray-5"
          >
            <LoadingIndicator class="w-3" />
            {{ __("Loading fields…") }}
          </div>
          <FilterInline v-else />
        </div>

        <div>
          <div class="mb-2 block text-base font-medium text-ink-gray-7">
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
    v-model="showBackConfirm"
    :options="{
      title: __('Unsaved Changes'),
      message: __(
        'You have unsaved changes. Are you sure you want to go back?'
      ),
      actions: [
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
      ],
    }"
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
import { IconPicker } from "frappe-ui/icons";
import SettingsLayoutBase from "@/components/layouts/SettingsLayoutBase.vue";
import LinkMultiSelect from "@/components/frappe-ui/LinkMultiSelect.vue";
import FilterInline from "@/components/view-controls/FilterInline.vue";
import ColumnSettingsInline from "@/components/view-controls/ColumnSettingsInline.vue";
import { __ } from "@/translation";
import { isEmoji } from "@/utils";
import { viewsActiveScreen } from "./viewsActiveScreen";
import { useAuthStore } from "@/stores/auth";
import { views } from "@/composables/useView";
import { canManageView, isViewManager } from "@/composables/viewPermissions";

type ViewVisibility = "private" | "public" | "team";

const viewsListData = inject("viewsListData");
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

// frappe-ui's IconPicker is lucide-only, so an emoji icon is kept until a
// lucide icon is picked.
const currentIsEmoji = computed(() => isEmoji(view.icon));
const pickerIcon = computed({
  get: () => (!view.icon || isEmoji(view.icon) ? "" : view.icon),
  set: (value: string) => {
    view.icon = value || "";
  },
});

const visibility = ref<ViewVisibility>("private");
const viewTeams = ref<string[]>([]);

// Owner and visibility as saved. canEdit reads these instead of the live form
// state so permission does not change while the user edits the radios.
const docOwner = ref("");
const originalVisibility = ref<ViewVisibility>("private");

const ALL_VISIBILITY_OPTIONS: { label: string; value: ViewVisibility }[] = [
  { label: __("Private"), value: "private" },
  { label: __("Public"), value: "public" },
  { label: __("Team"), value: "team" },
];

// Only managers share views. The current visibility stays listed so a stored
// value never disappears from the radios.
const visibilityOptions = computed(() =>
  ALL_VISIBILITY_OPTIONS.filter(
    (option) =>
      isViewManager() ||
      option.value === "private" ||
      option.value === visibility.value
  )
);

const canEdit = computed(
  () =>
    isNewView.value ||
    canManageView({
      user: docOwner.value,
      public: originalVisibility.value === "public",
      hdx_team_restricted: originalVisibility.value === "team",
    })
);

const initialSnapshot = ref("");
const isDirty = computed(() => {
  if (loading.value) return false;
  return JSON.stringify(getSnapshot()) !== initialSnapshot.value;
});

function getSnapshot() {
  return {
    label: view.label,
    icon: view.icon,
    visibility: visibility.value,
    teams: [...viewTeams.value].sort(),
    hdx_disabled: view.hdx_disabled,
    filters: Object.fromEntries(Object.entries(mockList.params.filters).sort()),
    columns: mockList.data?.columns ?? [],
    rows: mockList.data?.rows ?? [],
  };
}

// FilterInline and ColumnSettingsInline read the injected listViewData, so a
// local stand-in list holds this view's filters and columns.
type MockColumn = {
  label: string;
  type: string;
  key: string;
  width?: string;
  align?: string;
};
type FilterRecord = Record<string, unknown>;
interface HDField {
  label: string;
  fieldname: string;
  fieldtype: string;
  value?: string;
  options?: string | null;
  [key: string]: unknown;
}

const mockList = reactive<{
  params: { filters: FilterRecord };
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
  params: { filters: {} },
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
  applyFilters(filters: FilterRecord) {
    mockList.params.filters = { ...filters };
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

    if (doc.hdx_team_restricted) {
      visibility.value = "team";
    } else if (doc.public) {
      visibility.value = "public";
    } else {
      visibility.value = "private";
    }

    viewTeams.value = (doc.hdx_teams || [])
      .map((row: { team?: string }) => row.team)
      .filter((team): team is string => Boolean(team));

    docOwner.value = doc.user || "";
    originalVisibility.value = visibility.value;

    let parsedFilters: FilterRecord = {};
    let parsedColumns: MockColumn[] = [];
    let parsedRows: string[] = [];

    try {
      parsedFilters = (JSON.parse(doc.filters || "{}") as FilterRecord) || {};
    } catch {
      parsedFilters = {};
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
    toast.error(
      (err as { message?: string }).message || __("Failed to load view")
    );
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
  if (visibility.value === "team" && viewTeams.value.length === 0) {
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
          public: visibility.value === "public" ? 1 : 0,
          pinned: visibility.value === "private" ? 1 : 0,
          hdx_team_restricted: visibility.value === "team" ? 1 : 0,
          hdx_teams:
            visibility.value === "team"
              ? viewTeams.value.map((team) => ({ team }))
              : [],
          hdx_disabled: view.hdx_disabled ? 1 : 0,
          is_customer_portal: 0,
          user: auth.userId,
          filters: JSON.stringify(mockList.params.filters || {}),
          columns: JSON.stringify(mockList.data?.columns || []),
          rows: JSON.stringify(mockList.data?.rows || []),
        },
      });
      toast.success(__("View created"));
      viewsListData?.reload();
      views.reload();
      // The screen is already "view", so setting data does not remount and
      // onMounted does not rerun. Seed the saved state here for canEdit.
      viewsActiveScreen.value = { screen: "view", data: newDoc };
      docOwner.value = newDoc.user || "";
      originalVisibility.value = visibility.value;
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
    doc.public = visibility.value === "public" ? 1 : 0;
    doc.pinned = visibility.value === "private" ? 1 : 0;
    doc.hdx_team_restricted = visibility.value === "team" ? 1 : 0;
    doc.hdx_teams =
      visibility.value === "team"
        ? viewTeams.value.map((team) => ({ team }))
        : [];
    doc.hdx_disabled = view.hdx_disabled ? 1 : 0;
    doc.filters = JSON.stringify(mockList.params.filters || {});
    doc.columns = JSON.stringify(mockList.data?.columns || []);
    doc.rows = JSON.stringify(mockList.data?.rows || []);

    await call("frappe.client.save", { doc });

    // The saved visibility is the new baseline for canEdit.
    originalVisibility.value = visibility.value;

    toast.success(__("View updated"));
    initialSnapshot.value = JSON.stringify(getSnapshot());
    viewsListData?.reload();
    views.reload();
  } catch (err) {
    toast.error(
      (err as { message?: string }).message || __("Failed to save view")
    );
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
