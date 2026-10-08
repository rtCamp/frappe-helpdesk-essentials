<!-- New file (no stock equivalent): multi-select over a Link doctype, searched with frappe.desk.search.search_link. -->
<!--
  Generic multi-value selector backed by Frappe's standard search_link endpoint.
  Visual design matches frappe-ui MultiSelect (Button trigger, reka-ui Combobox
  primitives, surface-*/ink-gray-* tokens). Mirrors the Link component's API but
  accepts / emits string[].

  Props
  -----
  doctype        – required, e.g. "HD Team"
  modelValue     – string[]           (v-model)
  filters        – Object             extra server-side filters (same as Link)
  placeholder    – String             (default "Select …")
  pageLength     – Number             (default 15)
  disabled       – Boolean

  Events
  ------
  update:modelValue – string[]
-->
<template>
	<Popover :match-target-width="true">
		<template #target="{ togglePopover }">
			<Button
				class="w-full justify-between"
				:class="{
					'!text-ink-gray-4': model.length === 0,
					'opacity-50 cursor-not-allowed': disabled,
				}"
				:disabled="disabled"
				@click="togglePopover"
			>
				<span class="truncate">{{ selectedDisplay }}</span>
				<template #suffix>
					<LucideChevronDown class="size-4 text-ink-gray-5 flex-shrink-0" />
				</template>
			</Button>
		</template>

		<template #body>
			<!-- The legacy #body slot renders bare (popover-class is a no-op since
           frappe-ui beta.24), so paint the standard PopoverPanel shell here. -->
			<ComboboxRoot
				v-model="model"
				:open="true"
				class="relative overflow-hidden rounded-lg bg-surface-elevation-2 p-2 pb-0 shadow-2xl ring-1 ring-black ring-opacity-5"
				multiple
				:ignore-filter="true"
			>
				<!-- Search input -->
				<div
					class="flex w-full items-center justify-between gap-2 rounded bg-surface-gray-2 px-2 py-1 ring-2 ring-outline-gray-2 transition-colors hover:bg-surface-gray-3"
				>
					<ComboboxInput
						:placeholder="__('Search...')"
						class="bg-transparent p-0 focus:outline-0 border-0 focus:border-0 focus:ring-0 text-base text-ink-gray-8 h-full placeholder:text-ink-gray-4 w-full"
						@input="onInput"
					/>
					<LoadingIndicator v-if="isFetching" class="size-4 text-ink-gray-5" />
				</div>

				<ComboboxContent class="z-10 overflow-hidden mt-2">
					<ComboboxViewport class="max-h-60 overflow-auto pb-1.5">
						<ComboboxEmpty class="text-ink-gray-5 text-base text-center py-1.5 px-2.5">
							{{ __("No results found") }}
						</ComboboxEmpty>

						<ComboboxItem
							v-for="item in mergedOptions"
							:key="item.value"
							:value="item.value"
							class="text-base leading-none text-ink-gray-7 rounded flex items-center h-7 p-1.5 relative select-none cursor-pointer data-[disabled]:opacity-50 data-[disabled]:pointer-events-none data-[highlighted]:outline-none data-[highlighted]:bg-surface-gray-3"
						>
							{{ item.label }}
							<ComboboxItemIndicator
								class="absolute right-2 inline-flex items-center justify-center"
							>
								<LucideCheck class="size-4" />
							</ComboboxItemIndicator>
						</ComboboxItem>
					</ComboboxViewport>

					<hr class="border-outline-gray-3" />

					<div class="flex justify-start my-2">
						<Button variant="ghost" :disabled="disabled" @click="model = []">
							{{ __("Clear All") }}
						</Button>
					</div>
				</ComboboxContent>
			</ComboboxRoot>
		</template>
	</Popover>
</template>

<script setup lang="ts">
import {
	ComboboxContent,
	ComboboxEmpty,
	ComboboxInput,
	ComboboxItem,
	ComboboxItemIndicator,
	ComboboxRoot,
	ComboboxViewport,
} from "reka-ui";
import { Button, createResource, LoadingIndicator, Popover } from "frappe-ui";
import { computed, ref, onBeforeUnmount, watch } from "vue";
import { __ } from "@/translation";
import LucideCheck from "~icons/lucide/check";
import LucideChevronDown from "~icons/lucide/chevron-down";

interface Option {
	label: string;
	value: string;
}

const props = withDefaults(
	defineProps<{
		doctype: string;
		modelValue: string[];
		filters?: Record<string, unknown>;
		placeholder?: string;
		pageLength?: number;
		disabled?: boolean;
	}>(),
	{
		filters: undefined,
		placeholder: undefined,
		pageLength: 15,
		disabled: false,
	}
);

const emit = defineEmits<{
	"update:modelValue": [value: string[]];
}>();

// v-model wired to ComboboxRoot (string[])
const model = computed<string[]>({
	get: () => props.modelValue,
	set: (val) => emit("update:modelValue", val ?? []),
});

// ---------- display ----------
const selectedDisplay = computed(() => {
	if (model.value.length === 0) return props.placeholder || __("Select…");
	// show labels where we know them, fall back to raw value
	return model.value
		.map((v) => mergedOptions.value.find((o) => o.value === v)?.label ?? v)
		.join(", ");
});

// ---------- server search via search_link ----------
const isFetching = ref(false);

const searchResource = createResource({
	url: "frappe.desk.search.search_link",
	method: "POST",
	auto: false,
	transform: (data: { value: string; label?: string; description?: string }[]) =>
		data.map((item) => ({
			value: item.value,
			label: item.label || item.description || item.value,
		})),
});

let debounceTimer: ReturnType<typeof setTimeout> | null = null;
const lastSearchQuery = ref("");

function fetchOptions(q: string) {
	lastSearchQuery.value = q;
	if (debounceTimer) clearTimeout(debounceTimer);
	debounceTimer = setTimeout(() => {
		isFetching.value = true;
		searchResource.update({
			params: {
				txt: q,
				doctype: props.doctype,
				filters: props.filters ? JSON.stringify(props.filters) : undefined,
				page_length: props.pageLength,
			},
		});
		searchResource.reload().finally(() => {
			isFetching.value = false;
		});
	}, 300);
}

function onInput(e: Event) {
	fetchOptions((e.target as HTMLInputElement).value);
}

// Pre-populate on mount
fetchOptions("");

watch(
	() => [props.doctype, props.filters],
	() => {
		fetchOptions(lastSearchQuery.value);
	},
	{ deep: true, immediate: false }
);

onBeforeUnmount(() => {
	if (debounceTimer) clearTimeout(debounceTimer);
});

// ---------- option merging ----------
// Always include already-selected items so their label shows in the list
// even when the current search page doesn't contain them.
const serverOptions = computed<Option[]>(() => searchResource.data || []);

const mergedOptions = computed<Option[]>(() => {
	const resultSet = new Set(serverOptions.value.map((o) => o.value));
	const selectedNotInResults = props.modelValue
		.filter((v) => !resultSet.has(v))
		.map((v) => ({ label: v, value: v }));
	return [...selectedNotInResults, ...serverOptions.value];
});
</script>
