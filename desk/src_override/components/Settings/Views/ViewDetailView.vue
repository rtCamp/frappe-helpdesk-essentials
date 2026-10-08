<!-- New file (no stock equivalent): the Settings > Views editor for one view's name, icon, visibility and teams, enabled state, filters and columns. -->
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
				<!-- Name -->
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

				<!-- Icon -->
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

				<!-- Visibility -->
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
						<div class="mb-1.5 mt-4 block text-base font-medium text-ink-gray-7">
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

				<!-- Flags -->
				<div class="flex gap-6">
					<div class="flex items-center gap-2">
						<Switch
							size="sm"
							:disabled="!canEdit"
							:model-value="!view.hdx_disabled"
							@update:model-value="(v) => (view.hdx_disabled = !v)"
						/>
						<span class="text-base text-ink-gray-7">{{ __("Enabled") }}</span>
					</div>
				</div>

				<!-- Filters -->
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

				<!-- Columns -->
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

	<!-- Unsaved changes confirmation -->
	<Dialog
		v-model="showBackConfirm"
		:options="{
			title: __('Unsaved Changes'),
			message: __('You have unsaved changes. Are you sure you want to go back?'),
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
import { ref, reactive, computed, watch, provide, inject, onMounted } from "vue";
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

// ----- Unsaved-changes guard -----
const showBackConfirm = ref(false);

// ----- Create vs Edit -----
const isNewView = computed(() => !viewsActiveScreen.value.data?.name);

// ----- State -----
const loading = ref(true);
const saving = ref(false);

const view = reactive({
	label: "",
	icon: "",
	hdx_disabled: false,
});

// frappe-ui's IconPicker is lucide-only; an emoji icon stays as it is until a lucide icon is picked.
const currentIsEmoji = computed(() => isEmoji(view.icon));
const pickerIcon = computed({
	get: () => (!view.icon || isEmoji(view.icon) ? "" : view.icon),
	set: (value: string) => {
		view.icon = value || "";
	},
});

const visibility = ref<ViewVisibility>("private");
const viewTeams = ref<string[]>([]);

// Ownership/scope of the doc as loaded — used for canEdit, kept separate from the
// live `visibility`/`viewTeams` form state so permission doesn't flicker while editing.
const docOwner = ref("");
const originalVisibility = ref<ViewVisibility>("private");
const originalTeams = ref<string[]>([]);

const ALL_VISIBILITY_OPTIONS: { label: string; value: ViewVisibility }[] = [
	{ label: __("Private"), value: "private" },
	{ label: __("Public"), value: "public" },
	{ label: __("Team"), value: "team" },
];

// Only managers share views; anyone else may keep a view private. The currently set
// visibility stays listed so an existing value never vanishes from the radios.
const visibilityOptions = computed(() =>
	ALL_VISIBILITY_OPTIONS.filter(
		(o) => isViewManager() || o.value === "private" || o.value === visibility.value
	)
);

// Judged on the view as loaded, so permission does not flicker while editing.
const canEdit = computed(
	() =>
		isNewView.value ||
		canManageView({
			user: docOwner.value,
			public: originalVisibility.value === "public",
			hdx_team_restricted: originalVisibility.value === "team",
		})
);

// Track initial snapshot for isDirty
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

// ----- Mock listViewData provider for Filter.vue + ColumnSettings.vue -----
type MockColumn = { label: string; type: string; key: string; width?: string; align?: string };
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
		fields: Array<{ label: string; type: string; value: string; options: string | null }>;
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

