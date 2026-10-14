<!-- New file (no stock equivalent): the macro create/edit page. -->
<template>
  <div
    v-if="isLoading"
    class="flex h-full w-full items-center justify-center"
  >
    <LoadingIndicator class="w-4" />
  </div>
  <div v-else class="flex flex-col h-full overflow-hidden">
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[
            { label: __('Macros'), route: { name: 'MacrosPage' } },
            { label: macroData.title || __('New Macro') },
          ]"
        />
        <Badge
          v-if="isDirty"
          variant="subtle"
          theme="orange"
          size="sm"
          :label="__('Unsaved changes')"
          class="ml-2"
        />
      </template>
      <template v-if="props.macroId" #right-header>
        <GenericNavigation
          doctype="HDX Macro"
          :current-id="currentMacroId"
          route-name="MacroView"
          id-param="macroId"
        />
      </template>
    </LayoutHeader>

    <!-- Edit/View mode: sidebar + tabs -->
    <div v-if="props.macroId" class="flex flex-1 overflow-hidden">
      <div class="flex-1 overflow-hidden">
        <Tabs
          v-model="tabIndex"
          :tabs="tabs"
          class="flex flex-col h-full [&_[role='tab']]:px-0 [&_[role='tablist']]:px-5 [&_[role='tablist']]:gap-7.5"
        >
          <template #tab-panel="{ tab }: { tab: any }">
            <div
              class="flex-1 min-h-0 flex flex-col"
              :class="tab.name === 'details' ? 'overflow-hidden pb-4' : 'overflow-y-auto pb-8'"
            >
              <!-- Details Tab -->
              <div v-if="tab.name === 'details'" class="flex flex-col flex-1 min-h-0">
                <div class="md:mx-5 md:my-4 flex items-center justify-between mx-6 mb-4 !mt-4">
                  <div class="flex h-8 items-center text-lg font-semibold text-ink-gray-8">
                    {{ __("Details") }}
                  </div>
                  <div v-if="canEdit" class="flex items-center gap-2">
                    <Button v-if="isDirty" :label="__('Discard')" @click="discardChanges" />
                    <Button :label="__('Save')" variant="solid" :loading="saving" :disabled="!isDirty" @click="onSave" />
                  </div>
                </div>
                <div class="flex flex-col md:mx-5 mx-6 gap-6 flex-1 min-h-0">
                  <MacroFormContent
                    ref="formContentRef"
                    :macro-data="macroData"
                    :errors="errors"
                    :agent-options="agentOptions"
                    :invalid-assignees="invalidAssignees"
                    :ticket-field-options="ticketFieldOptions"
                    :ticket-field-meta="ticketFieldMeta"
                    :text-editor-menu-buttons="textEditorMenuButtons"
                    :readonly="!canEdit"
                    :is-owner="isOwner"
                    :attachments="attachments"
                    @validate="validateData"
                    @add-action="addAction"
                    @remove-action="(idx) => macroData.actions.splice(idx, 1)"
                    @action-field-change="onActionFieldChange"
                    @response-change="onResponseChange"
                    @add-attachment="addAttachment"
                    @remove-attachment="removeAttachment"
                  />
                </div>
              </div>

              <!-- Activity Tab -->
              <div v-else-if="tab.name === 'activity'" class="flex flex-col">
                <div class="md:mx-5 md:my-4 flex items-center justify-between mx-6 mb-4 !mt-4">
                  <div class="flex h-8 items-center text-lg font-semibold text-ink-gray-8">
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
                    class="w-full px-6 md:px-10 grid grid-cols-[30px_minmax(auto,_1fr)] gap-2 sm:gap-4"
                  >
                    <div
                      class="relative flex justify-center after:absolute after:left-[50%] after:top-2 after:-z-10 after:border-l after:border-outline-gray-1"
                      :class="[i !== history.data.length - 1 ? 'after:h-full' : 'after:h-4']"
                    >
                      <div class="z-1 flex h-7 w-7 items-center justify-center rounded-full bg-surface-base">
                        <DotIcon class="text-ink-gray-5 absolute left-[7.5px]" />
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
        v-if="getMacroData.data"
        doctype="HDX Macro"
        :doc-name="getMacroData.data.name"
        :owner="getMacroData.data.owner"
        :creation="getMacroData.data.creation"
        :modified="getMacroData.data.modified"
        :read-only="!canEdit"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import DocSidebar from "@/components/DocSidebar.vue";
