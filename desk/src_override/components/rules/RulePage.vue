<!-- New file (no stock equivalent): trigger or automation editor page. -->
<template>
  <div class="flex flex-col h-full">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs :items="breadcrumbs" class="-ml-0.5" />
      </template>
      <template #right-header>
        <GenericNavigation
          :doctype="config.doctype"
          :current-id="docname"
          :route-name="config.route"
          :id-param="config.idParam"
        />
        <Dropdown :options="deleteOptions">
          <Button variant="ghost" icon="lucide-more-horizontal" />
        </Dropdown>
      </template>
    </LayoutHeader>

    <div v-if="rule.loading" class="flex-1 flex items-center justify-center">
      <LoadingIndicator :scale="10" />
    </div>

    <div v-else-if="rule.data" class="flex flex-1 overflow-hidden">
      <div class="flex-1 overflow-hidden">
        <Tabs
          v-model="tabIndex"
          :tabs="tabs"
          size="md"
          class="flex flex-col h-full [&_[role='tablist']]:!bg-surface-base [&_[role='tablist']]:px-5 [&_[role='tablist']]:py-1.5 max-sm:[&_[role='tablist']]:px-3 [&_[role='tabpanel'][data-state='active']]:flex [&_[role='tabpanel'][data-state='active']]:flex-1 [&_[role='tabpanel'][data-state='active']]:min-h-0 [&_[role='tabpanel'][data-state='active']]:flex-col [&_[role='tabpanel'][data-state='active']]:overflow-auto"
        >
          <template #tab-panel="{ tab }: { tab: any }">
            <div class="flex-1 min-h-0 flex flex-col overflow-hidden pb-4">
              <div
                class="md:mx-5 md:my-4 flex items-center justify-between mx-6 mb-4 !mt-4"
              >
                <div
                  class="flex h-8 items-center text-lg font-semibold text-ink-gray-8"
                >
                  {{ tab.label }}
                </div>
                <div
                  v-if="tab.value === 'details'"
                  class="flex items-center gap-2"
                >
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
                    :disabled="!isDirty || loadedId !== docname"
                    @click="handleSave"
                  />
                </div>
              </div>
              <div
                v-if="tab.value === 'details'"
                class="md:mx-5 mx-6 flex flex-col flex-1 min-h-0"
              >
                <!-- The card fits its open sections and scrolls on its own once they outgrow the page. -->
                <div
                  class="border border-outline-gray-1 rounded-6 bg-surface-base flex flex-col min-h-0 overflow-y-auto"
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
                      labels.details
                    }}</span>
                    <LucideChevronDown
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
                        {{ labels.name }}
                        <span class="text-ink-red-6">*</span>
                      </label>
                      <FormControl
                        v-model="form.name"
                        type="text"
                        size="sm"
                        variant="subtle"
                        :placeholder="labels.namePlaceholder"
                        :disabled="!canWrite"
                        @input="markDirty"
                      />
                    </div>

                    <template v-if="isTrigger">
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
                    </template>

                    <div class="flex items-center gap-2">
                      <FormControl
                        v-model="form.disabled"
                        type="checkbox"
                        :disabled="!canWrite"
                        @change="markDirty"
                      />
                      <label
                        class="text-sm font-medium text-ink-gray-7"
                        :class="canWrite ? 'cursor-pointer' : 'cursor-default'"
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
                      'border-b border-outline-gray-1': sectionOpen.conditions,
                    }"
                    @click="sectionOpen.conditions = !sectionOpen.conditions"
                  >
                    <span class="text-sm font-semibold text-ink-gray-7">{{
                      __("Conditions")
                    }}</span>
                    <LucideChevronDown
                      class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
                      :class="{ 'rotate-180': sectionOpen.conditions }"
                    />
                  </button>
                  <div
                    v-show="sectionOpen.conditions"
                    class="p-5 flex flex-col gap-5"
                  >
                    <p class="text-sm text-ink-gray-4">
                      {{ labels.conditionsHelp }}
                    </p>

                    <div class="flex flex-col gap-2">
                      <div class="text-sm font-medium text-ink-gray-7">
                        {{ __("Meet ALL of the following") }}
                      </div>
                      <RuleConditionsSection
                        :kind="kind"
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
                      <RuleConditionsSection
                        :kind="kind"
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
                    <LucideChevronDown
                      class="h-4 w-4 text-ink-gray-4 transition-transform duration-200"
                      :class="{ 'rotate-180': sectionOpen.actions }"
                    />
                  </button>
                  <div
                    v-show="sectionOpen.actions"
                    class="p-5 flex flex-col gap-3"
                  >
                    <RuleActionsSection
                      :kind="kind"
                      :actions="form.actions"
                      :read-only="!canWrite"
                      @update:actions="form.actions = $event"
                    />
                  </div>
                </div>
              </div>
              <DocActivity
                v-else
                :doctype="config.doctype"
                :docname="docname"
              />
            </div>
          </template>
        </Tabs>
      </div>

      <DocSidebar
        :owner="rule.data.owner"
        :creation="rule.data.creation"
        :modified="rule.data.modified"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { Link } from "@/components";
