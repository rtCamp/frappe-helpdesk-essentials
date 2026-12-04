<!-- New file (no stock equivalent): Apply Macro on the ticket page, opened by `open()` or by "/" outside
     editors, and the bar of the macro staged on the ticket, styled like stock SavedReplyActions. A macro
     with a response emits `response` (its HTML, and whether it is a comment) for the reply or comment
     editor and stages its field changes, which the editor sends with the message. "Apply now" applies the
     staged changes alone. A macro without a response applies at once. `update` follows every change the
     bar applies to the ticket. -->
<template>
  <div
    v-if="staged"
    class="mx-6 md:mx-5 mb-2 flex items-center gap-2 rounded-6 border border-outline-gray-1 bg-surface-gray-1 ps-3 pe-1.5 py-1 text-sm"
  >
    <LucideZap class="size-3 shrink-0 text-ink-gray-6" />
    <Tooltip :text="staged.updates.map((update) => update.text).join(', ')">
      <span class="min-w-0 truncate text-ink-gray-7">
        {{
          __("{0}: {1} change(s) apply when you send", [
            staged.title,
            staged.updates.length,
          ])
        }}
      </span>
    </Tooltip>
    <Button
      class="ms-auto shrink-0"
      variant="ghost"
      size="xs"
      :label="__('Apply now')"
      :loading="applying"
      @click="applyStagedNow"
    />
    <Button
      class="shrink-0"
      variant="ghost"
      size="xs"
      icon="lucide-x"
      :label="__('Discard the macro\'s changes')"
      @click="staged = null"
    />
  </div>
  <MacroSelectorModal
    v-if="showSelector"
    v-model="showSelector"
    :ticket-id="ticketId"
    @preview="onMacroPreview"
  />
</template>

<script setup lang="ts">
import {
  SUBMIT_TICKET_CHANGES,
  type StagedMacro,
  useStagedMacro,
} from "@/composables/useStagedMacro";
import { reloadTicket } from "@/composables/useTicket";
import type { MacroListItem, MacroPreviewResult } from "@/hdx-types";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import { describeMacroValue } from "@/utils/hdxMacro";
import { useShortcut } from "@helpdesk/shared/shortcuts";
import { Button, call, toast, Tooltip } from "frappe-ui";
import { ref } from "vue";
import LucideZap from "~icons/lucide/zap";
import MacroSelectorModal from "../MacroSelectorModal.vue";

const props = defineProps<{ ticketId: string }>();

const emit = defineEmits<{
  response: [html: string, isComment: boolean];
  update: [];
}>();

const staged = useStagedMacro(props.ticketId);
const showSelector = ref(false);

function open() {
  showSelector.value = true;
}

useShortcut("/", open);

const applying = ref(false);

// The macro's changes, without the fields the agent has set by hand since staging it.
async function applyMacro(macro: StagedMacro) {
  await call(SUBMIT_TICKET_CHANGES, {
    ticket_id: props.ticketId,
    macro_name: macro.name,
    skip_fields: macro.skip,
  });
  if (macro.updates.length)
    toast.success(
      __("Applied {0}: {1}", [
        macro.title,
        macro.updates.map((update) => update.text).join(", "),
      ])
    );
  reloadTicket(props.ticketId);
  emit("update");
}

// The staged changes on their own. The message stays in the editor.
async function applyStagedNow() {
  if (!staged.value) return;
  applying.value = true;
  try {
    await applyMacro(staged.value);
    staged.value = null;
  } catch (error) {
    getErrorMessage(error, true, __("Could not apply the macro"));
  } finally {
    applying.value = false;
  }
}

// With a response, the macro's changes are staged and the editor sends them with
// the message in one request. Without a response they apply immediately.
async function onMacroPreview({
  macro,
  preview,
}: {
  macro: MacroListItem;
  preview: MacroPreviewResult;
}) {
  showSelector.value = false;
  const updates = preview.field_updates.map((update) => ({
    field: update.field,
    label: update.label,
    value: update.new_value,
    text: `${update.label}: ${describeMacroValue(update.new_value)}`,
  }));
  const picked = { name: macro.name, title: macro.title, updates, skip: [] };

  if (!preview.response) {
    try {
      await applyMacro(picked);
    } catch (error) {
      getErrorMessage(error, true, __("Could not apply the macro"));
    }
    return;
  }

  // One macro's changes wait for the message at a time; staging another would drop the first one's changes
  // while its text stays in the editor.
  if (updates.length && staged.value && staged.value.name !== macro.name) {
    toast.error(
      __(
        "{0} is waiting to be sent with your message. Send or remove it before picking another macro.",
        [staged.value.title]
      )
    );
    return;
  }
  if (updates.length)
    staged.value = { ...picked, responseType: preview.response_type };
  // As its own paragraph, after what is already in the editor.
  const html = /^\s*<(p|div|ul|ol|h[1-6]|blockquote|table|pre)\b/i.test(
    preview.response
  )
    ? preview.response
    : `<p>${preview.response}</p>`;
  emit("response", html, preview.response_type === "Comment");
}

defineExpose({ open });
</script>