// When filterableFields loads, populate mockList.data.fields
watch(
	() => filterableFields.data,
	(fields) => {
		if (!fields || !mockList.data) return;
		mockList.data.fields = (fields as HDField[]).map((f) => ({
			label: f.label,
			type: f.fieldtype,
			value: f.fieldname,
			options: (f.options ?? null) as string | null,
		}));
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

// ----- Load view on mount -----
onMounted(async () => {
	const name = viewsActiveScreen.value.data?.name;
	if (!name) {
		// New view — initialize empty data so filters/columns components render.
		// Populate fields immediately if filterableFields has already loaded;
		// otherwise the watcher will fill them in when the resource resolves.
		mockList.data = {
			columns: [],
			rows: [],
			fields: filterableFields.data
				? (filterableFields.data as HDField[]).map((f) => ({
						label: f.label,
						type: f.fieldtype,
						value: f.fieldname,
						options: (f.options ?? null) as string | null,
				  }))
				: [],
			is_default: false,
		};
		loading.value = false;
		// Snapshot the blank state so isDirty starts as false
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

		// Set visibility radio from doc fields
		if (doc.hdx_team_restricted) {
			visibility.value = "team";
		} else if (doc.public) {
			visibility.value = "public";
		} else {
			visibility.value = "private";
		}

		// Load teams
		viewTeams.value = (doc.hdx_teams || [])
			.map((row: { team?: string }) => row.team)
			.filter((t): t is string => Boolean(t));

		docOwner.value = doc.user || "";
		originalVisibility.value = visibility.value;
		originalTeams.value = [...viewTeams.value];

		// Parse and populate mock list data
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
			fields: filterableFields.data
				? (filterableFields.data as HDField[]).map((f) => ({
						label: f.label,
						type: f.fieldtype,
						value: f.fieldname,
						options: (f.options ?? null) as string | null,
				  }))
				: [],
			// Always false here — this flag controls whether ColumnSettingsInline
			// shows the "Reset to Default" button; it is not the HD View is_default field.
			is_default: false,
		};
	} catch (err) {
		toast.error((err as { message?: string }).message || __("Failed to load view"));
	} finally {
		loading.value = false;
		// Snapshot after load
		initialSnapshot.value = JSON.stringify(getSnapshot());
	}
});

// ----- Save -----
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
			// ----- Create new view -----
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
							? viewTeams.value.map((t) => ({ team: t }))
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
			// Switch to edit mode and reset dirty state. This screen was already
			// `"view"` while creating, so flipping `data` does NOT remount the
			// component and `onMounted` never re-runs: seed the loaded-doc state here,
			// or canEdit would judge the new view against an empty owner and scope.
			viewsActiveScreen.value = { screen: "view", data: newDoc };
			docOwner.value = newDoc.user || "";
			originalVisibility.value = visibility.value;
			originalTeams.value = [...viewTeams.value];
			initialSnapshot.value = JSON.stringify(getSnapshot());
			return;
		}

		// ----- Update existing view -----
		const name = viewsActiveScreen.value.data?.name;
		// Fetch latest doc to avoid overwriting unrelated fields
		const doc = await call("frappe.client.get", {
			doctype: "HD View",
			name,
		});

		// Apply local changes on top of the fetched doc
		doc.label = view.label;
		doc.icon = view.icon;
		doc.public = visibility.value === "public" ? 1 : 0;
		doc.pinned = visibility.value === "private" ? 1 : 0;
		doc.hdx_team_restricted = visibility.value === "team" ? 1 : 0;
		doc.hdx_teams =
			visibility.value === "team" ? viewTeams.value.map((t) => ({ team: t })) : [];
		doc.hdx_disabled = view.hdx_disabled ? 1 : 0;
		doc.filters = JSON.stringify(mockList.params.filters || {});
		doc.columns = JSON.stringify(mockList.data?.columns || []);
		doc.rows = JSON.stringify(mockList.data?.rows || []);

		await call("frappe.client.save", { doc });

		// The saved scope is the new baseline for canEdit — without this, a
		// re-scoped view keeps being gated against the scope it had on load.
		originalVisibility.value = visibility.value;
		originalTeams.value = [...viewTeams.value];

		toast.success(__("View updated"));
		initialSnapshot.value = JSON.stringify(getSnapshot());
		viewsListData?.reload();
		views.reload();
	} catch (err) {
		toast.error((err as { message?: string }).message || __("Failed to save view"));
	} finally {
		saving.value = false;
	}
}

// ----- Navigation -----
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
