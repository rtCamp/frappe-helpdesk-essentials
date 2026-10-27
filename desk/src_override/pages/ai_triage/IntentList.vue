<!-- New file (no stock equivalent): AI triage intent list. -->
<template>
  <div>
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[{ label: __('Intent'), route: { name: 'IntentList' } }]"
        />
      </template>
      <template #right-header>
        <Button
          v-if="canCreate"
          :label="__('New Intent')"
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

    <Dialog v-model="showNewDialog" :options="{ title: __('New Intent') }">
      <template #body-content>
        <div class="flex flex-col gap-4">
          <FormControl
            v-model="newIntentName"
            :label="__('Title')"
            :required="true"
            type="text"
            :placeholder="__('Enter intent title')"
          />
          <FormControl
            v-model="newIntentDescription"
            :label="__('Description')"
            type="textarea"
            :placeholder="__('Enter intent description')"
          />
        </div>
      </template>
      <template #actions>
        <Button
          variant="solid"
          :label="__('Create')"
          @click="createNewIntent"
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
import { useHdxPermissions } from "@/stores/hdxPermissions";
import LucidePlus from "~icons/lucide/plus";
import { HDX_DOCTYPES } from "@/utils/hdxConstants";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { setNavigationContext } from "@/composables/useGenericNavigation";

const router = useRouter();
const listViewRef = ref<InstanceType<typeof ListViewBuilder> | null>(null);
const { perms } = useHdxPermissions();
const showNewDialog = ref(false);
const newIntentName = ref("");
const newIntentDescription = ref("");

const canCreate = computed(
  () => perms.can_create?.includes(HDX_DOCTYPES.TRIAGE_INTENT) ?? false
);
const canDelete = computed(
  () => perms.can_delete?.includes(HDX_DOCTYPES.TRIAGE_INTENT) ?? false
);
const options = {
  doctype: HDX_DOCTYPES.TRIAGE_INTENT,
  rowRoute: {
    name: "IntentDetail",
    prop: "intentId",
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
  selectable: canDelete,
  showSelectBanner: canDelete,
};

function handleRowClick(row) {
  router.push({ name: "IntentDetail", params: { intentId: row } });
}

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === "IntentDetail" && from.name === "IntentList") {
    const intentId = to.params.intentId as string;
    setNavigationContext("HDX Triage Intent", listViewRef.value, intentId);
  }
});
onUnmounted(() => removeNavGuard());

function openNewDialog() {
  newIntentName.value = "";
  newIntentDescription.value = "";
  showNewDialog.value = true;
}

async function createNewIntent() {
  if (!newIntentName.value) {
    toast.error(__("Please enter a title"));
    return;
  }
  try {
    await call("frappe.client.insert", {
      doc: {
        doctype: "HDX Triage Intent",
        title: newIntentName.value,
        description: newIntentDescription.value,
      },
    });
    showNewDialog.value = false;
    toast.success(__("Intent created"));
    listViewRef.value?.reload();
  } catch (err: unknown) {
    toast.error(parseFrappeErrorMsg(err));
  }
}
</script>
