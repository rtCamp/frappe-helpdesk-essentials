<!-- Overrides helpdesk desk/src/components/CommunicationArea.vue: adds Apply Macro, opened by a button
     or by "/" outside editors. A macro with a response fills the reply or comment editor and stages its
     field changes, which the editor sends with the message. "Apply now" applies the staged changes alone.
     A macro without a response applies at once. -->
<template>
  <div class="comm-area">
    <div
      class="flex justify-between gap-3 border-t px-6 md:px-5 py-4 md:py-2.5"
    >
      <div class="flex gap-1.5 items-center">
        <Button
          ref="sendEmailRef"
          variant="ghost"
          :label="__('Reply')"
          :class="[
            showEmailBox ? '!bg-surface-gray-4 hover:!bg-surface-gray-3' : '',
          ]"
          @click="toggleEmailBox()"
        >
          <template #prefix>
            <EmailIcon class="h-4" />
          </template>
        </Button>
        <Button
          variant="ghost"
          :label="__('Comment')"
          :class="[
            showCommentBox ? '!bg-surface-gray-4 hover:!bg-surface-gray-3' : '',
          ]"
          @click="toggleCommentBox()"
        >
          <template #prefix>
            <CommentIcon class="h-4" />
          </template>
        </Button>
        <Button
          v-if="doctype === 'HD Ticket'"
          variant="ghost"
          :label="__('Apply Macro')"
          @click="openMacroSelector"
        >
          <template #prefix>
            <LucideZap class="h-4" />
          </template>
        </Button>
        <TypingIndicator :ticketId="ticketId" />
      </div>
    </div>
    <div
      v-if="stagedMacro"
      class="mx-6 md:mx-5 mb-2 flex items-center gap-2 rounded-lg border border-outline-gray-1 bg-surface-gray-1 ps-3 pe-1.5 py-1 text-sm"
    >
      <LucideZap class="size-3 shrink-0 text-ink-gray-6" />
      <Tooltip
        :text="stagedMacro.updates.map((update) => update.text).join(', ')"
      >
        <span class="min-w-0 truncate text-ink-gray-7">
          {{
            __("{0}: {1} change(s) apply when you send", [
              stagedMacro.title,
              stagedMacro.updates.length,
            ])
          }}
        </span>
      </Tooltip>
      <Button
        class="ms-auto shrink-0"
        variant="ghost"
        size="xs"
        :label="__('Apply now')"
        :loading="applyingNow"
        @click="applyStagedNow"
      />
      <Button
        class="shrink-0"
        variant="ghost"
        size="xs"
        icon="lucide-x"
        :label="__('Discard the macro\'s changes')"
        @click="stagedMacro = null"
      />
    </div>
    <Transition name="slide">
      <div
        v-show="showEmailBox"
        ref="emailBoxRef"
        @keydown.ctrl.enter.capture.stop="submitEmail"
        @keydown.meta.enter.capture.stop="submitEmail"
        @keydown.esc.capture.stop="showEmailBox = false"
      >
        <div class="overflow-hidden">
          <EmailEditor
            ref="emailEditorRef"
            :label="
              isMobileView ? 'Send' : isMac ? 'Send (⌘ + ⏎)' : 'Send (Ctrl + ⏎)'
            "
            :placeholder="__('Hi John, we are looking into this issue.')"
            :ticketId="ticketId"
            :to-emails="toEmails"
            :cc-emails="ccEmails"
            :bcc-emails="bccEmails"
            @submit="
              () => {
                showEmailBox = false;
                emit('update');
              }
            "
            @discard="
              () => {
                showEmailBox = false;
              }
            "
          />
        </div>
      </div>
    </Transition>
    <Transition name="slide">
      <div
        v-show="showCommentBox"
        ref="commentBoxRef"
        @keydown.ctrl.enter.capture.stop="submitComment"
        @keydown.meta.enter.capture.stop="submitComment"
        @keydown.esc.capture.stop="showCommentBox = false"
      >
        <div class="overflow-hidden">
          <CommentTextEditor
            ref="commentTextEditorRef"
            :label="
              isMobileView
                ? 'Comment'
                : isMac
                  ? 'Comment (⌘ + ⏎)'
                  : 'Comment (Ctrl + ⏎)'
            "
            :ticketId="ticketId"
            :editable="showCommentBox"
            :doctype="doctype"
            placeholder="@John could you please look into this?"
            @submit="
              () => {
                showCommentBox = false;
                emit('update');
              }
            "
            @discard="
              () => {
                showCommentBox = false;
              }
            "
          />
        </div>
      </div>
    </Transition>
    <MacroSelectorModal
      v-if="showMacroSelectorModal"
      v-model="showMacroSelectorModal"
      :ticket-id="ticketId"
      @preview="onMacroPreview"
    />
  </div>
