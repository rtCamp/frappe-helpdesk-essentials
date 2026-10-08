<!-- New file (no stock equivalent): new macro dialog. -->
<!--
  Modal for creating a new macro, matching the pattern used by other create operations
  (triggers, automations, teams, etc.) — opens in-place instead of navigating to a new page.
-->
<template>
  <Dialog v-model="show" :options="{ title: __('New Macro'), size: '3xl' }">
    <template #body-content>
      <div class="flex flex-col gap-4 py-2 max-h-[70vh] overflow-y-auto pr-1">
        <MacroFormContent
          ref="formContentRef"
          :macro-data="macroData"
          :errors="errors"
          :agent-options="agentOptions"
          :invalid-assignees="invalidAssignees"
          :ticket-field-options="ticketFieldOptions"
          :ticket-field-meta="ticketFieldMeta"
          :text-editor-menu-buttons="textEditorMenuButtons"
          @validate="validateData"
          @add-action="addAction"
          @remove-action="(idx: number) => macroData.actions.splice(idx, 1)"
          @action-field-change="onActionFieldChange"
          @response-change="onResponseChange"
        />
      </div>
    </template>

    <template #actions>
      <div class="flex gap-2 justify-end">
        <Button :label="__('Cancel')" @click="show = false" />
        <Button
          :label="__('Create')"
          variant="solid"
          theme="gray"
          :loading="saving"
          @click="onSave"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import MacroFormContent from "./MacroFormContent.vue";
import {
  Button,
  call,
  Dialog,
  toast,
} from "frappe-ui";
import { computed, nextTick, ref, watch } from "vue";
import { __ } from "@/translation";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { textEditorMenuButtons } from "@/utils";
import { getMeta } from "@/stores/meta";
import { useRouter } from "vue-router";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { EXCLUDED_FIELDNAMES, EXCLUDED_FIELDTYPES } from "./macroConstants";
import { canOfferMacroScope } from "./macroPermissions";
import { agentList, type AgentOption } from "@/composables/useAgentList";
import { personOption } from "@/utils/personOption";

interface TicketDocField {
  fieldname: string;
  label?: string;
  fieldtype?: string;
  options?: string | null;
}

const emit = defineEmits<{
  created: [name: string];
}>();

const show = defineModel<boolean>();
watch(show, (v) => {
  if (v) resetForm();
});

const router = useRouter();
const { perms } = useHdxPermissions();
const formContentRef = ref();
const saving = ref(false);

// Default to the first scope the user can actually create — Personal is no longer a
// guaranteed fallback, it needs "Can create private macro" like every other scope.
const defaultScope = () => {
  const roles = perms.roles || [];
  return (
    (["Personal", "Global", "Team"] as const).find((scope) => canOfferMacroScope("create", scope, roles)) ||
    "Personal"
  );
};

const defaultMacroData = () => ({
  name: "",
  title: "",
  description: "",
  available_for: defaultScope(),
  enabled: true as boolean,
  teams: [] as string[],
  actions: [] as { field: string; value: string }[],
  has_response: false as boolean,
  response_type: "Communication",
  response: "",
});

const macroData = ref(defaultMacroData());

const errors = ref({
  title: "",
  teams: "",
  response: "",
  actions: "",
});

function resetForm() {
  macroData.value = defaultMacroData();
  errors.value = { title: "", teams: "", response: "", actions: "" };
}

// Assignee options: every active agent. Assignment goes through Helpdesk's assign_to, so the
// macro does not restrict who may be assigned.
const agentOptions = computed(() =>
  ((agentList.data || []) as AgentOption[]).map((agent) => personOption(agent.full_name, agent.email))
);
const invalidAssignees: string[] = [];

// Ticket fields via getMeta store
const { getFields: getTicketFields } = getMeta("HD Ticket");

const SPECIAL_MACRO_ACTION_OPTIONS = [
  { value: "_assignee", label: __("Assignee") },
  { value: "_add_tags", label: __("Add Tags") },
  { value: "_remove_tags", label: __("Remove Tags") },
  { value: "_set_tags", label: __("Set Tags") },
  { value: "_add_follower", label: __("Add Follower") },
];

