<!-- New file (no stock equivalent): rich-text editor for rule and macro
     messages. Typing {{ suggests the template variables of useJinjaVariables;
     the toolbar sits below the text and is hidden when not editable. -->
<template>
  <Editor
    :model-value="modelValue"
    :extensions="extensions"
    :editable="editable"
    :placeholder="placeholder"
    :upload-function="uploadPublic"
    @update:model-value="emit('update:modelValue', $event ?? '')"
  >
    <div v-bind="$attrs">
      <EditorContent :class="['prose-sm max-w-full', editorClass]" />
      <EditorFixedMenu
        v-if="editable"
        class="overflow-x-auto"
        :items="fullToolbar"
      />
    </div>
  </Editor>
</template>

<script setup lang="ts">
import { buildEditorExtensions, fullToolbar } from "@/components/editor/config";
import { useJinjaVariables } from "@/composables/useJinjaVariables";
import { uploadFunction } from "@/utils";
import { createFieldAutocomplete } from "@helpdesk/shared/tiptap";
import { Extension } from "@tiptap/core";
import { Plugin } from "@tiptap/pm/state";
import { Editor, EditorContent, EditorFixedMenu } from "frappe-ui/editor";

defineOptions({ inheritAttrs: false });

withDefaults(
  defineProps<{
    modelValue: string;
    placeholder?: string;
    editable?: boolean;
    editorClass?: string;
  }>(),
  {
    placeholder: "",
    editable: true,
    editorClass: "min-h-[80px] max-h-48 overflow-y-auto",
  }
);

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const variables = useJinjaVariables();

// The {{ list renders in the body, outside an enclosing dialog. A press on it
// must not reach the dialog, which would close as if clicked outside, nor take
// the focus from the editor.
const KeepSuggestionsInDialog = Extension.create({
  name: "keepSuggestionsInDialog",
  addProseMirrorPlugins() {
    const onPress = (event: Event) => {
      if (!(event.target as Element).closest?.("[data-suggestion-popup]"))
        return;
      event.stopPropagation();
      if (event.type === "mousedown") event.preventDefault();
    };
    return [
      new Plugin({
        view() {
          document.addEventListener("pointerdown", onPress, true);
          document.addEventListener("mousedown", onPress, true);
          return {
            destroy() {
              document.removeEventListener("pointerdown", onPress, true);
              document.removeEventListener("mousedown", onPress, true);
            },
          };
        },
      }),
    ];
  },
});

const [kit, ...extensions] = buildEditorExtensions({
  extra: [
    createFieldAutocomplete(() =>
      variables.value.map((path) => ({ label: path, value: path }))
    ),
    KeepSuggestionsInDialog,
  ],
});
// Autolink would turn a variable such as {{ ticket.contact }} into a link.
extensions.unshift(kit.configure({ link: { autolink: false } }));

// Images in messages go out by email, so they are uploaded public.
function uploadPublic(file: File, options?: { signal?: AbortSignal }) {
  return uploadFunction(file, null, null, false, options);
}
</script>
