<!-- New file (no stock equivalent): color picker for Color fields in the
     meta-driven forms. -->
<template>
  <div
    class="flex h-7 w-full items-center rounded border text-sm transition-colors dark:[color-scheme:dark] bg-surface-gray-2 text-ink-gray-8 placeholder-ink-gray-4 hover:border-outline-elevation-2 hover:bg-surface-gray-3 focus-within:bg-surface-base focus-within:border-outline-gray-4 focus-within:shadow-sm focus-within:ring-2 focus-within:ring-outline-gray-3"
    :class="disabled ? 'cursor-not-allowed opacity-60' : ''"
  >
    <!-- The swatch opens the hidden native color input inside it. -->
    <button
      type="button"
      class="relative ml-2 h-4 w-4 shrink-0 rounded-sm border border-outline-gray-2 focus:outline-none"
      :style="{ backgroundColor: displayValue }"
      :disabled="disabled"
      :title="__('Pick a color')"
      @click="disabled ? undefined : nativeInput?.click()"
    >
      <input
        ref="nativeInput"
        type="color"
        :value="displayValue"
        :disabled="disabled"
        class="absolute inset-0 h-full w-full cursor-pointer opacity-0"
        tabindex="-1"
        @input="onNativePick"
      />
    </button>

    <input
      ref="textInput"
      type="text"
      :value="textValue"
      :disabled="disabled"
      maxlength="7"
      placeholder="#000000"
      class="w-full bg-transparent px-2 py-1 font-mono text-sm text-ink-gray-8 placeholder-ink-gray-3 focus:outline-none disabled:cursor-not-allowed border-none focus:ring-0 focus:border-none"
      @input="onTextInput"
      @blur="onTextBlur"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { __ } from "@/translation";

const props = defineProps<{
  modelValue?: string;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: string): void;
}>();

const nativeInput = ref<HTMLInputElement | null>(null);
const textInput = ref<HTMLInputElement | null>(null);

const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;

// The text box content, which may be a partial hex while typing.
const textValue = ref(props.modelValue || "");

// Prefer the typed value so the swatch updates while typing.
const displayValue = computed(() => {
  if (HEX_COLOR.test(textValue.value)) return textValue.value;
  const modelColor = props.modelValue || "";
  return HEX_COLOR.test(modelColor) ? modelColor : "#000000";
});

// Follow external changes, but not while the user is typing in the box.
watch(
  () => props.modelValue,
  (color) => {
    if (document.activeElement !== textInput.value) {
      textValue.value = color || "";
    }
  }
);

function onNativePick(event: Event) {
  const color = (event.target as HTMLInputElement).value;
  textValue.value = color;
  emit("update:modelValue", color);
}

function onTextInput(event: Event) {
  let color = (event.target as HTMLInputElement).value;
  if (color && !color.startsWith("#")) color = "#" + color;
  textValue.value = color;
  if (HEX_COLOR.test(color)) {
    emit("update:modelValue", color);
  }
}

// An incomplete hex reverts to the last valid value.
function onTextBlur() {
  if (!HEX_COLOR.test(textValue.value)) {
    textValue.value = props.modelValue || "";
  }
}
</script>
