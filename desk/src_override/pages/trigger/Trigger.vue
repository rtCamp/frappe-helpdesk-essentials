<!-- New file (no stock equivalent): trigger editor page. -->
<template>
  <div class="flex flex-col h-full">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs :items="breadcrumbs" class="-ml-0.5" />
      </template>
      <template #right-header>
        <GenericNavigation
          doctype="HDX Trigger"
          :current-id="currentTriggerId"
          route-name="Trigger"
          id-param="triggerId"
        />
        <Dropdown :options="deleteOptions">
          <Button variant="ghost" icon="more-horizontal" />
        </Dropdown>
      </template>
    </LayoutHeader>

    <div v-if="trigger.loading" class="flex-1 flex items-center justify-center">
      <LoadingIndicator :scale="10" />
    </div>

    <div v-else-if="trigger.data" class="flex flex-1 overflow-hidden">
      <div class="flex-1 overflow-hidden">
        <Tabs
          v-model="tabIndex"
          :tabs="tabs"
          class="flex flex-col h-full [&_[role='tab']]:px-0 [&_[role='tablist']]:px-5 [&_[role='tablist']]:gap-7.5"
        >
          <template #tab-panel="{ tab }: { tab: any }">
            <div
              class="flex-1 min-h-0 flex flex-col"
              :class="
                tab.label === __('Details')
                  ? 'overflow-hidden pb-4'
                  : 'overflow-y-auto pb-8'
              "
            >
              <div
                v-if="tab.label === __('Details')"
                class="flex flex-col flex-1 min-h-0"
              >
                <div
                  class="md:mx-5 md:my-4 flex items-center justify-between mx-6 mb-4 !mt-4"
                >
                  <div
                    class="flex h-8 items-center text-lg font-semibold text-ink-gray-8"
                  >
                    {{ __("Details") }}
                  </div>
                  <div class="flex items-center gap-2">
                    <Button
                      v-if="canWrite && isDirty"
                      :label="__('Discard')"
                      @click="handleDiscard"
                    />
                    <Button
                      v-if="canWrite"
                      :label="__('Save')"
                      variant="solid"
                      :loading="isSaving"
                      :disabled="!isDirty || loadedId !== currentTriggerId"
                      @click="handleSave"
                    />
                  </div>
                </div>
                <div class="md:mx-5 mx-6 flex flex-col flex-1 min-h-0">
                  <!-- The card scrolls on its own so expanding sections never grow the page. -->
                  <div
                    class="border border-outline-gray-1 rounded-lg bg-surface-base flex flex-col flex-1 min-h-0 overflow-y-auto"
                  >
                    <button
                      type="button"
                      class="w-full flex items-center justify-between px-5 py-3 hover:bg-surface-gray-1 transition-colors"
                      :class="{
                        'border-b border-outline-gray-1': sectionOpen.details,
                      }"
                      @click="sectionOpen.details = !sectionOpen.details"
                    >
                      <span class="text-sm font-semibold text-ink-gray-7">{{
                        __("Trigger Details")
                      }}</span>
                      <FeatherIcon
                        name="chevron-down"
                        class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
                        :class="{ 'rotate-180': sectionOpen.details }"
                      />
                    </button>

                    <div
                      v-show="sectionOpen.details"
                      class="p-5 flex flex-col gap-4"
                    >
                      <div class="flex flex-col gap-1">
                        <label class="text-xs text-ink-gray-4">
                          {{ __("Trigger Name") }}
                          <span class="text-ink-red-6">*</span>
                        </label>
                        <FormControl
                          v-model="form.trigger_name"
                          type="text"
                          size="sm"
                          variant="subtle"
                          :placeholder="__('Trigger name')"
                          :disabled="!canWrite"
                          @input="markDirty"
                        />
                      </div>

                      <div class="flex flex-col gap-1">
                        <label class="text-xs text-ink-gray-4">
                          {{ __("Description") }}
                        </label>
                        <FormControl
                          v-model="form.description"
                          type="textarea"
                          size="sm"
                          variant="subtle"
                          :placeholder="__('Optional description')"
                          :rows="2"
                          :disabled="!canWrite"
                          @input="markDirty"
                        />
                      </div>

                      <div class="flex flex-col gap-1">
                        <label class="text-xs text-ink-gray-4">
                          {{ __("Category") }}
                          <span class="text-ink-red-6">*</span>
                        </label>
                        <Link
                          v-model="form.trigger_category"
                          doctype="HDX Trigger Category"
                          :placeholder="__('Select category')"
                          :page-length="20"
                          :disabled="!canWrite"
                          @update:model-value="markDirty"
                        />
                      </div>

                      <div class="flex items-center gap-2">
                        <FormControl
                          v-model="form.disabled"
                          type="checkbox"
                          :disabled="!canWrite"
                          @change="markDirty"
                        />
                        <label
                          class="text-sm font-medium text-ink-gray-7"
                          :class="
                            canWrite ? 'cursor-pointer' : 'cursor-default'
                          "
                          @click="
                            if (canWrite) {
                              form.disabled = !form.disabled;
                              markDirty();
                            }
                          "
                        >
                          {{ __("Disable") }}
                        </label>
                      </div>
                    </div>

                    <div class="border-t border-outline-gray-1" />

                    <button
                      type="button"
                      class="w-full flex items-center justify-between px-5 py-3 hover:bg-surface-gray-1 transition-colors"
                      :class="{
                        'border-b border-outline-gray-1':
                          sectionOpen.conditions,
                      }"
                      @click="sectionOpen.conditions = !sectionOpen.conditions"
                    >
                      <span class="text-sm font-semibold text-ink-gray-7">{{
                        __("Conditions")
                      }}</span>
                      <FeatherIcon
                        name="chevron-down"
                        class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
                        :class="{ 'rotate-180': sectionOpen.conditions }"
                      />
                    </button>
                    <div
                      v-show="sectionOpen.conditions"
                      class="p-5 flex flex-col gap-5"
                    >
                      <p class="text-sm text-ink-gray-4">
                        {{
                          __(
                            "Conditions that must be met for the trigger to run.",
                          )
                        }}
                      </p>

                      <div class="flex flex-col gap-2">
                        <div class="text-sm font-medium text-ink-gray-7">
                          {{ __("Meet ALL of the following") }}
                        </div>
                        <TriggerConditionsSection
                          :conditions="form.meet_all"
                          conjunction="and"
                          :read-only="!canWrite"
                          @change="markDirty"
                          @update:conditions="form.meet_all = $event"
                        />
                      </div>

                      <div class="flex flex-col gap-2">
                        <div class="text-sm font-medium text-ink-gray-7">
                          {{ __("Meet ANY of the following") }}
                        </div>
                        <TriggerConditionsSection
                          :conditions="form.meet_any"
                          conjunction="or"
                          :read-only="!canWrite"
                          @change="markDirty"
                          @update:conditions="form.meet_any = $event"
                        />
                      </div>
                    </div>

                    <div class="border-t border-outline-gray-1" />

                    <button
                      type="button"
                      class="w-full flex items-center justify-between px-5 py-3 hover:bg-surface-gray-1 transition-colors"
                      :class="{
                        'border-b border-outline-gray-1': sectionOpen.actions,
                      }"
                      @click="sectionOpen.actions = !sectionOpen.actions"
                    >
                      <span class="text-sm font-semibold text-ink-gray-7">{{
                        __("Actions")
                      }}</span>
                      <FeatherIcon
                        name="chevron-down"
                        class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
                        :class="{ 'rotate-180': sectionOpen.actions }"
                      />
                    </button>
                    <div
                      v-show="sectionOpen.actions"
                      class="p-5 flex flex-col gap-3"
                    >
                      <TriggerActionsSection
                        :actions="form.actions"
                        :read-only="!canWrite"
                        @update:actions="form.actions = $event"
                      />
                    </div>
                  </div>
                </div>
              </div>

              <div
                v-else-if="tab.label === __('Activity')"
                class="flex flex-col"
              >
                <div
                  class="md:mx-5 md:my-4 flex items-center justify-between mx-6 mb-4 !mt-4"
                >
                  <div
                    class="flex h-8 items-center text-lg font-semibold text-ink-gray-8"
                  >
                    {{ __("Activity") }}
                  </div>
                </div>

                <div v-if="history.loading" class="flex justify-center mt-10">
                  <LoadingIndicator :scale="5" />
                </div>
                <div
                  v-else-if="!history.data?.length"
                  class="text-ink-gray-4 text-center mt-10 text-sm"
                >
                  {{ __("No activity found") }}
                </div>
                <div v-else class="mt-1">
                  <div
                    v-for="(activity, i) in history.data"
                    :key="activity.creation"
                    class="w-full px-6 md:px-5 grid grid-cols-[30px_minmax(auto,_1fr)] gap-2 sm:gap-4"
                  >
                    <div
                      class="relative flex justify-center after:absolute after:left-[50%] after:top-2 after:-z-10 after:border-l after:border-outline-gray-1"
                      :class="[
                        i !== history.data.length - 1
                          ? 'after:h-full'
                          : 'after:h-4',
                      ]"
                    >
                      <div
                        class="z-1 flex h-7 w-7 items-center justify-center rounded-full bg-surface-base"
                      >
                        <DotIcon
                          class="text-ink-gray-5 absolute left-[7.5px]"
                        />
                      </div>
                    </div>
                    <div class="mb-4">
                      <HistoryBox :activity="activity" />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </template>
        </Tabs>
      </div>

      <DocSidebar
        doctype="HDX Trigger"
        :doc-name="trigger.data.name"
        :owner="trigger.data.owner"
        :creation="trigger.data.creation"
        :modified="trigger.data.modified"
        :read-only="!canWrite"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { useHdxPermissions } from "@/stores/hdxPermissions";
