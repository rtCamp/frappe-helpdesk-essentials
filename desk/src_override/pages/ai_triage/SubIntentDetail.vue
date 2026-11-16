<!-- New file (no stock equivalent): AI triage sub-intent page. -->
<template>
  <div class="flex flex-col h-full">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: __('Sub Intent'), route: { name: 'SubIntentList' } },
            { label: currentSubIntentId, route: { name: 'SubIntentDetail' } },
          ]"
        />
      </template>
      <template #right-header>
        <GenericNavigation
          doctype="HDX Triage Sub Intent"
          :current-id="currentSubIntentId"
          route-name="SubIntentDetail"
          id-param="subIntentId"
        />
      </template>
    </LayoutHeader>

    <div
      v-if="docWithMeta.data || docWithMeta.loading"
      class="flex flex-1 overflow-hidden"
    >
      <div class="flex-1 overflow-hidden">
        <Tabs
          v-model="tabIndex"
          :tabs="pageTabs"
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
                      :disabled="!isDirty || !isCurrent"
                      @click="() => formViewRef?.submitForm()"
                    />
                  </div>
                </div>

                <div
                  v-if="docWithMeta.loading"
                  class="flex justify-center mt-10"
                >
                  <LoadingIndicator :scale="5" />
                </div>
                <div v-else-if="formViewTabs">
                  <FormView
                    ref="formViewRef"
                    :docname="currentSubIntentId"
                    doctype="HDX Triage Sub Intent"
                    :tabs="formViewTabs"
                    :read-only="!canWrite"
                    :field-config="fieldConfig"
                    :mutate-data="() => docWithMeta.reload()"
                    @change="onFormChange"
                    @submit="onFormSubmit"
                  />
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
        v-if="docWithMeta.data && docMeta?.creation"
        doctype="HDX Triage Sub Intent"
        :doc-name="currentSubIntentId"
        :owner="docMeta.owner || ''"
        :creation="docMeta.creation || ''"
        :modified="docMeta.modified || ''"
        :read-only="!canWrite"
      />
    </div>

    <div v-else class="flex items-center justify-center h-full">
      <LoadingIndicator :scale="10" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { LayoutHeader } from "@/components";
import GenericNavigation from "@/components/GenericNavigation.vue";
import HistoryBox from "@/components/HistoryBox.vue";
import DocSidebar from "@/components/DocSidebar.vue";
import { FormView } from "@/components/form-view";
import type { FieldConfigType } from "@/components/form-view/types";
import { __ } from "@/translation";
import {
  Breadcrumbs,
  Button,
  call,
  createResource,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { HDX_DOCTYPES } from "@/utils/hdxConstants";
import { parseFrappeErrorMsg } from "@/utils/frappeError";

const props = defineProps<{ subIntentId: string }>();
const { perms } = useHdxPermissions();
const canWrite = computed(
  () => perms.can_write?.includes(HDX_DOCTYPES.TRIAGE_SUB_INTENT) ?? false,
);
const currentSubIntentId = ref(decodeURIComponent(props.subIntentId));
const tabIndex = ref(0);
const isDirty = ref(false);
const formViewRef = ref<InstanceType<typeof FormView> | null>(null);

// get_doc_with_meta returns { tabs: Record<string, Field[]> }: field metadata
// with current values, grouped by tab.
const docWithMeta = createResource({
  url: "frappe_helpdesk_extended.common.api.get_doc_with_meta",
  method: "GET",
  params: {
    doctype: "HDX Triage Sub Intent",
    docname: currentSubIntentId.value,
  },
  auto: true,
  onSuccess(data: { name?: string }) {
    // Loads can finish out of order when the user moves between records: a response for another one is
    // replaced by a fresh load of the current one.
    if (String(data?.name) !== currentSubIntentId.value) {
      docWithMeta.reload();
      return;
    }
    isDirty.value = false;
  },
});
const isCurrent = computed(
  () => docWithMeta.data?.name === currentSubIntentId.value,
);

const history = createResource({
  url: "frappe_helpdesk_extended.common.api.get_doc_history",
  method: "GET",
  params: {
    doctype: "HDX Triage Sub Intent",
    docname: currentSubIntentId.value,
  },
  auto: true,
});

watch(
  () => props.subIntentId,
  (newId) => {
    currentSubIntentId.value = decodeURIComponent(newId);
    docWithMeta.update({
      params: {
        doctype: "HDX Triage Sub Intent",
        docname: currentSubIntentId.value,
      },
    });
    docWithMeta.reload();
    history.update({
      params: {
        doctype: "HDX Triage Sub Intent",
        docname: currentSubIntentId.value,
      },
    });
    history.reload();
    isDirty.value = false;
    tabIndex.value = 0;
  },
);

// The first tab shows the other fields in a column with description below them.
const formViewTabs = computed(() => {
  const tabs = isCurrent.value ? docWithMeta.data?.tabs : null;
  if (!tabs) return null;

  const firstTabKey = Object.keys(tabs)[0];

  return {
    ...tabs,
    [firstTabKey]: [
      { label: null, fieldname: "_col_break_1", fieldtype: "Column Break" },
      ...(tabs[firstTabKey] || []).filter(
        (field: { fieldname: string }) => field.fieldname !== "description",
      ),
      { label: null, fieldname: "_sec_break_1", fieldtype: "Section Break" },
      ...(tabs[firstTabKey] || []).filter(
        (field: { fieldname: string }) => field.fieldname === "description",
      ),
    ],
  };
});

// The API copies doc.creation and doc.modified onto every field entry, and
// owner is the value of the "owner" field. The sidebar needs all three.
const docMeta = computed(() => {
  const tabs = docWithMeta.data?.tabs;
  if (!tabs) return null;
  let creation = "";
  let modified = "";
  let owner = "";
  for (const fields of Object.values(tabs) as Record<string, unknown>[][]) {
    for (const field of fields || []) {
      if (!creation && field.creation) creation = String(field.creation);
      if (!modified && field.modified) modified = String(field.modified);
      if (!owner && field.fieldname === "owner")
        owner = String(field.value || "");
      if (creation && modified && owner) break;
    }
    if (creation && modified && owner) break;
  }
  return { creation, modified, owner };
});

const pageTabs = computed(() => [
  { label: __("Detail"), name: "data" },
  { label: __("Activity"), name: "activity" },
]);

// Hide system fields and keep name read-only.
const fieldConfig = computed<FieldConfigType>(() => ({
  creation: { hidden: true },
  modified: { hidden: true },
  modified_by: { hidden: true },
  owner: { hidden: true },
  docstatus: { hidden: true },
  idx: { hidden: true },
  name: { readOnly: true },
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
    if (Object.keys(diff).length > 0) {
      await call("frappe.client.set_value", {
        doctype: "HDX Triage Sub Intent",
        name: currentSubIntentId.value,
        fieldname: diff,
      });
    }

    isDirty.value = false;
    toast.success(__("Sub Intent saved"));
    await docWithMeta.reload();
    history.reload();
  } catch (err: unknown) {
    toast.error(parseFrappeErrorMsg(err));
  }
}
</script>