</template>

<script setup lang="ts">
import { CommentTextEditor, EmailEditor, TypingIndicator } from "@/components";
import { CommentIcon, EmailIcon } from "@/components/icons/";
import { useDevice } from "@/composables";
import { useScreenSize } from "@/composables/screen";
import { useShortcut } from "@/composables/shortcuts";
import { showCommentBox, showEmailBox } from "@/pages/ticket/modalStates";
import { onClickOutside } from "@vueuse/core";
import { Tooltip, call, toast } from "frappe-ui";
import { reloadTicket } from "@/composables/useTicket";
import {
  type StagedUpdate,
  useStagedMacro,
} from "@/composables/useStagedMacro";
import { onMounted, onUnmounted, ref, watch } from "vue";
import LucideZap from "~icons/lucide/zap";
import MacroSelectorModal from "./MacroSelectorModal.vue";
import type { MacroListItem, MacroPreviewResult } from "@/hdx-types";
import { describeMacroValue } from "@/utils/hdxMacro";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { __ } from "@/translation";

const emit = defineEmits(["update"]);
const content = defineModel("content");
const { isMac } = useDevice();
const { isMobileView } = useScreenSize();
let doc = defineModel();
const emailEditorRef = ref(null);
const commentTextEditorRef = ref(null);
const emailBoxRef = ref(null);
const commentBoxRef = ref(null);

function toggleEmailBox() {
  if (showCommentBox.value) {
    showCommentBox.value = false;
  }
  showEmailBox.value = !showEmailBox.value;
}

function toggleCommentBox() {
  if (showEmailBox.value) {
    showEmailBox.value = false;
  }
  showCommentBox.value = !showCommentBox.value;
}

function submitEmail() {
  if (emailEditorRef.value.submitMail()) {
    emit("update");
  }
}

function submitComment() {
  if (commentTextEditorRef.value.submitComment()) {
    emit("update");
  }
}

const showMacroSelectorModal = ref(false);

function openMacroSelector() {
  showMacroSelectorModal.value = true;
}

const applyingNow = ref(false);

function stagedUpdates(preview: MacroPreviewResult): StagedUpdate[] {
  return preview.field_updates.map((update) => ({
    field: update.field,
    label: update.label,
    value: update.new_value,
    text: `${update.label}: ${describeMacroValue(update.new_value, __("(clear)"))}`,
  }));
}

// The macro's changes, without the fields the agent has set by hand since staging it.
async function applyMacroNow(
  macroName: string,
  title: string,
  updates: StagedUpdate[],
  skip: string[] = [],
) {
  await call("frappe_helpdesk_essentials.rules.macros.submit_ticket_changes", {
    ticket_id: props.ticketId,
    macro_name: macroName,
    skip_fields: skip,
  });
  if (updates.length)
    toast.success(
      __("Applied {0}: {1}", [
        title,
        updates.map((update) => update.text).join(", "),
      ]),
    );
  reloadTicket(props.ticketId);
  emit("update");
}

// Applies the staged changes on their own. The message stays in the editor.
async function applyStagedNow() {
  if (!stagedMacro.value) return;
  applyingNow.value = true;
  const { name, title, updates, skip } = stagedMacro.value;
  try {
    await applyMacroNow(name, title, updates, skip);
    stagedMacro.value = null;
  } catch (error) {
    toast.error(parseFrappeErrorMsg(error, __("Could not apply the macro")));
  } finally {
    applyingNow.value = false;
  }
}

// With a response, the macro's changes are staged and the editor sends them with
// the message in one request. Without a response they apply immediately.
async function onMacroPreview(payload: {
  macro: MacroListItem;
  preview: MacroPreviewResult;
}) {
  showMacroSelectorModal.value = false;
  if (!props.ticketId) return;
  const { macro, preview } = payload;
  const updates = stagedUpdates(preview);

  if (!preview.response) {
    try {
      await applyMacroNow(macro.name, macro.title, updates);
    } catch (error) {
      toast.error(parseFrappeErrorMsg(error, __("Could not apply the macro")));
    }
    return;
  }

  // One macro's changes wait for the message at a time; staging another would drop the first one's changes
  // while its text stays in the editor.
  if (
    updates.length &&
    stagedMacro.value &&
    stagedMacro.value.name !== macro.name
  ) {
    toast.error(
      __(
        "{0} is waiting to be sent with your message. Send or remove it before picking another macro.",
        [stagedMacro.value.title],
      ),
    );
    return;
  }
  if (updates.length)
    stagedMacro.value = {
      name: macro.name,
      title: macro.title,
      updates,
      skip: [],
    };
  const isComment = preview.response_type === "Comment";
  showCommentBox.value = isComment;
  showEmailBox.value = !isComment;
  const editorRef = isComment
    ? commentTextEditorRef.value?.editor
    : emailEditorRef.value?.editor;
  const editor = editorRef?.value || editorRef;
  if (editor?.commands) {
    // As its own paragraph, after what is already written.
    const response = /^\s*<(p|div|ul|ol|h[1-6]|blockquote|table|pre)\b/i.test(
      preview.response,
    )
      ? preview.response
      : `<p>${preview.response}</p>`;
    if (editor.getText?.()?.trim?.())
      editor.chain().focus("end").insertContent(response).run();
    else editor.commands.setContent(response);
  }
}

