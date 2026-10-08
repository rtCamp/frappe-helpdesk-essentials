<!-- New file (no stock equivalent): inline column editor for the view editor. -->
<!-- Inline (non-popover) version of ColumnSettings for use in forms/detail views -->
<template>
	<div class="rounded-lg border border-outline-gray-2 bg-surface-base">
		<div v-if="!edit">
			<div v-if="columns && columns.length">
				<Draggable
					:list="columns"
					:delay="isTouchScreenDevice() ? 200 : 0"
					item-key="key"
					class="list-group divide-y divide-outline-gray-2"
					@end="apply"
				>
					<template #item="{ element }">
						<div
							class="flex cursor-grab items-center justify-between gap-6 px-3 py-2.5 text-base text-ink-gray-8 hover:bg-surface-gray-2"
						>
							<div class="flex items-center gap-2">
								<DragIcon class="h-3.5 text-ink-gray-4" />
								<div>{{ element.label }}</div>
							</div>
							<div class="flex cursor-pointer items-center gap-1">
								<Button
									variant="ghost"
									class="!h-5 !p-1"
									@click="editColumn(element)"
								>
									<EditIcon class="h-3.5" />
								</Button>
								<Button
									variant="ghost"
									class="!h-5 w-5 !p-1"
									@click="removeColumn(element)"
								>
									<FeatherIcon name="x" class="h-3.5" />
								</Button>
							</div>
						</div>
					</template>
				</Draggable>
			</div>
			<div v-else class="px-3 py-2.5 text-sm text-ink-gray-5">
				{{ __("No columns configured") }}
			</div>
			<div class="flex flex-col gap-1 border-t border-outline-gray-2 p-1.5">
				<Autocomplete value="" :options="fields" @change="(e) => addColumn(e)">
					<template #target="{ togglePopover }">
						<Button
							class="w-full !justify-start !text-ink-gray-5"
							variant="ghost"
							:label="__('Add Column')"
							@click="togglePopover()"
						>
							<template #prefix>
								<FeatherIcon name="plus" class="h-4" />
							</template>
						</Button>
					</template>
				</Autocomplete>
				<Button
					v-if="!is_default"
					class="w-full !justify-start !text-ink-gray-5"
					variant="ghost"
					:label="__('Reset to Default')"
					@click="resetToDefault"
				>
					<template #prefix>
						<ReloadIcon class="h-4" />
					</template>
				</Button>
			</div>
		</div>

		<!-- Single-column edit sub-form -->
		<div v-else class="flex flex-col gap-4 p-3">
			<FormControl
				v-model="column.label"
				type="text"
				size="md"
				:label="__('Label')"
				:placeholder="__('First Name')"
			/>
			<FormControl
				v-model="column.width"
				type="text"
				size="md"
				:label="__('Width')"
				:placeholder="'10rem'"
				:description="__('Width can be in number, pixel or rem (eg. 3, 30px, 10rem)')"
				:debounce="500"
			/>
			<div class="flex gap-2 border-t border-outline-gray-2 pt-3">
				<Button
					variant="subtle"
					:label="__('Cancel')"
					class="flex-1"
					@click="cancelUpdate"
				/>
				<Button
					variant="solid"
					:label="__('Update')"
					class="flex-1"
					@click="updateColumn(column)"
				/>
			</div>
		</div>
	</div>
</template>

<script setup>
import { DragIcon, ReloadIcon, EditIcon } from "@/components/icons";
import Autocomplete from "@/components/frappe-ui/Autocomplete.vue";
import { isTouchScreenDevice } from "@/utils";
import Draggable from "vuedraggable";
import { computed, ref, inject, isRef } from "vue";
import { watchOnce } from "@vueuse/core";
import { Button, FeatherIcon, FormControl } from "frappe-ui";
import { __ } from "@/translation";

const columnsUpdated = ref(false);

const oldValues = ref({
	columns: [],
	rows: [],
	isDefault: false,
});

const listViewData = inject("listViewData");
const { list } = listViewData;

const listViewOptions = inject(
	"listViewOptions",
	computed(() => ({ hiddenFields: [] }))
);
const listViewActions = inject("listViewActions");

const edit = ref(false);
const column = ref({
	old: {},
	label: "",
	key: "",
	width: "10rem",
});

const is_default = computed({
	get: () => list.data?.is_default,
	set: (val) => {
		list.data.is_default = val;
	},
});

const columns = computed({
	get: () => list.data?.columns,
	set: (val) => {
		list.data.columns = val;
	},
});

const rows = computed({
	get: () => list.data?.rows,
	set: (val) => {
		list.data.rows = val;
	},
});

const fields = computed(() => {
	let allFields = list.data?.fields;
	if (!allFields) return [];

	const opts = isRef(listViewOptions) ? listViewOptions.value : listViewOptions;
	const hidden = opts.hiddenFields || [];

	allFields = allFields.filter((f) => !hidden.includes(f.value));

	if (columns.value === "") return allFields;
	return allFields.filter((field) => {
		return !columns.value.find((c) => c.key === field.value);
	});
});

function addColumn(c) {
	const align = ["Float", "Int", "Percent", "Currency"].includes(c.type) ? "right" : "left";
	const _column = {
		label: c.label,
		type: c.type,
		key: c.value,
		width: "10rem",
		align,
	};
	columns.value.push(_column);
	rows.value.push(c.value);
	apply(true);
}

function removeColumn(c) {
	if (columns.value.length === 1) return;
	columns.value = columns.value.filter((col) => col.key !== c.key);
	if (c.key !== "name") {
		rows.value = rows.value.filter((row) => row !== c.key);
	}
	apply();
}

function editColumn(c) {
	edit.value = true;
	column.value = c;
	column.value.old = { ...c };
}

function updateColumn(c) {
	edit.value = false;
	const index = columns.value.findIndex((col) => col.key === c.key);
	columns.value[index].label = c.label;
	columns.value[index].width = c.width;
	if (columns.value[index].old) {
		delete columns.value[index].old;
	}
	apply();
}

function cancelUpdate() {
	edit.value = false;
	column.value.label = column.value.old.label;
	column.value.width = column.value.old.width;
	delete column.value.old;
}

function resetToDefault() {
	apply(true, true, true);
}

function apply(reload = false, isDefault = false, reset = false) {
	is_default.value = isDefault;
	columnsUpdated.value = true;
	const obj = {
		columns: reset ? oldValues.value.columns : columns.value,
		rows: reset ? oldValues.value.rows : rows.value,
		isDefault: reset ? oldValues.value.isDefault : isDefault,
		reload,
		reset,
	};
	listViewActions.updateColumns(obj);
	columnsUpdated.value = !reset;
}

watchOnce(
	() => list.data,
	(val) => {
		if (!val) return;
		oldValues.value.columns = JSON.parse(JSON.stringify(val.columns));
		oldValues.value.rows = JSON.parse(JSON.stringify(val.rows));
		oldValues.value.isDefault = val.is_default;
	},
	{ immediate: true }
);
</script>