import DocSidebar from "@/components/DocSidebar.vue";
import GenericNavigation from "@/components/GenericNavigation.vue";
import { ActivityIcon, DetailsIcon } from "@/components/icons";
import LayoutHeader from "@/components/LayoutHeader.vue";
import { useUnsavedChangesGuard } from "@/composables/useUnsavedChangesGuard";
import { globalStore } from "@/stores/globalStore";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import {
  Breadcrumbs,
  Button,
  call,
  createResource,
  Dropdown,
  FormControl,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import { computed, nextTick, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import LucideChevronDown from "~icons/lucide/chevron-down";
import DocActivity from "./DocActivity.vue";
import RuleActionsSection from "./RuleActionsSection.vue";
import RuleConditionsSection from "./RuleConditionsSection.vue";
import type { RuleKind } from "./ruleFields";
import {
  actionRows,
  RULE_DOCTYPES,
  validateActions,
  type RuleAction,
} from "./ruleForm";

const props = defineProps<{ kind: RuleKind; docname: string }>();

const router = useRouter();
const { $dialog } = globalStore();
const { perms } = useHdxPermissions();

// Only triggers have a description and a category.
const isTrigger = computed(() => props.kind === "trigger");
const config = computed(() => RULE_DOCTYPES[props.kind]);

const labels = computed(() =>
  isTrigger.value
    ? {
        list: __("Triggers"),
        details: __("Trigger Details"),
        name: __("Trigger Name"),
        namePlaceholder: __("Trigger name"),
        nameRequired: __("Trigger name is required"),
        conditionsHelp: __(
          "Conditions that must be met for the trigger to run."
        ),
        loadFailed: __("Failed to load trigger"),
        saved: __("Trigger saved"),
        saveFailed: __("Failed to save trigger"),
        deleteTitle: __("Delete Trigger"),
        deleteMessage: __("Are you sure you want to delete this trigger?"),
        deleted: __("Trigger deleted"),
        deleteFailed: __("Failed to delete trigger"),
      }
    : {
        list: __("Automations"),
        details: __("Automation Details"),
        name: __("Automation Name"),
        namePlaceholder: __("Automation name"),
        nameRequired: __("Automation name is required"),
        conditionsHelp: __(
          "Conditions that must be met for the automation to run."
        ),
        loadFailed: __("Failed to load automation"),
        saved: __("Automation saved"),
        saveFailed: __("Failed to save automation"),
        deleteTitle: __("Delete Automation"),
        deleteMessage: __("Are you sure you want to delete this automation?"),
        deleted: __("Automation deleted"),
        deleteFailed: __("Failed to delete automation"),
      }
);

const canWrite = computed(
  () => perms.can_write?.includes(config.value.doctype) ?? false
);
const canDelete = computed(
  () => perms.can_delete?.includes(config.value.doctype) ?? false
);

const isDirty = ref(false);
useUnsavedChangesGuard(isDirty);
const isSaving = ref(false);
const tabIndex = ref("details");
// The document the form holds. Loads can finish out of order when the user moves between documents, so a
// response for another document is ignored, and saving waits until the form holds the current one.
const loadedId = ref<string | null>(null);

// Trigger sections start collapsed, automation sections open.
const sectionOpen = reactive({
  details: true,
  conditions: false,
  actions: false,
});
function resetSections() {
  sectionOpen.details = true;
  sectionOpen.conditions = !isTrigger.value;
  sectionOpen.actions = !isTrigger.value;
}
resetSections();

interface RuleData {
  name: string;
  trigger_name?: string;
  automation_name?: string;
  description?: string;
  trigger_category?: string;
  disabled?: 0 | 1;
  meet_all?: string;
  meet_any?: string;
  actions?: RuleAction[];
  owner: string;
  creation: string;
  modified: string;
}

const form = reactive({
  name: "",
  description: "",
  trigger_category: "",
  disabled: false,
  meet_all: [] as unknown[],
  meet_any: [] as unknown[],
  actions: [] as RuleAction[],
});

const rule = createResource({
  url: "frappe.client.get",
  makeParams: () => ({ doctype: config.value.doctype, name: props.docname }),
  auto: true,
  onSuccess(data: RuleData) {
    if (data?.name === props.docname) populateForm(data);
  },
  onError(err: unknown) {
    getErrorMessage(err, true, labels.value.loadFailed);
  },
});

watch(
  () => [props.kind, props.docname],
  ([kind], [oldKind]) => {
    loadedId.value = null;
    rule.reload();
    isDirty.value = false;
    tabIndex.value = "details";
    if (kind !== oldKind) resetSections();
  }
);

function parseConditions(value: unknown): unknown[] {
  if (typeof value !== "string" || !value) return [];
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function populateForm(data: RuleData) {
  form.name = data[config.value.nameField] || "";
  form.description = data.description || "";
  form.trigger_category = data.trigger_category || "";
  form.disabled = !!data.disabled;
  form.meet_all = parseConditions(data.meet_all);
  form.meet_any = parseConditions(data.meet_any);
  form.actions = (data.actions || []).map((action) => ({ ...action }));
  loadedId.value = data.name;
  nextTick(() => {
    isDirty.value = false;
  });
}

// Edits inside the actions do not all emit events the page can listen to,
// so watch the actions deeply instead.
watch(
  () => form.actions,
  () => markDirty(),
  { deep: true }
);

function markDirty() {
  isDirty.value = true;
}

async function handleSave() {
  if (loadedId.value !== props.docname) return;
  if (!form.name.trim()) {
    toast.error(labels.value.nameRequired);
    return;
  }
  if (isTrigger.value && !form.trigger_category) {
    toast.error(__("Category is required"));
    return;
  }

  const actionError = validateActions(form.actions);
  if (actionError) {
    // The actions section may be collapsed; open it so the error is visible.
    sectionOpen.actions = true;
    toast.error(actionError);
    return;
  }

  try {
    isSaving.value = true;
    const doc = await call("frappe.client.get", {
      doctype: config.value.doctype,
      name: props.docname,
    });

    doc[config.value.nameField] = form.name;
    if (isTrigger.value) {
      doc.description = form.description;
      doc.trigger_category = form.trigger_category;
    }
    doc.disabled = form.disabled ? 1 : 0;
    doc.meet_all = JSON.stringify(form.meet_all);
    doc.meet_any = JSON.stringify(form.meet_any);
    doc.actions = actionRows(props.kind, form.actions);
    // Saving against the version the form loaded makes a save from another tab in between fail instead of
    // being overwritten.
    doc.modified = rule.data.modified;

    await call("frappe.client.save", { doc });
    await rule.reload();
    toast.success(labels.value.saved);
  } catch (err: unknown) {
    getErrorMessage(err, true, labels.value.saveFailed);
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
          if (rule.data?.name === props.docname) populateForm(rule.data);
          close();
        },
      },
    ],
  });
}