// "/" opens the macro selector when no input, editor or dialog has focus.
function handleMacroShortcut(event: KeyboardEvent) {
  if (props.doctype !== "HD Ticket") return;
  if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey)
    return;
  const active = document.activeElement as HTMLElement | null;
  if (
    active instanceof HTMLInputElement ||
    active instanceof HTMLTextAreaElement
  )
    return;
  if (active?.isContentEditable || active?.closest('[role="dialog"]')) return;
  event.preventDefault();
  openMacroSelector();
}
onMounted(() => document.addEventListener("keydown", handleMacroShortcut));
onUnmounted(() => document.removeEventListener("keydown", handleMacroShortcut));

function splitIfString(str: string | string[]) {
  if (typeof str === "string") {
    return str.split(",");
  }
  return str;
}

function replyToEmail(data: object) {
  showEmailBox.value = true;

  emailEditorRef.value.addToReply(
    data.content,
    splitIfString(data.to),
    splitIfString(data.cc),
    splitIfString(data.bcc),
  );
}

const props = defineProps({
  doctype: {
    type: String,
    default: "HD Ticket",
  },
  ticketId: {
    type: String,
    default: null,
  },
  toEmails: {
    type: Array,
    default: () => [],
  },
  ccEmails: {
    type: Array,
    default: () => [],
  },
  bccEmails: {
    type: Array,
    default: () => [],
  },
});

// Field changes of a picked macro, sent with the next reply or comment.
const stagedMacro = useStagedMacro(props.ticketId);

watch(
  () => showEmailBox.value,
  (value) => {
    if (value) {
      emailEditorRef.value?.editor?.commands?.focus("start");
    }
  },
);

watch(
  () => showCommentBox.value,
  (value) => {
    if (value) {
      commentTextEditorRef.value?.editor?.commands?.focus();
    }
  },
);

useShortcut("r", () => {
  toggleEmailBox();
});
useShortcut("c", () => {
  toggleCommentBox();
});

defineExpose({
  replyToEmail,
  toggleEmailBox,
  toggleCommentBox,
  editor: emailEditorRef,
});

const IGNORED_SELECTORS = [
  ".tippy-box",
  ".tippy-content",
  ".PopoverContent",
  '[role="dialog"]',
  '[role="presentation"]',
  '[role="menu"]',
  ".dialog-overlay",
  // Grammarly suggestions appear outside the box, allow them to stop collapsing.
  "grammarly-extension",
  "grammarly-popups",
  "[data-grammarly-part]",
];

// `ignore` is only consulted on pointerdown, which dialogs stop, so the click
// through has to be checked too. Without this a dialog button closes the box.
function isIgnored(event: Event): boolean {
  const target = event.target as HTMLElement | null;
  return Boolean(target?.closest?.(IGNORED_SELECTORS.join(", ")));
}

onClickOutside(
  emailBoxRef,
  (event) => {
    if (showEmailBox.value && !isIgnored(event)) {
      showEmailBox.value = false;
    }
  },
  {
    ignore: IGNORED_SELECTORS,
  },
);

onClickOutside(
  commentBoxRef,
  (event) => {
    if (showCommentBox.value && !isIgnored(event)) {
      showCommentBox.value = false;
    }
  },
  {
    ignore: IGNORED_SELECTORS,
  },
);
</script>

<style>
@media screen and (max-width: 640px) {
  .comm-area {
    width: 100vw;
  }
}

.slide-enter-active,
.slide-leave-active {
  display: grid;
  transition: grid-template-rows 0.25s ease;
}
.slide-enter-from,
.slide-leave-to {
  grid-template-rows: 0fr;
}
.slide-enter-to,
.slide-leave-from {
  grid-template-rows: 1fr;
}
</style>
