<!-- New file (no stock equivalent): AI triage sentiment list. -->
<template>
  <div>
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: __('Sentiment'), route: { name: 'SentimentList' } },
          ]"
        />
      </template>
      <template #right-header>
        <Button
          v-if="canCreate"
          :label="__('New Sentiment')"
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

    <Dialog v-model="showNewDialog" :options="{ title: __('New Sentiment') }">
      <template #body-content>
        <div class="flex flex-col gap-4">
          <FormControl
            v-model="newName"
            :label="__('Name')"
            :required="true"
            type="text"
            :placeholder="__('Enter sentiment name')"
          />

          <IconPicker
            v-slot="{ togglePopover }"
            v-model="newIcon"
            class="flex flex-col gap-1"
          >
            <label class="block text-xs text-ink-gray-5">
              {{ __("Icon") }}
            </label>
            <Button
              size="md"
              class="w-full text-2xl leading-none !justify-start"
              :label="newIcon"
              @click="togglePopover"
            />
          </IconPicker>
        </div>
      </template>
      <template #actions>
        <Button
          variant="solid"
          :label="__('Create')"
          @click="createNewSentiment"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onUnmounted } from "vue";
import { useRouter } from "vue-router";
import { LayoutHeader, ListViewBuilder } from "@/components";
import { __ } from "@/translation";
import IconPicker from "@/components/EmojiPicker.vue";
import {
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
const newIcon = ref("");

const canCreate = computed(
  () => perms.can_create?.includes(HDX_DOCTYPES.TRIAGE_SENTIMENT) ?? false
);

const options = {
  doctype: HDX_DOCTYPES.TRIAGE_SENTIMENT,
  rowRoute: {
    name: "SentimentDetail",
    prop: "sentimentId",
  },
  hideViewControls: false,
  selectable: isManager,
  showSelectBanner: isManager,
};

function handleRowClick(row) {
  router.push({ name: "SentimentDetail", params: { sentimentId: row } });
}

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === "SentimentDetail" && from.name === "SentimentList") {
    const sentimentId = to.params.sentimentId as string;
    setNavigationContext(
      "HDX Triage Sentiment",
      listViewRef.value,
      sentimentId
    );
  }
});
onUnmounted(() => removeNavGuard());

function openNewDialog() {
  newName.value = "";
  newIcon.value = "";
  showNewDialog.value = true;
}

async function createNewSentiment() {
  if (!newName.value) {
    toast.error(__("Please enter a name"));
    return;
  }
  try {
    await call("frappe.client.insert", {
      doc: {
        doctype: "HDX Triage Sentiment",
        name: newName.value,
        icon: newIcon.value,
      },
    });
    showNewDialog.value = false;
    toast.success(__("Sentiment created"));
    listViewRef.value?.reload();
  } catch (err: unknown) {
    toast.error(parseFrappeErrorMsg(err));
  }
}
</script>
