<!-- New file (no stock equivalent): text input with v-model that suggests Jinja
     variables after {{ and inserts the picked one as {{ variable }}. -->
<template>
  <div class="relative">
    <input
      ref="inputRef"
      :value="modelValue"
      :placeholder="placeholder"
      :disabled="disabled"
      :class="[
        'w-full rounded border border-outline-gray-2 bg-surface-base px-3 py-1.5 text-sm text-ink-gray-9',
        'placeholder:text-ink-gray-4 focus:border-outline-gray-3 focus:outline-none',
        disabled ? 'opacity-60 cursor-not-allowed bg-surface-gray-1' : '',
        $attrs.class,
      ]"
      v-bind="omitClass($attrs)"
      @input="onInput"
      @keydown="onKeyDown"
      @blur="onBlur"
    />

    <JinjaDropdown
      :active="dropState.active"
      :items="dropState.items"
      :selected-index="dropState.selectedIndex"
      :anchor-rect="dropState.anchorRect"
      @select="insertVariable"
      @hover="(index) => (dropState.selectedIndex = index)"
    />
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, nextTick } from "vue";
import type { JinjaVar } from "@/composables/useJinjaVariables";
import { useJinjaVariables } from "@/composables/useJinjaVariables";
import JinjaDropdown from "./JinjaDropdown.vue";

defineOptions({ inheritAttrs: false });

const props = defineProps<{
  modelValue: string;
  placeholder?: string;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: string];
}>();

const inputRef = ref<HTMLInputElement | null>(null);
const { filterVars } = useJinjaVariables();

const dropState = reactive({
  active: false,
  items: [] as JinjaVar[],
  selectedIndex: 0,
  anchorRect: null as { top: number; left: number; bottom: number } | null,
});

function omitClass(attrs: Record<string, unknown>) {
  return Object.fromEntries(
    Object.entries(attrs).filter(([key]) => key !== "class")
  );
}

function refreshDropdown() {
  const input = inputRef.value;
  if (!input) return;

  const cursor = input.selectionStart ?? props.modelValue.length;
  const textBefore = props.modelValue.slice(0, cursor);
  const match = /\{\{([^}]*)$/.exec(textBefore);

  if (match) {
    const query = match[1].trimStart();
    const items = filterVars(query);
    dropState.items = items;
    if (dropState.selectedIndex >= items.length) dropState.selectedIndex = 0;
    dropState.active = items.length > 0;

    const rect = input.getBoundingClientRect();
    dropState.anchorRect = {
      top: rect.top,
      left: rect.left,
      bottom: rect.bottom,
    };
  } else {
    dropState.active = false;
  }
}

function onInput(event: Event) {
  if (props.disabled) return;
  emit("update:modelValue", (event.target as HTMLInputElement).value);
  nextTick(refreshDropdown);
}

function onKeyDown(event: KeyboardEvent) {
  if (!dropState.active) return;

  if (event.key === "ArrowDown") {
    event.preventDefault();
    dropState.selectedIndex =
      (dropState.selectedIndex + 1) % dropState.items.length;
  } else if (event.key === "ArrowUp") {
    event.preventDefault();
    dropState.selectedIndex =
      (dropState.selectedIndex + dropState.items.length - 1) %
      dropState.items.length;
  } else if (event.key === "Enter" || event.key === "Tab") {
    const item = dropState.items[dropState.selectedIndex];
    if (item) {
      event.preventDefault();
      insertVariable(item);
    }
  } else if (event.key === "Escape") {
    event.preventDefault();
    dropState.active = false;
  }
}

// Delayed so a click on a suggestion lands before the dropdown closes.
function onBlur() {
  setTimeout(() => {
    dropState.active = false;
  }, 150);
}

function insertVariable(item: JinjaVar) {
  const input = inputRef.value;
  if (!input) return;

  const cursor = input.selectionStart ?? props.modelValue.length;
  const textBefore = props.modelValue.slice(0, cursor);
  const match = /\{\{([^}]*)$/.exec(textBefore);
  if (!match) return;

  const startPos = cursor - match[0].length;
  const insertion = `{{ ${item.value} }}`;
  const newValue =
    props.modelValue.slice(0, startPos) +
    insertion +
    props.modelValue.slice(cursor);

  emit("update:modelValue", newValue);
  dropState.active = false;

  nextTick(() => {
    const newCursor = startPos + insertion.length;
    input.setSelectionRange(newCursor, newCursor);
    input.focus();
  });
}
</script>
