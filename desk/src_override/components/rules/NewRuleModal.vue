<!-- New file (no stock equivalent): dialog that creates a trigger or automation and opens it. -->
<template>
  <Dialog v-model="show" :title="labels.title" size="3xl">
    <template #default>
      <div class="flex flex-col gap-5 py-2">
        <div class="border rounded-6 p-4 flex flex-col gap-4">
          <div class="text-sm font-semibold text-ink-gray-8">
            {{ labels.details }}
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-sm font-medium text-ink-gray-7">
              {{ labels.name }}
              <span class="text-ink-red-6">*</span>
            </label>
            <FormControl
              v-model="form.name"
              type="text"
              :placeholder="labels.namePlaceholder"
              autofocus
            />
          </div>
          <div v-if="isTrigger" class="flex flex-col gap-1">
            <label class="text-sm font-medium text-ink-gray-7">{{
              __("Description")
            }}</label>
            <FormControl
              v-model="form.description"
              type="textarea"
              :placeholder="__('Optional description')"
              :rows="2"
            />
          </div>
          <div v-if="isTrigger" class="flex flex-col gap-1">
            <label class="text-sm font-medium text-ink-gray-7">
              {{ __("Category") }}
              <span class="text-ink-red-6">*</span>
            </label>
            <Link
              v-model="form.category"
              doctype="HDX Trigger Category"
              :placeholder="__('Select category')"
              :page-length="20"
            />
          </div>

          <div class="flex items-center gap-2">
            <FormControl v-model="form.disable" type="checkbox" />
            <label
              class="text-sm font-medium text-ink-gray-7 cursor-pointer"
              @click="form.disable = !form.disable"
            >
              {{ __("Disable") }}
            </label>
          </div>
        </div>

        <div class="border rounded-6 p-4 flex flex-col gap-4">
          <div class="text-sm font-semibold text-ink-gray-8">
            {{ __("Conditions") }}
          </div>
          <div class="text-xs text-ink-gray-4">
            {{ labels.conditionsHelp }}
          </div>

          <div class="flex flex-col gap-2">
            <div class="text-sm font-medium text-ink-gray-7">
              {{ __("Meet ALL of the following") }}
            </div>
            <RuleConditionsSection
              :kind="kind"
              :conditions="form.meet_all"
              conjunction="and"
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
              @update:conditions="form.meet_any = $event"
            />
          </div>
        </div>

        <div class="border rounded-6 p-4 flex flex-col gap-4">
          <div class="text-sm font-semibold text-ink-gray-8">
            {{ __("Actions") }}
          </div>
          <RuleActionsSection
            :kind="kind"
            :actions="form.actions"
            @update:actions="form.actions = $event"
          />
        </div>
      </div>
    </template>

    <template #actions>
      <div class="flex gap-2 justify-end">
        <Button :label="__('Cancel')" @click="show = false" />
        <Button
          :label="__('Create')"
          variant="solid"
          :loading="createRule.loading"
          :disabled="!canCreate"
          @click="handleCreate"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { Link } from "@/components";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import { Button, createResource, Dialog, FormControl, toast } from "frappe-ui";
import { computed, reactive, watch } from "vue";
import { useRouter } from "vue-router";
import RuleActionsSection from "./RuleActionsSection.vue";
import RuleConditionsSection from "./RuleConditionsSection.vue";
import type { RuleKind } from "./ruleFields";
import {
  actionRows,
  RULE_DOCTYPES,
  validateActions,
  type RuleAction,
} from "./ruleForm";

const props = defineProps<{ kind: RuleKind }>();

const router = useRouter();

const show = defineModel<boolean>();
watch(show, (isOpen) => {
  if (isOpen) resetForm();
});

// Only triggers have a description and a category.
const isTrigger = computed(() => props.kind === "trigger");
const config = computed(() => RULE_DOCTYPES[props.kind]);

const labels = computed(() =>
  isTrigger.value
    ? {
        title: __("New Trigger"),
        details: __("Trigger Details"),
        name: __("Trigger Name"),
        namePlaceholder: __("Enter trigger name"),
        conditionsHelp: __(
          "Define when this trigger fires. Conditions are evaluated against the HD Ticket doctype."
        ),
        created: __("Trigger created"),
        createdDisabled: __(
          "Trigger created, disabled: add a condition and an action, then enable it"
        ),
        failed: __("Failed to create trigger"),
      }
    : {
        title: __("New Automation"),
        details: __("Automation Details"),
        name: __("Automation Name"),
        namePlaceholder: __("Enter automation name"),
        conditionsHelp: __(
          "Define when this automation fires. Conditions are evaluated against the HD Ticket doctype."
        ),
        created: __("Automation created"),
        createdDisabled: __(
          "Automation created, disabled: add a condition and an action, then enable it"
        ),
        failed: __("Failed to create automation"),
      }
);

const createRule = createResource({ url: "frappe.client.insert" });

const form = reactive({
  name: "",
  description: "",
  category: "",
  disable: false,
  meet_all: [] as unknown[],
  meet_any: [] as unknown[],
  actions: [] as RuleAction[],
});

const canCreate = computed(
  () =>
    Boolean(form.name.trim()) && (!isTrigger.value || Boolean(form.category))
);

function resetForm() {
  form.name = "";
  form.description = "";
  form.category = "";
  form.disable = false;
  form.meet_all = [];
  form.meet_any = [];
  form.actions = [];
}

function handleCreate() {
  if (!canCreate.value) return;

  const actionError = validateActions(form.actions);
  if (actionError) {
    toast.error(actionError);
    return;
  }

  // A rule without a condition and an action never runs, so one created from
  // just a name starts disabled; the editor enables it once it is complete.
  const complete =
    (form.meet_all.length > 0 || form.meet_any.length > 0) &&
    form.actions.length > 0;
  const disabled = form.disable || !complete;

  const { doctype, nameField, route, idParam } = config.value;
  createRule.submit(
    {
      doc: {
        doctype,
        [nameField]: form.name,
        ...(isTrigger.value
          ? {
              trigger_category: form.category,
              description: form.description,
            }
          : {}),
        disabled: disabled ? 1 : 0,
        meet_all: JSON.stringify(form.meet_all),
        meet_any: JSON.stringify(form.meet_any),
        actions: actionRows(props.kind, form.actions),
      },
    },
    {
      onSuccess(data: { name: string }) {
        show.value = false;
        toast.success(
          disabled && !form.disable
            ? labels.value.createdDisabled
            : labels.value.created
        );
        router.push({ name: route, params: { [idParam]: data.name } });
      },
      onError(err: unknown) {
        getErrorMessage(err, true, labels.value.failed);
      },
    }
  );
}
</script>