import LayoutHeader from "@/components/LayoutHeader.vue";
import HistoryBox from "@/components/HistoryBox.vue";
import DocSidebar from "@/components/DocSidebar.vue";
import TriggerActionsSection from "@/components/trigger/TriggerActionsSection.vue";
import TriggerConditionsSection from "@/components/trigger/TriggerConditionsSection.vue";
import { ActivityIcon, DetailsIcon, DotIcon } from "@/components/icons";
import { Link } from "@/components";
import { globalStore } from "@/stores/globalStore";
import GenericNavigation from "@/components/GenericNavigation.vue";
import { __ } from "@/translation";
import {
  Breadcrumbs,
  Button,
  call,
  createResource,
  Dropdown,
  FeatherIcon,
  FormControl,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import { computed, nextTick, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";

const props = defineProps({
  triggerId: {
    type: String,
    required: true,
  },
});

const router = useRouter();
const { $dialog } = globalStore();
const { perms } = useHdxPermissions();

const canWrite = computed(
  () => perms.can_write?.includes("HDX Trigger") ?? false,
);
const canDelete = computed(
  () => perms.can_delete?.includes("HDX Trigger") ?? false,
);

const isDirty = ref(false);
const isSaving = ref(false);
const tabIndex = ref(0);
const currentTriggerId = ref(decodeURIComponent(props.triggerId));
// The trigger the form holds. Loads can finish out of order when the user moves between triggers, so a
// response for another trigger is ignored, and saving waits until the form holds the current one.
const loadedId = ref<string | null>(null);

const currentTriggerData = computed(() =>
  trigger.data?.name === currentTriggerId.value ? trigger.data : null,
);

const sectionOpen = reactive({
  details: true,
  conditions: false,
  actions: false,
});

const deleteTrigger = createResource({ url: "frappe.client.delete" });

interface ActionItem {
  category: string;
  sub_category: string;
  value: string;
  subject: string;
  message: string;
}

interface TriggerData {
  name?: string;
  trigger_name?: string;
  description?: string;
  trigger_category?: string;
  disabled?: boolean;
  meet_all?: unknown[];
  meet_any?: unknown[];
  actions?: ActionItem[];
  owner?: string;
  creation?: string;
  modified?: string;
  _user_tags?: string;
}

interface FrappeError {
  messages?: string[];
  message?: string;
}

const form = reactive({
  trigger_name: "",
  description: "",
  trigger_category: "",
  disabled: false as boolean,
  meet_all: [] as unknown[],
  meet_any: [] as unknown[],
  actions: [] as ActionItem[],
});

const trigger = createResource({
  url: "frappe.client.get",
  params: { doctype: "HDX Trigger", name: currentTriggerId.value },
  auto: true,
  onSuccess(data: TriggerData) {
    if (data?.name === currentTriggerId.value) populateForm(data);
  },
  onError(err: FrappeError) {
    toast.error(
      err?.messages?.[0] || err?.message || __("Failed to load trigger"),
    );
  },
});

const history = createResource({
  url: "frappe_helpdesk_extended.common.api.get_doc_history",
  method: "GET",
  params: { doctype: "HDX Trigger", docname: currentTriggerId.value },
  auto: true,
});

watch(
  () => props.triggerId,
  (newId) => {
    currentTriggerId.value = decodeURIComponent(newId);
    loadedId.value = null;
    trigger.update({
      params: { doctype: "HDX Trigger", name: currentTriggerId.value },
    });
    trigger.reload();
    history.update({
      params: { doctype: "HDX Trigger", docname: currentTriggerId.value },
    });
    history.reload();
    isDirty.value = false;
    tabIndex.value = 0;
  },
);

function populateForm(data: TriggerData) {
  form.trigger_name = data.trigger_name || "";
  form.description = data.description || "";
  form.trigger_category = data.trigger_category || "";
  form.disabled = !!data.disabled;
  const parseMeetField = (value: unknown) => {
    if (!value) return [];
    if (typeof value === "string") {
      try {
        const parsed = JSON.parse(value);
        return Array.isArray(parsed) ? parsed : [];
      } catch {
        return [];
      }
    }
    return Array.isArray(value) ? value : [];
  };
  form.meet_all = parseMeetField(data.meet_all);
  form.meet_any = parseMeetField(data.meet_any);
  form.actions = (data.actions || []).map((action: ActionItem) => ({
    ...action,
  }));
  loadedId.value = data.name ?? null;
  nextTick(() => {
    isDirty.value = false;
  });
}

// FormControl v-model inside TriggerActionsSection does not reliably emit
// native change events, so watch the actions deeply instead.
watch(
  () => form.actions,
  () => markDirty(),
  { deep: true },
);

function markDirty() {
  isDirty.value = true;
}

const REQUIRES_MESSAGE = new Set(["_autoreply", "_add_comment"]);

function validateActions(actions: typeof form.actions): string | null {
  for (const action of actions) {
    if (action.sub_category && REQUIRES_MESSAGE.has(action.sub_category)) {
      const stripped = (action.message || "").replace(/<[^>]*>/g, "").trim();
      if (!stripped) {
        return action.sub_category === "_autoreply"
          ? __("Autoreply message cannot be empty")
          : __("Comment body cannot be empty");
      }
    }
    if (
      action.category === "Notify By" &&
      action.sub_category &&
      action.value
    ) {
      const stripped = (action.message || "").replace(/<[^>]*>/g, "").trim();
      if (!stripped) {
        return __("Notification message cannot be empty");
      }
      if (!(action.subject || "").trim()) {
        return __("Notification subject cannot be empty");
      }
    }
  }
  return null;
}

async function handleSave() {
  if (loadedId.value !== currentTriggerId.value) return;
  if (!form.trigger_name) {
    toast.error(__("Trigger name is required"));
    return;
  }
  if (!form.trigger_category) {
    toast.error(__("Category is required"));
    return;
  }

  const actionError = validateActions(form.actions);
  if (actionError) {
    // Actions starts collapsed; open it so the error is visible.
    sectionOpen.actions = true;
    toast.error(actionError);
    return;
  }

  try {
    isSaving.value = true;
    const doc = await call("frappe.client.get", {
      doctype: "HDX Trigger",
      name: currentTriggerId.value,
    });

    doc.trigger_name = form.trigger_name;
    doc.description = form.description;
    doc.trigger_category = form.trigger_category;
    doc.disabled = form.disabled;
    doc.meet_all = JSON.stringify(form.meet_all);
    doc.meet_any = JSON.stringify(form.meet_any);
    doc.actions = form.actions.map((action) => ({
      doctype: "HDX Trigger Action",
      category: action.category || "",
      sub_category: action.sub_category || "",
      value: action.value || "",
      subject: action.subject || "",
      message: action.message || "",
    }));

    await call("frappe.client.save", { doc });
    await trigger.reload();
    history.reload();
    toast.success(__("Trigger saved"));
  } catch (err: unknown) {
    const error = err as FrappeError;
    toast.error(
      error?.messages?.[0] || error?.message || __("Failed to save trigger"),
    );
  } finally {
    isSaving.value = false;
  }
}

function handleDiscard() {
  if (!isDirty.value) return;
  $dialog({
    title: __("Discard changes?"),
    message: __("Are you sure you want to discard unsaved changes?"),
    actions: [
      {
        label: __("Discard"),
        variant: "solid",
        theme: "red",
        onClick({ close }: { close: () => void }) {
          if (trigger.data?.name === currentTriggerId.value)
            populateForm(trigger.data);
          close();
        },
      },
    ],
  });
}

function handleDelete() {
  $dialog({
    title: __("Delete Trigger"),
    message: __("Are you sure you want to delete this trigger?"),
    actions: [
      {
        label: __("Delete"),
        variant: "solid",
        theme: "red",
        onClick({ close }: { close: () => void }) {
          deleteTrigger.submit(
            { doctype: "HDX Trigger", name: currentTriggerId.value },
            {
              onSuccess() {
                toast.success(__("Trigger deleted"));
                router.push({ name: "TriggerList" });
              },
              onError(err: FrappeError) {
                const msg =
                  err?.messages?.[0] ||
                  err?.message ||
                  __("Failed to delete trigger");
                toast.error(msg);
              },
            },
          );
          close();
        },
      },
    ],
  });
}

const deleteOptions = computed(() => [
  ...(canDelete.value
    ? [
        {
          label: __("Delete"),
          icon: "trash-2",
          onClick: handleDelete,
        },
      ]
    : []),
]);

const tabs = computed(() => [
  { label: __("Details"), name: "details", icon: DetailsIcon },
  { label: __("Activity"), name: "activity", icon: ActivityIcon },
]);

const breadcrumbs = computed(() => [
  {
    label: __("Triggers"),
    route: { name: "TriggerList" },
  },
  {
    label: currentTriggerData.value?.trigger_name || currentTriggerId.value,
    route: { name: "Trigger", params: { triggerId: currentTriggerId.value } },
  },
]);
</script>
