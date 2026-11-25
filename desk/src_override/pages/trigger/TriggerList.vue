<!-- New file (no stock equivalent): trigger list, grouped by category. -->
<template>
  <div class="flex flex-col">
    <LayoutHeader>
      <template #left-header>
        <div class="text-lg font-medium text-ink-gray-9">
          {{ __("Triggers") }}
        </div>
      </template>
      <template #right-header>
        <Button
          v-if="canWrite && canWriteCategory"
          :label="__('Reorder')"
          variant="subtle"
          @click="showReorderModal = true"
        >
          <template #prefix>
            <LucideListOrdered class="h-4 w-4" />
          </template>
        </Button>
        <Dropdown v-if="headerOptions.length" :options="headerOptions">
          <Button :label="__('Create')" variant="solid">
            <template #prefix>
              <LucidePlus class="h-4 w-4" />
            </template>
          </Button>
        </Dropdown>
      </template>
    </LayoutHeader>
    <ListViewBuilder
      ref="listViewRef"
      :options="options"
      @empty-state-action="canCreate && (showNewTriggerModal = true)"
    />
    <NewRuleModal v-model="showNewTriggerModal" kind="trigger" />
    <CategoryModal
      v-model="showCategoryModal"
      v-model:title="category.title"
      :edit="editTitle"
      :category-id="category.id"
      :original-title="originalTitle"
      @success="handleCategorySuccess"
    />
    <MoveToCategoryModal
      v-model="moveToModal"
      :triggers="Array.from(listSelections)"
      @success="handleMoveSuccess"
    />
    <MergeCategoryModal
      v-model="mergeModal"
      :category-title="category.title"
      :category-id="category.id"
      @success="handleMergeSuccess"
    />
    <TriggerReorderModal v-model="showReorderModal" @success="reloadList" />
  </div>
</template>

<script setup lang="ts">
import LayoutHeader from "@/components/LayoutHeader.vue";
import ListViewBuilder from "@/components/ListViewBuilder.vue";
import CategoryModal from "@/components/trigger/CategoryModal.vue";
import MergeCategoryModal from "@/components/trigger/MergeCategoryModal.vue";
import MoveToCategoryModal from "@/components/trigger/MoveToCategoryModal.vue";
import NewRuleModal from "@/components/rules/NewRuleModal.vue";
import TriggerReorderModal from "@/components/trigger/TriggerReorderModal.vue";
import { globalStore } from "@/stores/globalStore";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { capture } from "@/telemetry";
import {
  Button,
  createResource,
  Dropdown,
  toast,
  usePageMeta,
} from "frappe-ui";
import {
  computed,
  h,
  onMounted,
  onUnmounted,
  provide,
  reactive,
  ref,
} from "vue";
import { useRouter } from "vue-router";
import { setNavigationContext } from "@/composables/useGenericNavigation";
import LucideFileText from "~icons/lucide/file-text";
import LucideMerge from "~icons/lucide/merge";
import LucidePlus from "~icons/lucide/plus";
import LucideListOrdered from "~icons/lucide/list-ordered";
import { __ } from "@/translation";

const { $dialog } = globalStore();
const { perms } = useHdxPermissions();
const router = useRouter();

const canWrite = computed(
  () => perms.can_write?.includes("HDX Trigger") ?? false
);
const canCreate = computed(
  () => perms.can_create?.includes("HDX Trigger") ?? false
);
const canDeleteTrigger = computed(
  () => perms.can_delete?.includes("HDX Trigger") ?? false
);

const canCreateCategory = computed(
  () => perms.can_create?.includes("HDX Trigger Category") ?? false
);
const canWriteCategory = computed(
  () => perms.can_write?.includes("HDX Trigger Category") ?? false
);
const canDeleteCategory = computed(
  () => perms.can_delete?.includes("HDX Trigger Category") ?? false
);

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === "Trigger" && from.name === "TriggerList") {
    const triggerId = to.params.triggerId as string;
    setNavigationContext("HDX Trigger", listViewRef.value, triggerId);
  }
});
onUnmounted(() => removeNavGuard());

// Categories without triggers have no rows, so the list gets them separately.
const categories = createResource({
  url: "frappe.client.get_list",
  params: {
    doctype: "HDX Trigger Category",
    fields: ["name", "category_name"],
    limit_page_length: 0,
  },
  auto: true,
});

function reloadList() {
  listViewRef.value?.reload();
  categories.reload();
}

const deleteTriggers = createResource({
  url: "frappe.desk.reportview.delete_items",
});
const deleteCategory = createResource({
  url: "frappe_helpdesk_essentials.rules.api.delete_category",
});

const category = reactive({
  title: "",
  id: "",
});

const originalTitle = ref("");
const listViewRef = ref(null);
const editTitle = ref(false);

const showCategoryModal = ref(false);
const moveToModal = ref(false);
const mergeModal = ref(false);
const showReorderModal = ref(false);

const showNewTriggerModal = ref(false);

const headerOptions = computed(() => [
  ...(canCreate.value
    ? [
        {
          label: __("New Trigger"),
          icon: "lucide-plus",
          onClick: () => {
            showNewTriggerModal.value = true;
          },
        },
      ]
    : []),
  ...(canCreateCategory.value
    ? [
        {
          label: __("New Category"),
          icon: "lucide-folder",
          onClick: () => {
            resetState();
            editTitle.value = false;
            showCategoryModal.value = true;
          },
        },
      ]
    : []),
]);

