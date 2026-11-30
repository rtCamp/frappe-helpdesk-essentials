<!-- New file (no stock equivalent): page of one AI triage intent, sub-intent or sentiment. -->
<template>
  <div class="flex flex-col h-full">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: page.label, route: { name: page.list } },
            { label: docname },
          ]"
        />
      </template>
      <template #right-header>
        <GenericNavigation
          :doctype="doctype"
          :current-id="docname"
          :route-name="page.route"
          :id-param="page.param"
        />
      </template>
    </LayoutHeader>

    <div v-if="doc" class="flex flex-1 overflow-hidden">
      <Tabs
        v-model="tabIndex"
        :tabs="tabs"
        size="md"
        class="flex-1 flex flex-col h-full [&_[role='tablist']]:!bg-surface-base [&_[role='tablist']]:px-5 [&_[role='tablist']]:py-1.5 max-sm:[&_[role='tablist']]:px-3 [&_[role='tabpanel'][data-state='active']]:flex [&_[role='tabpanel'][data-state='active']]:flex-1 [&_[role='tabpanel'][data-state='active']]:min-h-0 [&_[role='tabpanel'][data-state='active']]:flex-col"
      >
        <template #tab-panel="{ tab }: { tab: { value: string } }">
          <div
            v-if="tab.value === 'details'"
            class="flex-1 overflow-y-auto px-5 pb-5 mt-4 flex flex-col gap-4"
          >
            <div v-if="canWrite" class="flex justify-end gap-2">
              <Button
                v-if="isDirty"
                :label="__('Discard')"
                variant="subtle"
                size="sm"
                @click="discard"
              />
              <Button
                :label="__('Save')"
                variant="solid"
                size="sm"
                :loading="saving"
                :disabled="!isDirty"
                @click="save(page.saved)"
              />
            </div>
            <div class="border border-outline-gray-1 rounded-6 p-4">
              <FormLayout v-model:doc="values" :layout="layout" />
            </div>
          </div>
          <div v-else class="flex flex-col flex-1 min-h-0">
            <DocActivity :doctype="doctype" :docname="docname" />
          </div>
        </template>
      </Tabs>

      <DocSidebar
        :owner="doc.owner"
        :creation="doc.creation"
        :modified="doc.modified"
      />
    </div>

    <div v-else class="flex items-center justify-center h-full">
      <LoadingIndicator :scale="10" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Breadcrumbs, Button, LoadingIndicator, Tabs } from "frappe-ui";
import { FormLayout } from "@framework/ui";
import { LayoutHeader } from "@/components";
import DocActivity from "@/components/rules/DocActivity.vue";
import DocSidebar from "@/components/DocSidebar.vue";
import EmojiPicker from "@/components/EmojiPicker.vue";
import GenericNavigation from "@/components/GenericNavigation.vue";
import { __ } from "@/translation";
import { TRIAGE_PAGES, type TriageDoctype } from "./triagePages";
import { useDocForm } from "./useDocForm";

const props = defineProps<{ doctype: TriageDoctype; docname: string }>();

const page = computed(() => TRIAGE_PAGES[props.doctype]);

const { doc, values, layout, canWrite, isDirty, saving, save, discard } =
  useDocForm({
    doctype: () => props.doctype,
    docname: () => props.docname,
    // A sentiment's icon is an emoji.
    decorate: (field) =>
      field.fieldname === "icon" && props.doctype === "HDX Triage Sentiment"
        ? { component: EmojiPicker }
        : undefined,
  });

const tabIndex = ref("details");
watch(
  () => props.docname,
  () => (tabIndex.value = "details")
);

const tabs = [
  { label: __("Detail"), value: "details" },
  { label: __("Activity"), value: "activity" },
];
</script>
