<!-- New file (no stock equivalent): macro picker, laid out like stock SavedRepliesSelectorModal. In "preview"
     mode it previews the chosen macro against a ticket; in "select" mode it only emits it. Mounted per open. -->
<template>
  <Dialog v-model:open="show" size="4xl" bare>
    <template #default>
      <div class="max-h-[575px]" :style="{ height: 'calc(100vh - 8rem)' }">
        <div class="flex items-center justify-between w-full p-4 pb-2">
          <div class="text-2xl-semibold">
            {{ __("Macros") }}
          </div>
          <Button
            variant="solid"
            icon-left="lucide-plus"
            :label="__('New')"
            @click="onNewMacroClick"
          />
        </div>
        <div class="p-4">
          <div class="flex items-center gap-2">
            <div class="relative w-full">
              <TextInput
                ref="searchInput"
                :model-value="search"
                :placeholder="__('Search')"
                type="text"
                class="focus:ring-0 border-outline-gray-2"
                :debounce="300"
                @update:model-value="search = $event"
              >
                <template #prefix>
                  <LucideSearch class="size-4" />
                </template>
              </TextInput>
              <Button
                v-if="search"
                icon="lucide-x"
                variant="ghost"
                class="absolute end-1 top-1/2 -translate-y-1/2"
                @click="search = ''"
              />
            </div>
            <Dropdown :options="filterOptions" align="end">
              <Button :label="activeFilterLabel">
                <template #prefix><FilterIcon class="h-4" /></template>
              </Button>
            </Dropdown>
          </div>
        </div>
        <div class="px-4 h-full overflow-y-auto">
          <div
            v-if="macrosResource.list.loading"
            class="flex items-center justify-center mt-24"
          >
            <LoadingIndicator class="size-4" />
          </div>
          <div
            v-if="!macrosResource.list.loading && macros.length"
            class="grid grid-cols-1 md:grid-cols-3 gap-2 pb-36"
          >
            <div
              v-for="macro in macros"
              :key="macro.name"
              class="flex cursor-pointer flex-col gap-2 rounded-6 border p-3 hover:bg-surface-gray-2 relative"
              @click="onMacroSelect(macro)"
            >
              <div class="text-base-semibold truncate border-b pb-2">
                {{ macro.title }}
              </div>
              <div class="text-sm text-ink-gray-5 line-clamp-3">
                {{ macro.description || __("No description") }}
              </div>
              <div
                class="mt-auto pt-2 flex items-center gap-1 text-xs text-ink-gray-5"
              >
                <component
                  :is="getScopeIcon(macro.available_for)"
                  class="size-3.5"
                />
                {{ __(macro.available_for) }}
                <span v-if="macro.has_response" class="ms-auto text-ink-gray-4">
                  {{ __("Has response") }}
                </span>
              </div>
              <div
                v-if="loadingMacro === macro.name"
                class="flex items-center justify-center absolute top-0 start-0 w-full h-full bg-black/20 rounded-6"
              >
                <LoadingIndicator class="size-4" />
              </div>
            </div>
          </div>
          <div
            v-if="
              macrosResource.list.fetched &&
              !macrosResource.list.loading &&
              !macros.length
            "
            class="mt-2"
          >
            <div class="flex h-56 flex-col items-center justify-center">
              <div class="text-p-sm text-ink-gray-4">
                {{ __("No macros found") }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import {
  Button,
  call,
  createListResource,
  Dialog,
  Dropdown,
  LoadingIndicator,
  TextInput,
} from "frappe-ui";
import FilterIcon from "@helpdesk/shared/FilterIcon.vue";
import { computed, nextTick, ref, watch, type Component } from "vue";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import UserIcon from "~icons/lucide/user";
import UsersIcon from "~icons/lucide/users";
import GlobeIcon from "~icons/lucide/globe";
import LucideSearch from "~icons/lucide/search";
import type { MacroListItem, MacroPreviewResult } from "@/hdx-types";
import { useRouter } from "vue-router";

const props = withDefaults(
  defineProps<{
    ticketId?: string;
    mode?: "preview" | "select";
  }>(),
  {
    ticketId: "",
    mode: "preview",
  }
);

const show = defineModel<boolean>();
const emit = defineEmits(["preview", "selected"]);
const router = useRouter();

const search = ref("");
const searchInput = ref<InstanceType<typeof TextInput>>();
const activeFilter = ref("All");
const loadingMacro = ref("");

const filterOptions = computed(() =>
  ["All", "Personal", "Team", "Global"].map((value) => ({
    label: __(value),
    value,
    selected: activeFilter.value === value,
    onClick: () => (activeFilter.value = value),
  }))
);

const activeFilterLabel = computed(() => __(activeFilter.value));

function buildFilters() {
  const filters: Record<string, unknown> = {
    enabled: ["=", 1],
  };
  if (activeFilter.value !== "All") {
    filters.available_for = ["=", activeFilter.value];
  }
  if (search.value) {
    filters.title = ["LIKE", `%${search.value}%`];
  }
  return filters;
}

const macrosResource = createListResource({
  doctype: "HDX Macro",
  fields: ["name", "title", "description", "available_for", "has_response"],
  filters: buildFilters(),
  orderBy: "title asc",
  auto: true,
  // Every macro the user can see; the server applies the permission rules.
  pageLength: 99999,
});

const macros = computed(() => (macrosResource.data || []) as MacroListItem[]);

const getScopeIcon = (scope: string) => {
  const icons: Record<string, Component> = {
    Personal: UserIcon,
    Team: UsersIcon,
    Global: GlobeIcon,
  };
  return icons[scope];
};

async function onMacroSelect(macro: MacroListItem) {
  if (props.mode === "select") {
    emit("selected", { macro });
    show.value = false;
    return;
  }
  if (loadingMacro.value || !props.ticketId) return;
  loadingMacro.value = macro.name;
  try {
    const preview: MacroPreviewResult = await call(
      "frappe_helpdesk_essentials.rules.macros.preview_macro",
      { macro_name: macro.name, ticket_id: props.ticketId }
    );
    emit("preview", { macro, preview });
    show.value = false;
  } catch (error) {
    getErrorMessage(error, true, __("Could not load the macro"));
  } finally {
    loadingMacro.value = "";
  }
}

const onNewMacroClick = () => {
  show.value = false;
  router.push({ name: "MacrosPage" });
};

watch([search, activeFilter], () => {
  macrosResource.filters = buildFilters();
  macrosResource.list.reload();
});

nextTick(() => searchInput.value?.focus());
</script>
