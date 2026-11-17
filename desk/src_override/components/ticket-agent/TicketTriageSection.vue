<!-- New file (no stock equivalent): AI triage panel in the ticket sidebar. It
     edits the ticket's hdx_* triage fields. Edits save straight to the ticket,
     which runs its "updated" triggers. A running or failed triage shows as a
     badge, with the error as the tooltip. A staged macro's values show tinted
     until they are sent. -->
<template>
  <Section v-if="triage?.status" :collapsible="true" :opened="false">
    <template #header="{ opened, toggle }">
      <div class="flex gap-2.5 items-center py-[13px] justify-between">
        <div class="flex items-center gap-2">
          <Tooltip :text="__('Manage triage for this ticket')">
            <span
              class="text-ink-gray-8 font-medium text-base cursor-pointer select-none"
              @click="toggle"
            >
              {{ __("Triage") }}
            </span>
          </Tooltip>
          <Tooltip v-if="statusBadge" :text="statusBadge.tooltip">
            <Badge
              :label="statusBadge.label"
              :theme="statusBadge.theme"
              variant="subtle"
            />
          </Tooltip>
        </div>
        <LucideChevronDown
          class="size-4 text-ink-gray-6 cursor-pointer"
          :class="{ 'rotate-180': opened }"
          @click="toggle"
        />
      </div>
    </template>
    <!-- TicketField gives these the same look as the other sidebar fields. -->
    <div class="space-y-2.5 pb-4 pt-0.5">
      <template v-for="field in triageFields" :key="field.fieldname">
        <TicketField
          v-if="field.visible"
          :class="{ 'macro-staged-field': field.staged }"
          :field="field"
          :value="field.value"
          @change="
            ({ fieldname, value }) => handleFieldUpdate(fieldname, value)
          "
        />
      </template>
    </div>
  </Section>
</template>

<script setup lang="ts">
import {
  HDXTicketTriageSymbol,
  HDXTriageAwaitingSymbol,
  HDXTriageReloadSymbol,
} from "@/hdx-types";
import { parseField } from "@/composables/formCustomisation";
import { getMeta } from "@/stores/meta";
import { Badge, call, toast, Tooltip } from "frappe-ui";
import { computed, inject } from "vue";
import Section from "@/components/Section.vue";
import TicketField from "../TicketField.vue";
import { TicketSymbol } from "@/types";
import {
  stagedUpdate,
  unstageField,
  useStagedMacro,
} from "@/composables/useStagedMacro";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { __ } from "@/translation";
import LucideChevronDown from "~icons/lucide/chevron-down";

const triage = inject(HDXTicketTriageSymbol);
const reloadTriage = inject(HDXTriageReloadSymbol, () => {});
const ticket = inject(TicketSymbol);
const isTicketAwaitingTriage = inject(
  HDXTriageAwaitingSymbol,
  computed(() => false),
);

// Locked while the ticket is closed or still waiting for its first triage.
const disabled = computed(
  () => ticket?.value?.doc?.status === "Closed" || isTicketAwaitingTriage.value,
);

// A completed triage shows no badge.
const statusBadge = computed(() => {
  if (triage?.value?.status === "Pending") {
    return {
      label: __("Running"),
      theme: "gray",
      tooltip: __("AI triage is running"),
    };
  }
  if (triage?.value?.status === "Failed") {
    return {
      label: __("Failed"),
      theme: "red",
      tooltip: triage.value.error || __("AI triage failed"),
    };
  }
  return null;
});

// Ticket fields agents may edit, mapped to their key in get_ticket_triage's
// data. Status and confidences are written only by the triage job.
const EDITABLE_FIELDS: Record<string, string> = {
  hdx_intent: "intent",
  hdx_sub_intent: "sub_intent",
  hdx_sentiment: "sentiment",
  hdx_language: "language",
  hdx_ai_priority: "priority",
  hdx_ai_summary: "summary",
};

// Intent and sub-intent names may be import keys, so options come from these
// methods to pick and show them by title.
const TITLED_OPTIONS: Record<string, string> = {
  hdx_intent: "frappe_helpdesk_essentials.ai_triage.api.get_intent_options",
  hdx_sub_intent:
    "frappe_helpdesk_essentials.ai_triage.api.get_sub_intent_options",
};

const { getFields: getTicketFields } = getMeta("HD Ticket");

const stagedMacroRef = computed(() =>
  useStagedMacro(String(ticket?.value?.doc?.name ?? "")),
);

const triageFields = computed(() => {
  const fieldsMeta = getTicketFields();
  if (!fieldsMeta || fieldsMeta.length === 0) return [];

  return fieldsMeta
    .filter((field) => field.fieldname in EDITABLE_FIELDS)
    .map((field) => {
      const parsed = parseField(field, ticket?.value?.doc ?? {});
      // Inside the Triage panel, "AI Intent" reads as "Intent".
      const label = (parsed?.label || field.fieldname).replace(/^AI /, "");
      const staged = stagedUpdate(stagedMacroRef.value.value, field.fieldname);
      return {
        label,
        staged: Boolean(staged),
        value: staged
          ? staged.value
          : (triage?.value?.[EDITABLE_FIELDS[field.fieldname]] ?? null),
        fieldtype: parsed?.fieldtype,
        doctype: parsed?.options || "",
        options: parsed?.options || "",
        placeholder: __("Enter {0}", [label]),
        readonly: false,
        disabled: disabled.value,
        url_method: TITLED_OPTIONS[field.fieldname] || "",
        fieldname: field.fieldname,
        required: false,
        visible: true,
      };
    });
});

async function handleFieldUpdate(fieldname: string, value: unknown) {
  const ticketId = ticket?.value?.doc?.name;
  if (disabled.value || !ticketId) return;
  unstageField(stagedMacroRef.value, fieldname);
  try {
    await call("frappe.client.set_value", {
      doctype: "HD Ticket",
      name: ticketId,
      fieldname,
      value,
    });
    toast.success(__("Triage updated"));
  } catch (error) {
    toast.error(parseFrappeErrorMsg(error, __("Could not update the triage")));
  } finally {
    reloadTriage();
  }
}
</script>

<style scoped>
.macro-staged-field :deep(button),
.macro-staged-field :deep(input),
.macro-staged-field :deep(textarea),
.macro-staged-field :deep([role="combobox"]) {
  @apply !border-outline-blue-2 !bg-surface-cyan-1 !text-ink-blue-7;
}
</style>
