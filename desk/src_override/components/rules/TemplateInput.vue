<!-- New file (no stock equivalent): single-line text input for rule email
     subjects. Typing {{ lists the template variables of useJinjaVariables, like
     the {{ list of TemplateEditor, and inserts the picked one as {{ path }}. -->
<template>
  <Popover
    v-model:open="open"
    trigger="manual"
    align="start"
    bare
    :auto-focus="false"
    :match-trigger-width="true"
  >
    <template #trigger>
      <input
        ref="inputRef"
        :value="modelValue"
        :placeholder="placeholder"
        :disabled="disabled"
        class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 py-1.5 text-sm text-ink-gray-9 placeholder:text-ink-gray-4 focus:border-outline-gray-3 focus:outline-none disabled:cursor-not-allowed disabled:bg-surface-gray-1 disabled:opacity-60"
        @input="onInput"
        @keydown="onKeyDown"
        @blur="open = false"
      />
    </template>
    <template #default>
      <div
        class="max-h-[300px] overflow-y-auto rounded-6 bg-surface-base p-1 shadow-lg"
      >
        <button
          v-for="(path, index) in items"
          :key="path"
          type="button"
          class="flex w-full items-center whitespace-nowrap rounded-5 px-2 py-1.5 text-sm text-ink-gray-9"
          :class="{ 'bg-surface-gray-2': index === selectedIndex }"
          @mousedown.prevent="insert(path)"
          @mouseover="selectedIndex = index"
        >
          {{ path }}
        </button>
      </div>
    </template>
  </Popover>
</template>

<script setup lang="ts">
import { useJinjaVariables } from "@/composables/useJinjaVariables";
import { Popover } from "frappe-ui";
import { computed, nextTick, ref } from "vue";

const props = withDefaults(
  defineProps<{
    modelValue: string;
    placeholder?: string;
    disabled?: boolean;
  }>(),
  { placeholder: "", disabled: false }
);

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const variables = useJinjaVariables();
const inputRef = ref<HTMLInputElement | null>(null);
const query = ref<string | null>(null);
const selectedIndex = ref(0);

// The unclosed {{ before the caret, if any.
function openTag(): RegExpExecArray | null {
  const input = inputRef.value;
  const caret = input?.selectionStart ?? props.modelValue.length;
  return /\{\{([^}]*)$/.exec(props.modelValue.slice(0, caret));
}

const items = computed(() => {
  if (query.value === null) return [];
  const needle = query.value.trim().toLowerCase();
  return variables.value.filter((path) => path.toLowerCase().includes(needle));
});

const open = computed({
  get: () => items.value.length > 0,
  set: (value: boolean) => {
    if (!value) query.value = null;
  },
});

function onInput(event: Event) {
  emit("update:modelValue", (event.target as HTMLInputElement).value);
  nextTick(() => {
    query.value = openTag()?.[1] ?? null;
    selectedIndex.value = 0;
  });
}

function onKeyDown(event: KeyboardEvent) {
  if (!open.value) return;
  const count = items.value.length;
  if (event.key === "ArrowDown") {
    selectedIndex.value = (selectedIndex.value + 1) % count;
  } else if (event.key === "ArrowUp") {
    selectedIndex.value = (selectedIndex.value + count - 1) % count;
  } else if (event.key === "Enter" || event.key === "Tab") {
    insert(items.value[selectedIndex.value]);
  } else if (event.key === "Escape") {
    // Closes the list only, not an enclosing dialog.
    event.stopPropagation();
    open.value = false;
  } else {
    return;
  }
  event.preventDefault();
}

function insert(path: string) {
  const input = inputRef.value;
  const match = openTag();
  if (!input || !match) return;
  const caret = input.selectionStart ?? props.modelValue.length;
  const start = caret - match[0].length;
  const insertion = `{{ ${path} }}`;
  emit(
    "update:modelValue",
    props.modelValue.slice(0, start) + insertion + props.modelValue.slice(caret)
  );
  open.value = false;
  nextTick(() => {
    input.focus();
    input.setSelectionRange(start + insertion.length, start + insertion.length);
  });
}
</script>
