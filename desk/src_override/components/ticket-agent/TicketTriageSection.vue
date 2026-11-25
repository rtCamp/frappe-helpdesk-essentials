<!-- New file (no stock equivalent): AI triage panel in the ticket sidebar. It
     edits the ticket's hdx_* triage fields. Edits save straight to the ticket,
     which runs its "updated" triggers. A running or failed triage shows as a
     badge, with the error as the tooltip. A staged macro's values show tinted
     until they are sent. -->
<template>
  <Section
    v-if="triage?.status"
    label="Triage"
    tooltip="Manage triage for this ticket"
    :opened="false"
  >
    <template #actions>
      <Tooltip v-if="statusBadge" :text="statusBadge.tooltip">
        <Badge
          :label="statusBadge.label"
          :theme="statusBadge.theme"
          variant="subtle"
        />
      </Tooltip>
    </template>
    <!-- TicketField gives these the same look as the other sidebar fields. -->
    <div class="space-y-2.5 pb-4 pt-0.5">
      <TicketField
        v-for="field in triageFields"
        :key="field.fieldname"
        :class="{ 'macro-staged-field': isStaged(field.fieldname) }"
        :field="field"
        :value="field.value"
        @change="({ fieldname, value }) => handleFieldUpdate(fieldname, value)"
      />
    </div>
  </Section>
</template>

<script setup lang="ts">
import { parseField } from "@/composables/fieldDependsOn";
import { useTicketStagedMacro } from "@/composables/useStagedMacro";
import { injectTicketTriage } from "@/composables/useTicketTriage";
import { getMeta } from "@/stores/meta";
import { __ } from "@/translation";
import { TicketSymbol } from "@/types";
import { getErrorMessage } from "@/utils";
import { Badge, call, toast, Tooltip } from "frappe-ui";
import { computed, inject } from "vue";
import Section from "../Section.vue";
import TicketField from "../TicketField.vue";

const { triage, reloadTriage, isAwaitingTriage } = injectTicketTriage()!;
const ticket = inject(TicketSymbol)!;
const { isStaged, shownValue, unstage } = useTicketStagedMacro(
  () => ticket.value.doc?.name
);

// Locked while the ticket is closed or still waiting for its first triage.
const disabled = computed(
  () => ticket.value.doc?.status === "Closed" || isAwaitingTriage.value
);

// A completed triage shows no badge.
const statusBadge = computed(() => {
  if (triage.value?.status === "Pending") {
    return {
      label: __("Running"),
      theme: "gray",
      tooltip: __("AI triage is running"),
    };
  }
  if (triage.value?.status === "Failed") {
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

const { getFields } = getMeta("HD Ticket");

const triageFields = computed(() =>
  (getFields() || [])
    .filter((field) => field.fieldname in EDITABLE_FIELDS)
    .map((field) => {
      const parsed = parseField(field, ticket.value.doc ?? {});
      // Inside the Triage panel, "AI Intent" reads as "Intent".
      const label = (parsed?.label || field.fieldname).replace(/^AI /, "");
      return {
        label,
        value: shownValue(
          field.fieldname,
          triage.value?.[EDITABLE_FIELDS[field.fieldname]] ?? null
        ),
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
    })
);

async function handleFieldUpdate(fieldname: string, value: unknown) {
  const ticketId = ticket.value.doc?.name;
  if (disabled.value || !ticketId) return;
  unstage(fieldname);
  try {
    await call("frappe.client.set_value", {
      doctype: "HD Ticket",
      name: ticketId,
      fieldname,
      value,
    });
    toast.success(__("Triage updated"));
  } catch (error) {
    getErrorMessage(error, true, __("Could not update the triage"));
  } finally {
    reloadTriage();
  }
}
</script>