const groupByActions = computed(() => [
  ...(canWriteCategory.value
    ? [
        {
          label: __("Edit Title"),
          icon: "lucide-edit",
          onClick: (groupedRow) => {
            editTitle.value = true;
            showCategoryModal.value = true;
            category.title = groupedRow.group.label;
            category.id = groupedRow.group.value;
            originalTitle.value = groupedRow.group.label;
          },
        },
      ]
    : []),
  ...(canDeleteCategory.value
    ? [
        {
          label: __("Merge"),
          icon: LucideMerge,
          onClick: (groupedRow) => {
            mergeModal.value = true;
            category.title = groupedRow.group.label;
            category.id = groupedRow.group.value;
          },
        },
      ]
    : []),
  ...(canDeleteCategory.value && canDeleteTrigger.value
    ? [
        {
          label: __("Delete"),
          icon: "lucide-trash-2",
          theme: "red",
          onClick: (groupedRow) => {
            handleCategoryDelete(groupedRow);
          },
        },
      ]
    : []),
]);

// Grouped rows render through CategoryRow, which reads the ticked categories.
provide("tickedCategories", reactive(new Set<string>()));

const listSelections = ref(new Set<string>());
const selectBannerActions = computed(() => [
  ...(canWrite.value
    ? [
        {
          label: __("Move To"),
          icon: "lucide-corner-up-right",
          onClick: (selections: Set<string>) => {
            listSelections.value = new Set(selections);
            moveToModal.value = true;
          },
        },
      ]
    : []),
  ...(canDeleteTrigger.value
    ? [
        {
          label: __("Delete"),
          icon: "lucide-trash-2",
          onClick: (selections: Set<string>) => {
            listSelections.value = new Set(selections);
            $dialog({
              title: __("Delete triggers?"),
              message: __("Are you sure you want to delete these triggers?"),
              actions: [
                {
                  label: __("Confirm"),
                  variant: "solid",
                  onClick({ close }: { close: () => void }) {
                    handleDeleteTriggers();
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

function handleMoveSuccess() {
  listViewRef.value?.reload();
  listViewRef.value?.unselectAll();
  listSelections.value.clear();
  toast.success(__("Triggers moved"));
}

function handleCategorySuccess() {
  reloadList();
  if (!editTitle.value) {
    toast.success(__("Category created"));
    capture("category_created", { data: { category: category.title } });
  } else {
    toast.success(__("Category updated"));
    editTitle.value = false;
  }
  resetState();
}

function handleMergeSuccess() {
  reloadList();
  toast.success(__("Category merged"));
  resetState();
}

function handleCategoryDelete(groupedRow) {
  $dialog({
    title: __("Delete category?"),
    message: __(
      "All triggers in this category will also be deleted. This cannot be undone."
    ),
    actions: [
      {
        label: __("Confirm"),
        variant: "solid",
        onClick({ close }: { close: () => void }) {
          deleteCategory.submit(
            {
              category: groupedRow.group.value,
            },
            {
              onSuccess: () => {
                toast.success(__("Category deleted"));
                reloadList();
                close();
              },
              onError: (err: { messages?: string[]; message?: string }) => {
                toast.error(
                  err?.messages?.[0] ||
                    err?.message ||
                    __("Failed to delete category")
                );
              },
            }
          );
        },
      },
    ],
  });
}

function handleDeleteTriggers() {
  deleteTriggers.submit(
    {
      doctype: "HDX Trigger",
      items: JSON.stringify(Array.from(listSelections.value)),
    },
    {
      onSuccess: () => {
        listViewRef.value?.reload();
        listViewRef.value?.unselectAll();
        listSelections.value?.clear();
        toast.success(__("Triggers deleted"));
      },
    }
  );
}

function resetState() {
  category.title = "";
  category.id = "";
  originalTitle.value = "";
}

const canSelectTriggers = computed(
  () => canWrite.value || canDeleteTrigger.value
);

const options = computed(() => ({
  doctype: "HDX Trigger",
  selectable: canSelectTriggers.value,
  emptyState: {
    hide: !canCreate.value,
    title: __("No Triggers Found"),
    description: canCreate.value
      ? __("Create a new trigger using the Create button.")
      : __("No triggers have been created yet."),
  },
  view: {
    view_type: "group_by",
    group_by_field: "trigger_category",
    label_doc: "HDX Trigger Category",
    label_field: "category_name",
  },
  columnConfig: {
    title: {
      prefix: () => {
        return h(LucideFileText, {
          class: "h-4 w-4 flex-shrink-0 text-ink-gray-6",
        });
      },
    },
  },
  rowRoute: {
    name: "Trigger",
    prop: "triggerId",
  },
  emptyGroups: (
    (categories.data || []) as { name: string; category_name: string }[]
  ).map((category) => ({
    label: category.category_name,
    value: category.name,
  })),
  groupByActions: groupByActions.value,
  showSelectBanner: canSelectTriggers.value,
  selectBannerActions: selectBannerActions.value,
  default_page_length: 100,
}));

onMounted(() => {
  capture("trigger_list_page_viewed");
});

usePageMeta(() => {
  return {
    title: __("Triggers"),
  };
});
</script>