const ticketFields = computed(() => {
  return (getTicketFields() as TicketDocField[]).filter(
    (f) => !EXCLUDED_FIELDTYPES.has(f.fieldtype || "") && !EXCLUDED_FIELDNAMES.has(f.fieldname || "")
  );
});

const ticketFieldOptions = computed(() => {
  const regularFields = ticketFields.value.map((f) => ({
    label: f.label || f.fieldname,
    value: f.fieldname,
  }));
  return [...SPECIAL_MACRO_ACTION_OPTIONS, ...regularFields];
});

const ticketFieldMeta = computed(() => {
  const map: Record<string, TicketDocField> = {};
  for (const f of ticketFields.value) {
    map[f.fieldname] = f;
  }
  return map;
});

// Helpers
const sanitizeJinjaLinks = (html: string): string => {
  return html.replace(/\{\{(.*?)\}\}/gs, (match, inner) => {
    const cleaned = inner.replace(/<a[^>]*>(.*?)<\/a>/gi, "$1");
    return `{{${cleaned}}}`;
  });
};

const onResponseChange = (val: string) => {
  macroData.value.response = sanitizeJinjaLinks(val);
  validateData("response");
};

const onActionFieldChange = (
  action: { field: string; value: string },
  value: { value?: string } | null
) => {
  const nextField = value?.value || "";
  if (action.field !== nextField) {
    action.value = "";
  }
  action.field = nextField;
  validateData("actions");
};

const addAction = async () => {
  macroData.value.actions.push({ field: "", value: "" });
  await nextTick();
  formContentRef.value?.scrollToLastAction?.();
};

// Validation
const getDuplicateActionField = () => {
  const seen = new Set<string>();
  for (const action of macroData.value.actions) {
    const field = (action.field || "").trim().toLowerCase();
    if (!field) continue;
    if (seen.has(field)) return field;
    seen.add(field);
  }
  return "";
};

const getActionFieldLabel = (fieldname: string) => {
  return ticketFieldOptions.value.find((option) => option.value === fieldname)?.label || fieldname;
};

const validateData = (key?: string) => {
  const validateField = (k: string) => {
    switch (k) {
      case "title":
        errors.value.title = !macroData.value.title ? __("Title is required") : "";
        break;
      case "teams":
        errors.value.teams =
          macroData.value.available_for === "Team" && !macroData.value.teams.length
            ? __("At least one team is required")
            : "";
        break;
      case "response": {
        const stripped = macroData.value.response
          ?.replace(/<[^>]*>/g, "")
          .trim() ?? "";
        errors.value.response =
          macroData.value.has_response && !stripped
            ? __("Response is required")
            : "";
        break;
      }
      case "actions":
        if (!macroData.value.actions.length && !macroData.value.has_response) {
          errors.value.actions = __("A macro must have at least one action or a response");
        } else if (macroData.value.actions.some((a) => !a.field)) {
          errors.value.actions = __("Please select a field for each action");
        } else if (getDuplicateActionField()) {
          errors.value.actions = __("Duplicate action for field {0}. Each field can only be targeted once.", [
            getActionFieldLabel(getDuplicateActionField()),
          ]);
        } else {
          errors.value.actions = "";
        }
        break;
    }
  };

  if (key) {
    validateField(key);
  } else {
    (Object.keys(errors.value) as string[]).forEach(validateField);
  }
  return errors.value;
};

// Save
const onSave = async () => {
  validateData();
  const firstError = Object.values(errors.value).find((e) => e);
  if (firstError) {
    toast.error(firstError);
    return;
  }

  saving.value = true;
  try {
    const result = await call("frappe.client.insert", {
      doc: {
        doctype: "HDX Macro",
        title: macroData.value.title,
        description: macroData.value.description,
        available_for: macroData.value.available_for,
        enabled: macroData.value.enabled ? 1 : 0,
        teams: macroData.value.teams.map((team) => ({ team })),
        actions: macroData.value.actions,
        has_response: macroData.value.has_response ? 1 : 0,
        response_type: macroData.value.response_type || "Communication",
        response: macroData.value.response,
      },
    });
    show.value = false;
    toast.success(__("Macro created"));
    emit("created", result.name);
    router.push({ name: "MacroView", params: { macroId: result.name } });
  } catch (error) {
    toast.error(parseFrappeErrorMsg(error, __("Failed to save macro")));
  } finally {
    saving.value = false;
  }
};
</script>
