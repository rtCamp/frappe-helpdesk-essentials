<!-- New file (no stock equivalent): automation list page. -->
<template>
  <div class="flex flex-col">
    <LayoutHeader>
      <template #left-header>
        <div class="text-lg font-medium text-ink-gray-9">
          {{ __("Automations") }}
        </div>
      </template>
      <template #right-header>
        <Button
          v-if="canCreate"
          :label="__('Create')"
          theme="gray"
          variant="solid"
          @click="isDialogVisible = !isDialogVisible"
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
      @empty-state-action="canCreate && (isDialogVisible = true)"
    />
    <NewRuleModal v-model="isDialogVisible" kind="automation" />
  </div>
</template>

<script setup lang="ts">
import LayoutHeader from "@/components/LayoutHeader.vue";
import ListViewBuilder from "@/components/ListViewBuilder.vue";
import NewRuleModal from "@/components/rules/NewRuleModal.vue";
import { globalStore } from "@/stores/globalStore";
import { usePageMeta, Button, createResource, toast } from "frappe-ui";
import { computed, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";
import { setNavigationContext } from "@/composables/useGenericNavigation";
import LucidePlus from "~icons/lucide/plus";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";

const router = useRouter();
const { $dialog } = globalStore();
const isDialogVisible = ref(false);
const listViewRef = ref(null);
const { perms } = useHdxPermissions();
const canCreate = computed(
  () => perms.can_create?.includes("HDX Automation") ?? false
);
const canDelete = computed(
  () => perms.can_delete?.includes("HDX Automation") ?? false
);

const listSelections = ref(new Set<string>());
const deleteAutomations = createResource({
  url: "frappe.desk.reportview.delete_items",
});

function handleDeleteAutomations() {
  deleteAutomations.submit(
    {
      doctype: "HDX Automation",
      items: JSON.stringify(Array.from(listSelections.value)),
    },
    {
      onSuccess: () => {
        listViewRef.value?.reload();
        listViewRef.value?.unselectAll();
        listSelections.value?.clear();
        toast.success(__("Automations deleted"));
      },
    }
  );
}

const selectBannerActions = computed(() => [
  ...(canDelete.value
    ? [
        {
          label: __("Delete"),
          icon: "lucide-trash-2",
          onClick: (selections: Set<string>) => {
            listSelections.value = new Set(selections);
            $dialog({
              title: __("Delete automations?"),
              message: __("Are you sure you want to delete these automations?"),
              actions: [
                {
                  label: __("Confirm"),
                  variant: "solid",
                  onClick({ close }: { close: () => void }) {
                    handleDeleteAutomations();
                    close();
                  },
                },
              ],
            });
          },
        },
      ]
    : []),
]);

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === "Automation" && from.name === "Automations") {
    const automationId = to.params.automationId as string;
    setNavigationContext("HDX Automation", listViewRef.value, automationId);
  }
});
onUnmounted(() => removeNavGuard());

const options = computed(() => {
  return {
    doctype: "HDX Automation",
    rowRoute: {
      name: "Automation",
      prop: "automationId",
    },
    selectable: canDelete.value,
    showSelectBanner: canDelete.value,
    selectBannerActions: selectBannerActions.value,
    emptyState: {
      title: "No Automations Found",
    },
  };
});

usePageMeta(() => {
  return {
    title: "Automations",
  };
});
</script>
