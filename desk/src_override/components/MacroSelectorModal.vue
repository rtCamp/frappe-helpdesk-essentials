<!-- New file (no stock equivalent): macro picker. In "preview" mode it previews
     the chosen macro against a ticket; in "select" mode it only emits it. -->
<template>
  <Dialog v-model="show" :options="{ size: '4xl' }">
    <template #body>
      <div class="max-h-[575px]" :style="{ height: 'calc(100vh - 8rem)' }">
        <div class="flex items-center justify-between w-full p-4 pb-2">
          <div class="text-2xl font-semibold">
            {{ __("Macros") }}
          </div>
          <Button
            v-if="canCreate"
            variant="solid"
            icon-left="plus"
            :label="__('New')"
            @click="onNewMacroClick"
          />
        </div>
        <div class="p-4">
          <div class="flex items-center gap-2">
            <div class="relative w-full">
              <Input
                ref="searchInput"
                :model-value="search"
                :placeholder="__('Search')"
                type="text"
                class="bg-surface-base hover:bg-surface-base focus:ring-0 border-outline-gray-2"
                icon-left="search"
                debounce="300"
                input-class="p-4 pr-12"
                @input="search = $event"
              />
              <Button
                v-if="search"
                icon="x"
                variant="ghost"
                class="absolute right-1 top-1/2 -translate-y-1/2"
                @click="search = ''"
              />
            </div>
            <Dropdown :options="filterOptions" placement="right">
              <Button
                :label="activeFilterLabel"
                icon-left="filter"
                class="p-4"
              />
            </Dropdown>
          </div>
        </div>
        <div class="px-4 h-full overflow-y-auto">
          <div
            v-if="macrosResource.loading"
            class="flex items-center justify-center mt-24"
          >
            <LoadingIndicator class="size-4" />
          </div>
          <div
            v-if="!macrosResource.loading && macros.length"
            class="grid grid-cols-1 md:grid-cols-3 gap-2 pb-36"
          >
            <div
              v-for="macro in macros"
              :key="macro.name"
              class="flex cursor-pointer flex-col gap-2 rounded-lg border p-3 hover:bg-surface-gray-2 relative"
              @click="onMacroSelect(macro)"
            >
              <div class="text-base font-semibold truncate border-b pb-2">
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
                {{ macro.available_for }}
                <span v-if="macro.has_response" class="ml-auto text-ink-gray-4">
                  {{ __("Has response") }}
                </span>
              </div>
              <div
                v-if="loadingMacro === macro.name"
                class="flex items-center justify-center absolute top-0 left-0 w-full h-full bg-black/20 rounded-lg"
              >
                <LoadingIndicator class="size-4" />
              </div>
            </div>
          </div>
          <div
            v-if="
              macrosResource.list?.fetched &&
              !macrosResource.loading &&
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
  createListResource,
  createResource,
  Dialog,
  Dropdown,
  Input,
  LoadingIndicator,
  toast,
} from "frappe-ui";
import { computed, nextTick, ref, watch, type Component } from "vue";
import { __ } from "@/translation";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import UserIcon from "~icons/lucide/user";
import UsersIcon from "~icons/lucide/users";
import GlobeIcon from "~icons/lucide/globe";
import type { MacroListItem, MacroPreviewResult } from "@/hdx-types";
import { useRouter } from "vue-router";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { canCreateAnyMacro } from "@/components/Settings/Macros/macroPermissions";

const props = withDefaults(
  defineProps<{
    ticketId?: string;
    mode?: "preview" | "select";
  }>(),
  {
    ticketId: "",
    mode: "preview",
  },
);

const show = defineModel<boolean>();
const emit = defineEmits(["preview", "selected"]);
const router = useRouter();
const { perms } = useHdxPermissions();

// New only opens the Macros page, so hide it from users who cannot create any
// macro.
const canCreate = computed(() => canCreateAnyMacro(perms.roles || []));

const search = ref("");
const searchInput = ref<InstanceType<typeof Input>>();
const activeFilter = ref("All");
const loadingMacro = ref("");

const filterOptions = [
  {
    label: __("All"),
    value: "All",
    onClick: () => (activeFilter.value = "All"),
  },
  {
    label: __("Personal"),
    value: "Personal",
    onClick: () => (activeFilter.value = "Personal"),
  },
  {
    label: __("Team"),
    value: "Team",
    onClick: () => (activeFilter.value = "Team"),
  },
  {
    label: __("Global"),
    value: "Global",
    onClick: () => (activeFilter.value = "Global"),
  },
];

const activeFilterLabel = computed(() => {
  return (
    filterOptions.find((option) => option.value === activeFilter.value)
      ?.label || __("All")
  );
});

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
  auto: true,
  orderBy: "title asc",
  start: 0,
  pageLength: 20,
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

const previewResource = createResource({
  url: "frappe_helpdesk_extended.rules.macros.preview_macro",
});

const onMacroSelect = async (macro: MacroListItem) => {
  if (loadingMacro.value) return;
  loadingMacro.value = macro.name;

  if (props.mode === "select") {
    emit("selected", { macro });
    show.value = false;
    loadingMacro.value = "";
    return;
  }

  if (!props.ticketId) {
    loadingMacro.value = "";
    return;
  }

  try {
    const preview: MacroPreviewResult = await previewResource.submit({
      macro_name: macro.name,
      ticket_id: props.ticketId,
    });

    emit("preview", { macro, preview });
    show.value = false;
  } catch (error) {
    toast.error(parseFrappeErrorMsg(error, __("Could not load the macro")));
  } finally {
    loadingMacro.value = "";
  }
};

const onNewMacroClick = () => {
  show.value = false;
  router.push({ name: "MacrosPage" });
};

function reloadMacros() {
  macrosResource.filters = buildFilters();
  macrosResource.list.reload();
}

// Reset search and filter and focus the search box on every open.
watch(
  show,
  (open) => {
    if (open) {
      search.value = "";
      activeFilter.value = "All";
      reloadMacros();
      nextTick(() => {
        searchInput.value?.$el?.querySelector("input")?.focus();
      });
    }
  },
  { immediate: true },
);

watch([search, activeFilter], () => {
  reloadMacros();
});
</script>
