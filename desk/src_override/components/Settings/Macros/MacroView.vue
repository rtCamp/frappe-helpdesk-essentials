<!-- New file (no stock equivalent): the macro edit page. NewMacroModal creates macros. -->
<template>
  <div v-if="!doc" class="flex h-full w-full items-center justify-center">
    <LoadingIndicator class="w-4" />
  </div>
  <div v-else class="flex flex-col h-full overflow-hidden">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: __('Macros'), route: { name: 'MacrosPage' } },
            { label: macroData.title },
          ]"
        />
        <Badge
          v-if="isDirty"
          variant="subtle"
          theme="amber"
          size="sm"
          :label="__('Unsaved changes')"
          class="ml-2"
        />
      </template>
      <template #right-header>
        <GenericNavigation
          doctype="HDX Macro"
          :current-id="macroId"
          route-name="MacroView"
          id-param="macroId"
        />
      </template>
    </LayoutHeader>

    <div class="flex flex-1 overflow-hidden">
      <Tabs
        v-model="tabIndex"
        :tabs="tabs"
        size="md"
        class="flex-1 flex flex-col h-full [&_[role='tablist']]:!bg-surface-base [&_[role='tablist']]:px-5 [&_[role='tablist']]:py-1.5 max-sm:[&_[role='tablist']]:px-3 [&_[role='tabpanel'][data-state='active']]:flex [&_[role='tabpanel'][data-state='active']]:flex-1 [&_[role='tabpanel'][data-state='active']]:min-h-0 [&_[role='tabpanel'][data-state='active']]:flex-col"
      >
        <template #tab-panel="{ tab }: { tab: { value: string } }">
          <div class="flex-1 min-h-0 flex flex-col overflow-hidden pb-4">
            <div
              class="md:mx-5 md:my-4 flex items-center justify-between mx-6 mb-4 !mt-4"
            >
              <div
                class="flex h-8 items-center text-lg font-semibold text-ink-gray-8"
              >
                {{ tab.value === "details" ? __("Details") : __("Activity") }}
              </div>
              <div
                v-if="tab.value === 'details' && canEdit"
                class="flex items-center gap-2"
              >
                <Button
                  v-if="isDirty"
                  :label="__('Discard')"
                  @click="discardChanges"
                />
                <Button
                  :label="__('Save')"
                  variant="solid"
                  :loading="saving"
                  :disabled="!isDirty"
                  @click="onSave"
                />
              </div>
            </div>
            <div
              v-if="tab.value === 'details'"
              class="flex flex-col md:mx-5 mx-6 gap-6 flex-1 min-h-0"
            >
              <MacroFormContent
                :macro-data="macroData"
                :errors="errors"
                :readonly="!canEdit"
                :attachments="attachments"
                @validate="validate"
                @add-attachment="addAttachment"
                @remove-attachment="removeAttachment"
              />
            </div>
            <DocActivity v-else doctype="HDX Macro" :docname="macroId" />
          </div>
        </template>
      </Tabs>

      <DocSidebar
        :owner="doc.owner || ''"
        :creation="doc.creation || ''"
        :modified="doc.modified || ''"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import {
  Badge,
  Breadcrumbs,
  Button,
  call,
  createListResource,
  createResource,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import DocSidebar from "@/components/DocSidebar.vue";
import GenericNavigation from "@/components/GenericNavigation.vue";
import LayoutHeader from "@/components/LayoutHeader.vue";
import DocActivity from "@/components/rules/DocActivity.vue";
import { ActivityIcon, DetailsIcon } from "@/components/icons";
import { useUnsavedChangesGuard } from "@/composables/useUnsavedChangesGuard";
import { useAuthStore } from "@/stores/auth";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";
import { getErrorMessage, removeAttachmentFromServer } from "@/utils";
import MacroFormContent from "./MacroFormContent.vue";
import {
  isMacroAdmin,
  macroDocValues,
  macroFromDoc,
  useMacroForm,
  type MacroDoc,
  type MacroDocRow,
} from "./useMacroForm";

type Attachment = { name: string; file_name: string; file_url: string };

const props = defineProps<{ macroId: string }>();

const { userId } = useAuthStore();
const { perms } = useHdxPermissions();
const { macroData, errors, validate, reset } = useMacroForm();

const tabIndex = ref("details");
const tabs = [
  { label: __("Details"), value: "details", iconLeft: DetailsIcon },
  { label: __("Activity"), value: "activity", iconLeft: ActivityIcon },
];

const macro = createResource({ url: "frappe.client.get" });
// A load that finishes after the user moved on to another macro is ignored.
const doc = computed<MacroDoc | null>(() =>
  macro.data?.name === props.macroId ? macro.data : null
);

const files = createListResource({
  doctype: "File",
  fields: ["name", "file_name", "file_url"],
  pageLength: 99999,
});
const attachments = ref<Attachment[]>([]);
watch(
  () => files.data,
  (data) => (attachments.value = data || [])
);

watch(
  () => props.macroId,
  (name) => {
    tabIndex.value = "details";
    attachments.value = [];
    macro.submit({ doctype: "HDX Macro", name });
    files.update({
      filters: { attached_to_doctype: "HDX Macro", attached_to_name: name },
    });
    files.reload();
  },
  { immediate: true }
);

// The form starts from every (re)load of the macro.
const savedJson = ref("");
function discardChanges() {
  if (!doc.value) return;
  reset(macroFromDoc(doc.value));
  savedJson.value = JSON.stringify(macroData.value);
}
watch(doc, discardChanges);
const isDirty = computed(
  () => !!savedJson.value && JSON.stringify(macroData.value) !== savedJson.value
);
useUnsavedChangesGuard(isDirty);

// Only the owner or a manager may edit a macro.
const canEdit = computed(
  () => doc.value?.owner === userId || isMacroAdmin(perms.roles || [])
);

function addAttachment(file: Attachment) {
  attachments.value.push(file);
  toast.success(__("File attached"));
}

async function removeAttachment(file: Attachment) {
  attachments.value = attachments.value.filter((a) => a.name !== file.name);
  await removeAttachmentFromServer(file.name);
  toast.success(__("File removed"));
}

// Rows that are still there keep their names (teams and action fields are
// unique), so the save updates them in place instead of deleting and
// re-adding them.
function rowNames(rows: MacroDocRow[] = [], key: "team" | "field") {
  return new Map(
    rows
      .filter((row) => row[key] && row.name)
      .map((row) => [row[key], row.name])
  );
}

const saving = ref(false);
async function onSave() {
  const error = validate();
  if (error) {
    toast.error(error);
    return;
  }
  saving.value = true;
  try {
    const latest: MacroDoc = await call("frappe.client.get", {
      doctype: "HDX Macro",
      name: props.macroId,
    });
    const teamRows = rowNames(latest.teams, "team");
    const actionRows = rowNames(latest.actions, "field");
    await call("frappe.client.save", {
      doc: {
        ...latest,
        ...macroDocValues(macroData.value),
        // Saving against the version the form loaded makes a save from
        // another tab in between fail instead of being overwritten.
        modified: doc.value?.modified,
        teams: macroData.value.teams.map((team) => ({
          name: teamRows.get(team),
          team,
        })),
        actions: macroData.value.actions.map((action) => ({
          name: actionRows.get(action.field),
          ...action,
        })),
      },
    });
    await macro.reload();
    toast.success(__("Macro updated"));
  } catch (e) {
    getErrorMessage(e, true, __("Failed to save macro"));
  } finally {
    saving.value = false;
  }
}
</script>
