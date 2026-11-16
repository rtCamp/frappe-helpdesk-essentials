<!-- New file (no stock equivalent): AI triage sentiment page. -->
<template>
  <div class="flex flex-col h-full">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: __('Sentiment'), route: { name: 'SentimentList' } },
            { label: currentSentimentId, route: { name: 'SentimentDetail' } },
          ]"
        />
      </template>
      <template #right-header>
        <GenericNavigation
          doctype="HDX Triage Sentiment"
          :current-id="currentSentimentId"
          route-name="SentimentDetail"
          id-param="sentimentId"
        />
      </template>
    </LayoutHeader>

    <div v-if="sentiment.data" class="flex flex-1 overflow-hidden">
      <div class="flex-1 overflow-hidden">
        <Tabs
          v-model="tabIndex"
          :tabs="tabs"
          class="flex flex-col h-full [&_[role='tab']]:px-0 [&_[role='tablist']]:px-5 [&_[role='tablist']]:gap-7.5"
        >
          <template #tab-panel="{ tab }: { tab: any }">
            <div class="flex-1 overflow-y-auto px-5 pb-5">
              <div
                v-if="tab.label === __('Detail')"
                class="mt-4 flex flex-col gap-4"
              >
                <div class="flex items-center justify-end">
                  <div v-if="canWrite" class="flex items-center gap-2">
                    <Button
                      v-if="isDirty"
                      :label="__('Discard')"
                      variant="subtle"
                      size="sm"
                      @click="cancelEdit"
                    />
                    <Button
                      :label="__('Save')"
                      variant="solid"
                      size="sm"
                      :disabled="!isDirty"
                      @click="saveSentiment"
                    />
                  </div>
                </div>

                <div
                  class="border border-outline-gray-1 rounded-lg bg-surface-base"
                >
                  <div class="p-4 grid grid-cols-2 gap-x-8 gap-y-5">
                    <div class="flex flex-col gap-1">
                      <FormControl
                        v-if="canWrite"
                        v-model="editData.name"
                        :label="__('Name')"
                        type="text"
                        size="sm"
                        variant="subtle"
                        :disabled="true"
                      />
                      <template v-else>
                        <span class="text-xs text-ink-gray-4">{{
                          __("Name")
                        }}</span>
                        <span class="text-sm font-medium text-ink-gray-8">{{
                          editData.name
                        }}</span>
                      </template>
                    </div>

                    <div class="flex flex-col gap-1">
                      <span class="text-xs text-ink-gray-4">{{
                        __("Icon")
                      }}</span>
                      <IconPicker
                        v-if="canWrite"
                        v-slot="{ togglePopover }"
                        v-model="editData.icon"
                        @update:model-value="markDirty"
                      >
                        <Button
                          size="md"
                          class="w-full text-2xl leading-none !justify-start"
                          :label="editData.icon"
                          @click="togglePopover"
                        />
                      </IconPicker>
                      <span v-else class="text-2xl">{{
                        editData.icon || "-"
                      }}</span>
                    </div>
                  </div>
                </div>
              </div>

              <div
                v-else-if="tab.label === __('Activity')"
                class="mt-4 flex flex-col gap-4"
              >
                <h2 class="text-lg font-semibold text-ink-gray-8">
                  {{ __("Activity") }}
                </h2>

                <div v-if="history.loading" class="flex justify-center mt-10">
                  <LoadingIndicator :scale="5" />
                </div>
                <div
                  v-else-if="!history.data?.length"
                  class="text-ink-gray-4 text-center mt-10 text-sm"
                >
                  {{ __("No activity found") }}
                </div>
                <div
                  v-for="activity in history.data"
                  v-else
                  :key="activity.creation"
                  class="px-2"
                >
                  <HistoryBox :activity="activity" />
                </div>
              </div>
            </div>
          </template>
        </Tabs>
      </div>

      <DocSidebar
        doctype="HDX Triage Sentiment"
        :doc-name="sentiment.data.name"
        :owner="sentiment.data.owner"
        :creation="sentiment.data.creation"
        :modified="sentiment.data.modified"
        :read-only="!canWrite"
      />
    </div>

    <div
      v-else-if="sentiment.loading"
      class="flex items-center justify-center h-full"
    >
      <LoadingIndicator :scale="10" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { LayoutHeader } from "@/components";
import HistoryBox from "@/components/HistoryBox.vue";
import DocSidebar from "@/components/DocSidebar.vue";
import IconPicker from "@/components/EmojiPicker.vue";
import GenericNavigation from "@/components/GenericNavigation.vue";
import { __ } from "@/translation";
import {
  Breadcrumbs,
  Button,
  call,
  createResource,
  FormControl,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { HDX_DOCTYPES } from "@/utils/hdxConstants";
import { parseFrappeErrorMsg } from "@/utils/frappeError";

const props = defineProps<{ sentimentId: string }>();
const { perms } = useHdxPermissions();
const canWrite = computed(
  () => perms.can_write?.includes(HDX_DOCTYPES.TRIAGE_SENTIMENT) ?? false,
);
const currentSentimentId = ref(decodeURIComponent(props.sentimentId));
const tabIndex = ref(0);
const isDirty = ref(false);

const editData = ref({
  name: "",
  icon: "",
});

const sentiment = createResource({
  url: "frappe.client.get",
  params: { doctype: "HDX Triage Sentiment", name: currentSentimentId.value },
  auto: true,
  onSuccess(data) {
    // A load that finishes after the user moved on to another sentiment is ignored.
    if (data?.name !== currentSentimentId.value) return;
    editData.value = {
      name: data.name,
      icon: data.icon || "",
    };
    isDirty.value = false;
  },
});

const history = createResource({
  url: "frappe_helpdesk_extended.common.api.get_doc_history",
  method: "GET",
  params: {
    doctype: "HDX Triage Sentiment",
    docname: currentSentimentId.value,
  },
  auto: true,
});

watch(
  () => props.sentimentId,
  (newId) => {
    currentSentimentId.value = decodeURIComponent(newId);
    sentiment.update({
      params: {
        doctype: "HDX Triage Sentiment",
        name: currentSentimentId.value,
      },
    });
    sentiment.reload();
    history.update({
      params: {
        doctype: "HDX Triage Sentiment",
        docname: currentSentimentId.value,
      },
    });
    history.reload();
    isDirty.value = false;
    tabIndex.value = 0;
  },
);

const tabs = computed(() => [
  { label: __("Detail"), name: "data" },
  { label: __("Activity"), name: "activity" },
]);

function markDirty() {
  isDirty.value = true;
}

function cancelEdit() {
  editData.value = {
    name: sentiment.data.name,
    icon: sentiment.data.icon || "",
  };
  isDirty.value = false;
}

async function saveSentiment() {
  try {
    await call("frappe.client.set_value", {
      doctype: "HDX Triage Sentiment",
      name: sentiment.data.name,
      fieldname: {
        icon: editData.value.icon,
      },
    });

    isDirty.value = false;
    toast.success(__("Sentiment saved"));
    await sentiment.reload();
    history.reload();
  } catch (err: unknown) {
    toast.error(parseFrappeErrorMsg(err));
  }
}
</script>
