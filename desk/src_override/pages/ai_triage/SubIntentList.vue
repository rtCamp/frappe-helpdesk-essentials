<!-- New file (no stock equivalent): AI triage sub-intent list. -->
<template>
  <div>
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: __('Sub-intent'), route: { name: 'SubIntentList' } },
          ]"
        />
      </template>
      <template #right-header>
        <Button
          v-if="canCreate"
          :label="__('New Sub-intent')"
          theme="gray"
          variant="solid"
          @click="openNewDialog"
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
      @row-click="handleRowClick"
      @empty-state-action="canCreate && openNewDialog()"
    />

    <Dialog v-model="showNewDialog" :options="{ title: __('New Sub-intent') }">
      <template #body-content>
        <div class="flex flex-col gap-4">
          <FormControl
            v-model="newName"
            :label="__('Title')"
            type="text"
            :required="true"
            :placeholder="__('Enter sub-intent title')"
          />

          <FormControl
            v-model="newDescription"
            :label="__('Description')"
            type="textarea"
            :placeholder="__('Enter sub-intent description')"
          />
        </div>
      </template>
      <template #actions>
        <Button
          variant="solid"
          :label="__('Create')"
          @click="createNewSubIntent"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, h, onUnmounted } from "vue";
import { useRouter } from "vue-router";
import { LayoutHeader, ListViewBuilder } from "@/components";
import { __ } from "@/translation";
import {
  Badge,
  Breadcrumbs,
  Button,
  call,
  Dialog,
  FormControl,
  toast,
} from "frappe-ui";
import { useAuthStore } from "@/stores/auth";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import LucidePlus from "~icons/lucide/plus";
import { HDX_DOCTYPES } from "@/utils/hdxConstants";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { setNavigationContext } from "@/composables/useGenericNavigation";

const router = useRouter();
const listViewRef = ref<InstanceType<typeof ListViewBuilder> | null>(null);
const { isManager } = useAuthStore();
const { perms } = useHdxPermissions();
const showNewDialog = ref(false);
const newName = ref("");
const newDescription = ref("");

const canCreate = computed(
  () => perms.can_create?.includes(HDX_DOCTYPES.TRIAGE_SUB_INTENT) ?? false,
);

const options = {
  doctype: HDX_DOCTYPES.TRIAGE_SUB_INTENT,
  rowRoute: {
    name: "SubIntentDetail",
    prop: "subIntentId",
  },
  columnConfig: {
    enabled: {
      custom: ({ item }) => {
        const enabled = Boolean(item);
        return h("div", {}, [
          h(Badge, {
            label: enabled ? __("Enabled") : __("Disabled"),
            theme: enabled ? "green" : "gray",
            variant: "subtle",
          }),
        ]);
      },
    },
  },
  hideViewControls: false,
  selectable: isManager,
  showSelectBanner: isManager,
};

function handleRowClick(row) {
  router.push({ name: "SubIntentDetail", params: { subIntentId: row } });
}

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === "SubIntentDetail" && from.name === "SubIntentList") {
    const subIntentId = to.params.subIntentId as string;
    setNavigationContext(
      "HDX Triage Sub Intent",
      listViewRef.value,
      subIntentId,
    );
  }
});
onUnmounted(() => removeNavGuard());

function openNewDialog() {
  newName.value = "";
  newDescription.value = "";
  showNewDialog.value = true;
}

async function createNewSubIntent() {
  if (!newName.value) {
    toast.error(__("Please enter a title."));
    return;
  }
  try {
    await call("frappe.client.insert", {
      doc: {
        doctype: "HDX Triage Sub Intent",
        title: newName.value,
        description: newDescription.value,
      },
    });
    showNewDialog.value = false;
    toast.success(__("Sub-intent created"));
    listViewRef.value?.reload();
  } catch (err: unknown) {
    toast.error(parseFrappeErrorMsg(err));
  }
}
</script>
