<!-- New file (no stock equivalent): HDX Settings page, the settings form with an activity tab. -->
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
            @click="discard"
          />
          <Button
            :label="__('Save')"
            variant="solid"
            :loading="saving"
            :disabled="!isDirty"
            @click="onSave"
          />
        </div>
      </template>
    </LayoutHeader>

    <div v-if="loading" class="flex items-center justify-center flex-1">
      <LoadingIndicator :scale="5" />
    </div>

    <Tabs
      v-else-if="doc"
      v-model="tabIndex"
      :tabs="tabs"
      size="md"
      class="flex-1 min-h-0 flex flex-col [&_[role='tablist']]:!bg-surface-base [&_[role='tablist']]:px-5 [&_[role='tablist']]:py-1.5 max-sm:[&_[role='tablist']]:px-3 [&_[role='tabpanel'][data-state='active']]:flex [&_[role='tabpanel'][data-state='active']]:flex-1 [&_[role='tabpanel'][data-state='active']]:min-h-0 [&_[role='tabpanel'][data-state='active']]:flex-col"
    >
      <template #tab-panel="{ tab }: { tab: { value: string } }">
        <div v-if="tab.value === 'settings'" class="overflow-y-auto p-4">
          <!-- break-words: help texts carry long example URLs. -->
          <div class="border border-outline-gray-1 rounded-6 p-4 break-words">
            <FormLayout v-model:doc="values" :layout="layout" />
          </div>
        </div>
        <div v-else class="flex flex-col flex-1 min-h-0">
          <DocActivity :doctype="SETTINGS" :docname="SETTINGS" />
        </div>
      </template>
    </Tabs>

    <div v-else class="flex items-center justify-center flex-1">
      <div class="text-ink-gray-4 text-sm">
        {{ __("Could not load settings") }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { Button, LoadingIndicator, Tabs } from "frappe-ui";
import { FormLayout } from "@framework/ui";
import { getFieldComponent } from "@framework/ui/FormLayout";
import { LayoutHeader } from "@/components";
import DocActivity from "@/components/rules/DocActivity.vue";
import { useDocForm } from "@/components/form-view/useDocForm";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";
import LucideSettings from "~icons/lucide/settings";

// A Single doctype: its one record is named after it.
const SETTINGS = "HDX Settings";

const { reload: reloadHdxPermissions } = useHdxPermissions();
const {
  doc,
  values,
  layout,
  canWrite,
  loading,
  isDirty,
  saving,
  save,
  discard,
} = useDocForm({
  doctype: SETTINGS,
  docname: SETTINGS,
  // The prompt template (a Jinja Code field) is a plain textarea: the code
  // editor's HTML highlighting for Jinja fails to load in this build.
  decorate: (field) =>
    field.fieldtype === "Code"
      ? { component: getFieldComponent("Long Text") }
      : undefined,
});

const tabIndex = ref("settings");
const tabs = [
  { label: __("Settings"), value: "settings" },
  { label: __("Activity"), value: "activity" },
];

async function onSave() {
  // Switching AI triage on or off changes which pages and sections the UI offers.
  if (await save(__("Settings saved"))) reloadHdxPermissions();
}
</script>