const deleteRule = createResource({ url: "frappe.client.delete" });

function handleDelete() {
  $dialog({
    title: labels.value.deleteTitle,
    message: labels.value.deleteMessage,
    actions: [
      {
        label: __("Delete"),
        variant: "solid",
        theme: "red",
        onClick({ close }: { close: () => void }) {
          deleteRule.submit(
            { doctype: config.value.doctype, name: props.docname },
            {
              onSuccess() {
                toast.success(labels.value.deleted);
                isDirty.value = false;
                router.push({ name: config.value.listRoute });
              },
              onError(err: unknown) {
                getErrorMessage(err, true, labels.value.deleteFailed);
              },
            }
          );
          close();
        },
      },
    ],
  });
}

const deleteOptions = computed(() =>
  canDelete.value
    ? [{ label: __("Delete"), icon: "lucide-trash-2", onClick: handleDelete }]
    : []
);

const tabs = computed(() => [
  { label: __("Details"), value: "details", iconLeft: DetailsIcon },
  { label: __("Activity"), value: "activity", iconLeft: ActivityIcon },
]);

const breadcrumbs = computed(() => [
  { label: labels.value.list, route: { name: config.value.listRoute } },
  {
    label:
      (rule.data?.name === props.docname &&
        rule.data[config.value.nameField]) ||
      props.docname,
    route: {
      name: config.value.route,
      params: { [config.value.idParam]: props.docname },
    },
  },
]);
</script>
