<!-- New file (no stock equivalent): an emoji picker for sentiment icons: a short list to pick from, or paste any
     emoji. Exposes `togglePopover` / `isOpen` to its default slot and works with v-model. -->
<template>
  <Popover transition="default">
    <template #target="{ togglePopover, isOpen }">
      <slot v-bind="{ isOpen, togglePopover }">
        <span class="text-base">{{ modelValue || "" }}</span>
      </slot>
    </template>
    <template #body="{ togglePopover }">
      <div class="my-3 w-64 rounded-lg bg-surface-modal p-3 shadow-xl ring-1 ring-black ring-opacity-5">
        <div class="grid grid-cols-8 gap-1">
          <button
            v-for="emoji in EMOJIS"
            :key="emoji"
            type="button"
            class="h-7 w-7 rounded text-lg hover:bg-surface-gray-2"
            :class="{ 'bg-surface-gray-3': emoji === modelValue }"
            @click="pick(emoji, togglePopover)"
          >
            {{ emoji }}
          </button>
        </div>
        <FormControl
          class="mt-3"
          type="text"
          :placeholder="__('Or paste any emoji')"
          :model-value="modelValue"
          @update:model-value="(value: string) => emit('update:modelValue', value.trim())"
        />
      </div>
    </template>
  </Popover>
</template>

<script setup lang="ts">
import { FormControl, Popover } from "frappe-ui";
import { __ } from "@/translation";

defineProps<{ modelValue?: string }>();
const emit = defineEmits<{ (e: "update:modelValue", value: string): void }>();

const EMOJIS = [
  "😀", "😊", "🙂", "😐", "😕", "🙁", "😟", "😢",
  "😭", "😠", "😡", "🤬", "😤", "😩", "😫", "😰",
  "😱", "🤔", "😌", "😍", "🥳", "👍", "👎", "🙏",
  "❤️", "💔", "⚠️", "🔥", "✅", "❌", "❓", "⭐",
];

function pick(emoji: string, togglePopover: () => void) {
  emit("update:modelValue", emoji);
  togglePopover();
}
</script>
