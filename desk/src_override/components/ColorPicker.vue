<!-- New file (no stock equivalent): colour picker for Color fields in the meta-driven forms. -->
<template>
  <div
    class="flex h-7 w-full items-center rounded border text-sm transition-colors dark:[color-scheme:dark]
           bg-surface-gray-2 text-ink-gray-8 placeholder-ink-gray-4
           hover:border-outline-elevation-2 hover:bg-surface-gray-3
           focus-within:bg-surface-base focus-within:border-outline-gray-4 focus-within:shadow-sm focus-within:ring-2 focus-within:ring-outline-gray-3"
    :class="disabled ? 'cursor-not-allowed opacity-60' : ''"
  >
    <!-- Color swatch — clicks the hidden native color input -->
    <button
      type="button"
      class="relative ml-2 h-4 w-4 shrink-0 rounded-sm border border-outline-gray-2 focus:outline-none"
      :style="{ backgroundColor: displayValue }"
      :disabled="disabled"
      :title="__('Pick a color')"
      @click="disabled ? undefined : nativeInput?.click()"
    >
      <!-- Hidden native color input anchored to the swatch -->
      <input
        ref="nativeInput"
        type="color"
        :value="displayValue"
        :disabled="disabled"
        class="absolute inset-0 h-full w-full cursor-pointer opacity-0"
        tabindex="-1"
        @input="onNativePick"
      >
    </button>

    <!-- Text input for direct hex editing -->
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
    >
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

// What the text box shows while the user is typing (may be a partial/invalid hex)
const textValue = ref(props.modelValue || "");

// What the color swatch previews — prefers live textValue so it updates instantly while typing
const displayValue = computed(() => {
  if (/^#[0-9a-fA-F]{6}$/.test(textValue.value)) return textValue.value;
  const v = props.modelValue || "";
  return /^#[0-9a-fA-F]{6}$/.test(v) ? v : "#000000";
});

// Keep textValue in sync when modelValue changes externally
watch(() => props.modelValue, (v) => {
  if (document.activeElement !== textInput.value) {
    textValue.value = v || "";
  }
});

function onNativePick(e: Event) {
  const val = (e.target as HTMLInputElement).value;
  textValue.value = val;
  emit("update:modelValue", val);
}

function onTextInput(e: Event) {
  let val = (e.target as HTMLInputElement).value;
  // Prepend # if user types without it
  if (val && !val.startsWith("#")) val = "#" + val;
  textValue.value = val;
  if (/^#[0-9a-fA-F]{6}$/.test(val)) {
    emit("update:modelValue", val);
  }
}

function onTextBlur() {
  // On blur, if value is invalid reset to last valid modelValue
  if (!/^#[0-9a-fA-F]{6}$/.test(textValue.value)) {
    textValue.value = props.modelValue || "";
  }
}
</script>