import HistoryBox from "@/components/HistoryBox.vue";
import {
  Badge,
  Breadcrumbs,
  Button,
  call,
  createResource,
  LoadingIndicator,
  Tabs,
  toast,
} from "frappe-ui";
import {
  computed,
  nextTick,
  ref,
  watch,
} from "vue";
import { __ } from "@/translation";
import LayoutHeader from "@/components/LayoutHeader.vue";
import MacroFormContent from "./MacroFormContent.vue";
import GenericNavigation from "@/components/GenericNavigation.vue";
import { useAuthStore } from "@/stores/auth";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { ActivityIcon, DetailsIcon, DotIcon } from "@/components/icons";
import { removeAttachmentFromServer, textEditorMenuButtons } from "@/utils";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { EXCLUDED_FIELDNAMES, EXCLUDED_FIELDTYPES } from "./macroConstants";
import { hasMacroScopePermission, isMacroAdmin } from "./macroPermissions";
import { getMeta } from "@/stores/meta";
import { agentList, type AgentOption } from "@/composables/useAgentList";
import { personOption } from "@/utils/personOption";

const props = defineProps<{
  macroId?: string | null;
}>();

const { userId, userTeams } = useAuthStore();
const { perms } = useHdxPermissions();
const currentMacroId = ref(props.macroId ? decodeURIComponent(props.macroId) : "");
const formContentRef = ref();
const attachments = ref<{ name: string; file_name: string; file_url: string }[]>([]);

interface MacroDocRow {
  team?: string;
  field?: string;
  value?: string | null;
}

interface MacroDocData {
  name: string;
  title: string;
  description?: string;
  available_for: string;
  enabled?: number | boolean;
  teams?: MacroDocRow[];
  actions?: MacroDocRow[];
  has_response?: number | boolean;
  response_type?: string;
  response?: string;
  owner?: string;
  creation?: string;
  modified?: string;
  _user_tags?: string;
}

interface TicketDocField {
  fieldname: string;
  label?: string;
  fieldtype?: string;
  options?: string | null;
}

const saving = ref(false);
const tabIndex = ref(0);

const isLoading = computed(() => {
  return !!props.macroId && getMacroData.loading;
});

const isOwner = computed(() => {
  const data = getMacroData.data as MacroDocData | undefined;
  return !!data && data.owner === userId;
});

const canEdit = computed(() => {
  const data = getMacroData.data as MacroDocData | undefined;
  if (!data) return false;
  const roles = perms.roles || [];
  // Owner bypass mirrors the backend: covers keeping/editing a document as-is,
  // Personal scope is always owner-only. Global/Team need the write capability
  // for the macro's current scope (see hdx_macro.py's has_permission).
  if (data.owner === userId) return true;
  if (isMacroAdmin(roles)) return true;
  if (data.available_for === "Personal") return false;
  const teams = data.teams?.map((t: MacroDocRow) => t.team || "").filter(Boolean) || [];
  return hasMacroScopePermission("write", data.available_for, teams, userTeams || [], roles);
});

const macroData = ref({
  name: "",
  title: "",
  description: "",
  available_for: isMacroAdmin(perms.roles || []) ? "Global" : "Personal",
  enabled: true,
  teams: [] as string[],
  actions: [] as { field: string; value: string }[],
  has_response: false,
  response_type: "Communication",
  response: "",
});
const initialData = ref("");
const errors = ref({
  title: "",
  teams: "",
  response: "",
  actions: "",
});

const tabs = computed(() => [
  { label: __('Details'), name: 'details', icon: DetailsIcon },
  { label: __("Activity"), name: "activity", icon: ActivityIcon },
]);

// Fetch macro data if editing
const getMacroData = createResource({
  url: "frappe.client.get",
  params: {
    doctype: "HDX Macro",
    name: props.macroId,
  },
  auto: false,
  onSuccess: (data: MacroDocData) => {
    macroData.value = {
      name: data.name,
      title: data.title,
      description: data.description || "",
      available_for: data.available_for,
      enabled: Boolean(data.enabled ?? 1),
      teams: data.teams?.map((t: MacroDocRow) => t.team || "").filter(Boolean) || [],
      actions:
        data.actions?.map((a: MacroDocRow) => ({
          field: a.field || "",
          value: a.value || "",
        })) || [],
      has_response: Boolean(data.has_response),
      response_type: data.response_type || "Communication",
      response: data.response || "",
    };
    initialData.value = JSON.stringify(macroData.value);
    // Load attachments
    call("frappe.client.get_list", {
      doctype: "File",
      filters: { attached_to_doctype: "HDX Macro", attached_to_name: data.name },
      fields: ["name", "file_name", "file_url"],
    }).then((files: { name: string; file_name: string; file_url: string }[]) => {
      attachments.value = files || [];
    });
  },
});

if (props.macroId) {
  getMacroData.submit();
}

watch(() => props.macroId, (newId) => {
  if (!newId) return;
  currentMacroId.value = decodeURIComponent(newId);
  attachments.value = [];
  errors.value = { title: "", teams: "", response: "", actions: "" };
  isDirty.value = false;
  tabIndex.value = 0;
  getMacroData.submit({ doctype: "HDX Macro", name: currentMacroId.value });
  history.update({ params: { doctype: "HDX Macro", docname: currentMacroId.value } });
  history.reload();
});

