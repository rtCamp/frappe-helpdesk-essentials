<!-- New file (no stock equivalent): HDX Settings page, a meta-driven form with an activity tab. -->
<template>
  <div class="flex flex-col h-full">
    <LayoutHeader>
      <template #left-header>
        <div class="flex items-center gap-2">
          <LucideSettings class="size-4 text-ink-gray-4" />
          <span class="text-lg font-medium text-ink-gray-9">{{
            __("Extended Settings")
          }}</span>
        </div>
      </template>
      <template #right-header>
        <div v-if="canWrite" class="flex items-center gap-2">
          <Button
            v-if="isDirty"
            :label="__('Discard')"
            variant="subtle"
            @click="cancelEdit"
          />
          <Button
            :label="__('Save')"
            variant="solid"
            :disabled="!isDirty"
            @click="() => formViewRef?.submitForm()"
          />
        </div>
      </template>
    </LayoutHeader>

    <div
      v-if="docWithMeta.loading"
      class="flex items-center justify-center flex-1"
    >
      <LoadingIndicator :scale="5" />
    </div>

    <div v-else-if="formViewTabs" class="flex-1 overflow-y-auto">
      <Tabs
        v-model="tabIndex"
        :tabs="pageTabs"
        class="flex flex-col h-full [&_[role='tab']]:px-0 [&_[role='tablist']]:px-6 [&_[role='tablist']]:gap-7.5 [&_[role='tabpanel'][data-state='active']]:flex-1 [&_[role='tabpanel'][data-state='active']]:min-h-0 [&_[role='tabpanel'][data-state='active']]:overflow-y-auto"
      >
        <template #tab-panel="{ tab }: { tab: any }">
          <div v-if="tab.name === 'settings'" class="p-4">
            <div class="border border-outline-gray-1 rounded-lg p-4">
              <FormView
                ref="formViewRef"
                :docname="HDX_DOCTYPES.SETTINGS"
                :doctype="HDX_DOCTYPES.SETTINGS"
                :tabs="formViewTabs"
                :read-only="!canWrite"
                :field-config="fieldConfig"
                tab-body-class-name="border-none"
                :mutate-data="() => docWithMeta.reload()"
                @change="onFormChange"
                @submit="onFormSubmit"
              />
            </div>
          </div>

          <div v-else-if="tab.name === 'activity'" class="p-4">
            <div v-if="history.loading" class="flex justify-center mt-10">
              <LoadingIndicator :scale="5" />
            </div>
            <div
              v-else-if="!history.data?.length"
              class="text-ink-gray-4 text-center mt-10 text-sm"
            >
              {{ __("No activity found") }}
            </div>
            <div v-else class="mt-2">
              <div
                v-for="(activity, i) in history.data"
                :key="activity.creation"
                class="grid grid-cols-[30px_minmax(auto,_1fr)] gap-4"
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
                    <DotIcon class="text-ink-gray-5 absolute left-[7.5px]" />
                  </div>
                </div>
                <div class="mb-4">
                  <HistoryBox :activity="activity" />
                </div>
              </div>
            </div>
          </div>
        </template>
      </Tabs>
    </div>

    <div v-else class="flex items-center justify-center flex-1">
      <div class="text-ink-gray-4 text-sm">
        {{ __("Could not load settings") }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import { LayoutHeader } from "@/components";
import HistoryBox from "@/components/HistoryBox.vue";
import { FormView } from "@/components/form-view";
import type { Field, FieldConfigType } from "@/components/form-view/types";
import { DotIcon } from "@/components/icons";
import { __ } from "@/translation";
import {
  Button,
  call,
  createResource,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import LucideSettings from "~icons/lucide/settings";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { HDX_DOCTYPES } from "@/utils/hdxConstants";
import { parseFrappeErrorMsg } from "@/utils/frappeError";

const { perms, reload: reloadHdxPermissions } = useHdxPermissions();
const canWrite = computed(
  () => perms.can_write?.includes("HDX Settings") ?? false,
);
const tabIndex = ref(0);
const isDirty = ref(false);
const formViewRef = ref<InstanceType<typeof FormView> | null>(null);

// HDX Settings is a Single doctype, so its docname is the doctype name.
const docWithMeta = createResource({
  url: "frappe_helpdesk_essentials.common.api.get_doc_with_meta",
  method: "GET",
  params: {
    doctype: HDX_DOCTYPES.SETTINGS,
    docname: HDX_DOCTYPES.SETTINGS,
  },
  auto: true,
  onSuccess() {
    isDirty.value = false;
  },
});

const history = createResource({
  url: "frappe_helpdesk_essentials.common.api.get_doc_history",
  method: "GET",
  params: {
    doctype: HDX_DOCTYPES.SETTINGS,
    docname: HDX_DOCTYPES.SETTINGS,
  },
  auto: true,
});

const formViewTabs = computed(() => docWithMeta.data?.tabs || null);

const pageTabs = computed(() => [
  { label: __("Settings"), name: "settings" },
  { label: __("Activity"), name: "activity" },
]);

const fieldConfig = computed<FieldConfigType>(() => ({
  creation: { hidden: true },
  modified: { hidden: true },
  modified_by: { hidden: true },
  owner: { hidden: true },
  docstatus: { hidden: true },
  idx: { hidden: true },
  name: { hidden: true },
}));

const onFormChange = (values: Record<string, unknown> | null) => {
  isDirty.value = !!values;
};

const onFormSubmit = async (diff: Record<string, unknown>) => {
  await persist(diff);
};

const cancelEdit = () => {
  formViewRef.value?.resetForm();
  isDirty.value = false;
};

async function persist(diff: Record<string, unknown>) {
  try {
    await call("frappe.client.set_value", {
      doctype: HDX_DOCTYPES.SETTINGS,
      name: HDX_DOCTYPES.SETTINGS,
      fieldname: diff,
    });
    // Apply the saved diff to the loaded doc so the form baseline updates
    // without a full reload.
    if (docWithMeta.data?.tabs) {
      const tabs = docWithMeta.data.tabs as Record<string, Field[]>;
      for (const [, fields] of Object.entries(tabs)) {
        for (const field of fields || []) {
          if (
            field &&
            typeof field.fieldname === "string" &&
            Object.prototype.hasOwnProperty.call(diff, field.fieldname)
          ) {
            field.value = diff[field.fieldname];
          }
        }
      }
    }

    formViewRef.value?.resetForm();
    isDirty.value = false;
    toast.success(__("Settings saved"));
    history.reload();
    // Switching AI triage on or off changes which pages and sections the UI offers.
    reloadHdxPermissions();
  } catch (error) {
    toast.error(parseFrappeErrorMsg(error, __("Failed to save settings")));
  }
}
</script>
