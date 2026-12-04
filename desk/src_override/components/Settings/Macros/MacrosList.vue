<!-- New file (no stock equivalent): the macro list. -->
<template>
  <div>
    <LayoutHeader>
      <template #left-header>
        <div class="text-lg font-medium text-ink-gray-9">
          {{ __("Macros") }}
        </div>
      </template>
      <template #right-header>
        <Button
          :label="__('Create')"
          theme="gray"
          variant="solid"
          @click="showNewMacroModal = true"
        >
          <template #prefix>
            <LucidePlus class="h-4 w-4" />
          </template>
        </Button>
      </template>
    </LayoutHeader>
    <ListViewBuilder
      ref="listViewRef"
      :options="options"
      @empty-state-action="showNewMacroModal = true"
    />
    <NewMacroModal v-model="showNewMacroModal" />
  </div>
</template>

<script setup lang="ts">
import LayoutHeader from "@/components/LayoutHeader.vue";
import ListViewBuilder from "@/components/ListViewBuilder.vue";
import NewMacroModal from "./NewMacroModal.vue";
import { __ } from "@/translation";
import { globalStore } from "@/stores/globalStore";
import LucideZap from "~icons/lucide/zap";
import LucidePlus from "~icons/lucide/plus";
import { Button, call, toast } from "frappe-ui";
import { computed, h, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";
import { setNavigationContext } from "@/composables/useGenericNavigation";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { isMacroAdmin, MACRO_SCOPE_ICONS } from "./useMacroForm";

const { $dialog } = globalStore();
const router = useRouter();
const { perms } = useHdxPermissions();
const listViewRef = ref<InstanceType<typeof ListViewBuilder> | null>(null);
const showNewMacroModal = ref(false);

// Bulk delete is for managers only.
const canDelete = computed(() => isMacroAdmin(perms.roles || []));

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === "MacroView" && from.name === "MacrosPage") {
    const macroId = to.params.macroId as string;
    setNavigationContext("HDX Macro", listViewRef.value, macroId);
  }
});
onUnmounted(() => removeNavGuard());

function handleBulkDelete(selections: Set<string>) {
  $dialog({
    title: __("Delete"),
    message: __("Are you sure you want to delete {0} macro(s)?", [
      selections.size,
    ]),
    actions: [
      {
        label: __("Confirm"),
        variant: "solid",
        async onClick({ close }) {
          const items = Array.from(selections);
          const failed: string[] = [];
          for (const name of items) {
            try {
              await call("frappe.client.delete", {
                doctype: "HDX Macro",
                name,
              });
            } catch {
              failed.push(name);
            }
          }
          close();
          listViewRef.value?.reload?.();
          listViewRef.value?.unselectAll?.();
          const deleted = items.length - failed.length;
          if (deleted > 0) {
            toast.success(__("{0} macro(s) deleted", [deleted]));
          }
          if (failed.length > 0) {
            toast.error(
              __("{0} macro(s) could not be deleted", [failed.length])
            );
          }
        },
      },
    ],
  });
}

const options = computed(() => {
  return {
    doctype: "HDX Macro",
    selectable: canDelete.value,
    showSelectBanner: canDelete.value,
    selectBannerActions: canDelete.value
      ? [
          {
            label: __("Delete"),
            icon: "lucide-trash-2",
            onClick: (selections: Set<string>) => handleBulkDelete(selections),
          },
        ]
      : [],
    hideColumnSetting: true,
    hideReload: true,
    rowRoute: {
      name: "MacroView",
      prop: "macroId",
    },
    quickFilters: [
      {
        name: "title",
        label: __("Title"),
        type: "Data",
      },
    ],
    emptyState: {
      title: __("No macros found"),
      icon: h(LucideZap, { class: "h-10 w-10" }),
    },
    columnConfig: {
      title: {
        custom: ({ item }) => {
          return h("div", { class: "w-full truncate" }, String(item || ""));
        },
      },
      description: {
        custom: ({ item }) => {
          return h(
            "div",
            { class: "w-full min-h-5 truncate text-ink-gray-6" },
            String(item || "")
          );
        },
      },
      available_for: {
        custom: ({ item }) => {
          const Icon =
            MACRO_SCOPE_ICONS[String(item)] || MACRO_SCOPE_ICONS.Global;
          return h("div", { class: "flex items-center gap-2" }, [
            h(Icon, { class: "size-4 text-ink-gray-7" }),
            h("span", String(item || "")),
          ]);
        },
      },
    },
  };
});
</script>