// History for activity tab
const history = createResource({
  url: "frappe_helpdesk_extended.common.api.get_doc_history",
  method: "GET",
  params: { doctype: "HDX Macro", docname: currentMacroId.value },
  auto: !!props.macroId,
});

// Assignee options: every active agent. Assignment goes through Helpdesk's assign_to, so the
// macro does not restrict who may be assigned.
const agentOptions = computed(() =>
  ((agentList.data || []) as AgentOption[]).map((agent) => personOption(agent.full_name, agent.email))
);
const invalidAssignees: string[] = [];

// Ticket fields via getMeta store (uses frappe.desk.form.load.getdoctype)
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

/**
 * Strip <a> tags that TipTap autolink inserts inside Jinja {{ }} blocks.
 * e.g. {{ <a href="http://ticket.contact">ticket.contact</a> }} → {{ ticket.contact }}
 */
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

const addAttachment = (file: { name: string; file_name: string; file_url: string }) => {
  attachments.value.push({
    name: file.name,
    file_name: file.file_name,
    file_url: file.file_url,
  });
  toast.success(__("File attached"));
};

const removeAttachment = async (file: { name: string; file_name: string; file_url: string }) => {
  attachments.value = attachments.value.filter((a) => a.name !== file.name);
  await removeAttachmentFromServer(file.name);
  toast.success(__("File removed"));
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
  // The card is its own scroll container now, so scrolling the new row into view
  // inside it is all that's needed.
  formContentRef.value?.scrollToLastAction?.();
  validateData("actions");
};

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

// Dirty tracking
const isDirty = ref(false);

watch(
  macroData,
  (newVal) => {
    if (!initialData.value) return;
    isDirty.value = JSON.stringify(newVal) != initialData.value;
  },
  { deep: true }
);

watch(
  [() => macroData.value.actions.length, () => macroData.value.has_response],
  () => {
    if (errors.value.actions) validateData("actions");
    if (errors.value.response) validateData("response");
  },
);

// Validation
const validateData = (key?: string) => {
  const validateField = (key: string) => {
    switch (key) {
      case "title":
        errors.value.title = !macroData.value.title
          ? __("Title is required")
          : "";
        break;
      case "teams":
        errors.value.teams =
          macroData.value.available_for === "Team" &&
          !macroData.value.teams.length
            ? __("At least one team is required")
            : "";
        break;
      case "response": {
        const stripped = macroData.value.response
          ?.replace(/<[^>]*>/g, "")
          .trim() ?? "";
        errors.value.response =
          macroData.value.has_response && !stripped
            ? __("Response cannot be empty")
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
      default:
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

// Save / Update
const onSave = async () => {
  validateData();

  const firstError = Object.values(errors.value).find((e) => e);
  if (firstError) {
    toast.error(firstError);
    return;
  }

  await updateMacro();
};

const updateMacro = async () => {
  saving.value = true;
  try {
    const doc = await call("frappe.client.get", {
      doctype: "HDX Macro",
      name: macroData.value.name,
    });
    
    doc.title = macroData.value.title;
    doc.description = macroData.value.description;
    doc.available_for = macroData.value.available_for;
    doc.enabled = macroData.value.enabled ? 1 : 0;
    doc.teams = macroData.value.teams.map((team) => ({ team }));
    doc.actions = macroData.value.actions;
    doc.has_response = macroData.value.has_response ? 1 : 0;
    doc.response_type = macroData.value.response_type || "Communication";
    doc.response = macroData.value.response;
    
    await call("frappe.client.save", { doc });
    await getMacroData.reload();
    history.reload();
    isDirty.value = false;
    toast.success(__("Macro updated"));
  } catch (error) {
    toast.error(parseFrappeErrorMsg(error, __("Failed to save macro")));
  } finally {
    saving.value = false;
  }
};

const discardChanges = () => {
  if (getMacroData.data) {
    const data = getMacroData.data as MacroDocData;
    macroData.value = {
      name: data.name,
      title: data.title,
      description: data.description || "",
      available_for: data.available_for,
      enabled: Boolean(data.enabled ?? 1),
      teams: data.teams?.map((t: MacroDocRow) => t.team || "").filter(Boolean) || [],
      actions:
        data.actions?.map((a: MacroDocRow) => ({
          field: a.field || "",
          value: a.value || "",
        })) || [],
      has_response: Boolean(data.has_response),
      response_type: data.response_type || "Communication",
      response: data.response || "",
    };
  }
  initialData.value = JSON.stringify(macroData.value);
  isDirty.value = false;
};


</script>
