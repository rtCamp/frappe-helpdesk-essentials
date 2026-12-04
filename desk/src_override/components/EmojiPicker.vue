<!-- New file (no stock equivalent): emoji field for sentiment icons, on the
     @framework/ui field contract (field + v-model). Offers a short list or any
     pasted emoji. -->
<template>
  <div class="flex flex-col gap-1.5">
    <FormLabel v-if="field?.label" :label="field.label" />
    <Popover trigger="manual" align="start" bare>
      <template #trigger="{ open, setOpen }">
        <Button
          size="md"
          class="w-full !justify-start"
          :class="{ 'text-2xl leading-none': modelValue }"
          :label="modelValue || __('Pick an emoji')"
          :disabled="field?.readOnly"
          @click="setOpen(!open)"
        />
      </template>
      <template #default="{ close }">
        <div
          class="my-3 w-64 rounded-6 bg-surface-elevation-2 p-3 shadow-xl ring-1 ring-black ring-opacity-5"
        >
          <div class="grid grid-cols-8 gap-1">
            <button
              v-for="emoji in EMOJIS"
              :key="emoji"
              type="button"
              class="h-7 w-7 rounded-4 text-lg hover:bg-surface-gray-2"
              :class="{ 'bg-surface-gray-3': emoji === modelValue }"
              @click="
                emit('update:modelValue', emoji);
                close();
              "
            >
              {{ emoji }}
            </button>
          </div>
          <FormControl
            class="mt-3"
            type="text"
            :placeholder="__('Or paste any emoji')"
            :model-value="modelValue"
            @update:model-value="
              (value: string) => emit('update:modelValue', value.trim())
            "
          />
        </div>
      </template>
    </Popover>
  </div>
</template>

<script setup lang="ts">
import { Button, FormControl, FormLabel, Popover } from "frappe-ui";
import { __ } from "@/translation";

defineProps<{
  modelValue?: string;
  field?: { label?: string; readOnly?: boolean };
}>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const EMOJIS = [
  "😀",
  "😊",
  "🙂",
  "😐",
  "😕",
  "🙁",
  "😟",
  "😢",
  "😭",
  "😠",
  "😡",
  "🤬",
  "😤",
  "😩",
  "😫",
  "😰",
  "😱",
  "🤔",
  "😌",
  "😍",
  "🥳",
  "👍",
  "👎",
  "🙏",
  "❤️",
  "💔",
  "⚠️",
  "🔥",
  "✅",
  "❌",
  "❓",
  "⭐",
];
</script>
