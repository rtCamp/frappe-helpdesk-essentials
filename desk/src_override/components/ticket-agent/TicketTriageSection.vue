<!-- New file (no stock equivalent): the ticket sidebar's AI triage panel. Edits save straight to the ticket's
     HDX Ticket Triage row (no draft); system fields stay out, as in the macro and rule field lists. -->
<template>
  <Section v-if="triage?.name" :collapsible="true" :opened="false">
    <template #header="{ opened, toggle }">
      <div class="flex gap-2.5 items-center py-[13px] justify-between">
        <Tooltip text="Manage triage for this ticket">
          <span class="text-ink-gray-8 font-medium text-base cursor-pointer select-none" @click="toggle"> Triage </span>
        </Tooltip>
        <LucideChevronDown
          class="size-4 text-ink-gray-6 cursor-pointer"
          :class="{ 'rotate-180': opened }"
          @click="toggle"
        />
      </div>
    </template>
    <!-- Rendered through TicketField so triage rows carry the same horizontal FieldLabel + flat control
         styling as the Overview and More Details sections. -->
    <div class="space-y-2.5 pb-4 pt-0.5">
      <template v-for="field in triageFields" :key="field.fieldname">
        <TicketField
          v-if="field.visible"
          :field="field"
          :value="field.value"
          @change="({ fieldname, value }) => handleFieldUpdate(fieldname, value)"
        />
      </template>
    </div>
  </Section>
</template>

<script setup lang="ts">
import { HDXTicketTriageSymbol, HDXTriageReloadSymbol } from "@/hdx-types";
import { parseField } from "@/composables/formCustomisation";
import { getMeta } from "@/stores/meta";
import { call, toast, Tooltip } from "frappe-ui";
import { computed, inject, type Ref } from "vue";
import Section from "@/components/Section.vue";
import TicketField from "../TicketField.vue";
import { TicketSymbol } from "@/types";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { HDX_DOCTYPES } from "@/utils/hdxConstants";
import { __ } from "@/translation";
import LucideChevronDown from "~icons/lucide/chevron-down";

const triage = inject(HDXTicketTriageSymbol);
const reloadTriage = inject(HDXTriageReloadSymbol, () => {});
const ticket = inject(TicketSymbol);
const isTicketAwaitingTriage = inject<Ref<boolean>>("isTicketAwaitingTriage", computed(() => false));

// Locked while the ticket is closed or still waiting for its first triage.
const disabled = computed(
  () => ticket?.value?.doc?.status === "Closed" || isTicketAwaitingTriage.value
);

// Mirrors READ_ONLY_FIELDS in frappe_helpdesk_extended/ai_triage/fields.py.
const EXCLUDED_FIELDS = new Set([
  "ticket",
  "status",
  "model",
  "triaged_at",
  "tokens_in",
  "tokens_out",
  "raw_response",
  "error",
  "confidence_intent",
  "confidence_sentiment",
  "confidence_language",
]);

const LAYOUT_FIELDTYPES = new Set(["Section Break", "Column Break", "Tab Break", "HTML", "Fold", "Heading"]);

// Intents and sub-intents may be named by an explicit key; pick and show them by title.
const TITLED_OPTIONS: Record<string, string> = {
  intent: "frappe_helpdesk_extended.ai_triage.api.get_intent_options",
  sub_intent: "frappe_helpdesk_extended.ai_triage.api.get_sub_intent_options",
};

const { getFields: getTriageFields } = getMeta(HDX_DOCTYPES.TICKET_TRIAGE);

const triageFields = computed(() => {
  const fieldsMeta = getTriageFields();
  if (!fieldsMeta || fieldsMeta.length === 0) return [];

  return fieldsMeta
    .filter((f) => !LAYOUT_FIELDTYPES.has(f.fieldtype) && !EXCLUDED_FIELDS.has(f.fieldname))
    .map((f) => {
      const parsed = parseField(f, triage?.value ?? {});
      return {
        label: parsed?.label || f.fieldname,
        value: triage?.value?.[f.fieldname] ?? null,
        fieldtype: parsed?.fieldtype,
        doctype: parsed?.options || "",
        options: parsed?.options || "",
        placeholder: `Enter ${parsed?.label || f.fieldname}`,
        readonly: Boolean(parsed?.read_only),
        disabled: Boolean(parsed?.read_only) || disabled.value,
        url_method: TITLED_OPTIONS[f.fieldname] || "",
        fieldname: f.fieldname,
        required: false,
        visible: parsed?.display_via_depends_on && !parsed?.hidden,
      };
    });
});

async function handleFieldUpdate(fieldname: string, value: unknown) {
  if (disabled.value || !triage?.value?.name) return;
  try {
    await call("frappe.client.set_value", {
      doctype: HDX_DOCTYPES.TICKET_TRIAGE,
      name: triage.value.name,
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
