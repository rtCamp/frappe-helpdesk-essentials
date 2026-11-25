<!-- New file (no stock equivalent): picker for Frappe Tags stored as a comma-separated string; can create new tags. -->
<template>
  <Popover
    v-model:open="showPopover"
    trigger="manual"
    align="start"
    bare
    :auto-focus="false"
    :match-trigger-width="true"
  >
    <template #trigger>
      <div
        class="flex h-7 items-center gap-1 rounded-4 border bg-surface-gray-2 px-2 py-1 w-full overflow-hidden focus:bg-surface-base focus:border-outline-gray-4 focus:shadow-none focus:ring-0 focus-visible:ring-0 focus-visible:ring-outline-gray-3"
        :class="disabled ? 'cursor-not-allowed opacity-50' : 'cursor-text'"
        @click="focusInput"
      >
        <Badge
          v-for="tag in selectedTags"
          :key="tag"
          variant="outline"
          size="lg"
          class="flex items-center justify-center !bg-surface-base border"
        >
          {{ tag }}
          <button
            v-if="!disabled"
            type="button"
            class="ml-0.5"
            @mousedown.prevent="removeTag(tag)"
          >
            <LucideX class="h-3 w-3" />
          </button>
        </Badge>
        <input
          ref="inputRef"
          v-model="query"
          :placeholder="selectedTags.length ? '' : __('Search or add tags...')"
          :disabled="disabled"
          class="flex-1 min-w-[80px] h-7 border-none bg-transparent text-sm outline-none p-0 focus:ring-0 disabled:cursor-not-allowed"
          @focus="onFocus"
          @keydown.enter.prevent="onEnter"
          @keydown.backspace="onBackspace"
          @keydown.escape="onEscape"
        />
      </div>
    </template>
    <template #default>
      <!-- A bare popover renders unstyled, so the list draws its own panel. -->
      <ul
        class="max-h-48 overflow-hidden overflow-y-auto rounded-6 bg-surface-elevation-2 py-1 shadow-2xl ring-1 ring-black ring-opacity-5"
      >
        <li
          v-for="option in dropdownOptions"
          :key="option.value"
          class="cursor-pointer px-3 py-1.5 text-xs text-ink-gray-7 hover:bg-surface-gray-2"
          @mousedown.prevent="selectTag(option.value)"
        >
          {{ option.label }}
        </li>
      </ul>
    </template>
  </Popover>
</template>

<script setup lang="ts">
import { Badge, Popover, createResource, call } from "frappe-ui";
import { __ } from "@/translation";
import { computed, ref, watch } from "vue";
import LucideX from "~icons/lucide/x";

const props = withDefaults(
  defineProps<{
    modelValue: string;
    /** Shows the tags read-only: no typing, list or removing. */
    disabled?: boolean;
  }>(),
  { disabled: false }
);

const emit = defineEmits<{
  (e: "update:modelValue", value: string): void;
}>();

const inputRef = ref<HTMLInputElement | null>(null);
const query = ref("");
const isOpen = ref(false);
const suggestions = ref<string[]>([]);

// Only show the Popover when there are options to display.
const showPopover = computed({
  get: () =>
    !props.disabled && isOpen.value && dropdownOptions.value.length > 0,
  set: (open: boolean) => {
    isOpen.value = open;
  },
});

function focusInput() {
  if (!props.disabled) inputRef.value?.focus();
}

const selectedTags = computed<string[]>(() => {
  return props.modelValue
    ? props.modelValue
        .split(",")
        .map((tag) => tag.trim())
        .filter(Boolean)
    : [];
});

function setTags(tags: string[]) {
  emit("update:modelValue", tags.join(","));
}

// Selects at once and creates a new tag in the background, so text typed
// while the request runs starts the next tag.
function selectTag(tag: string) {
  if (!suggestions.value.includes(tag)) {
    suggestions.value = [...suggestions.value, tag];
    call("frappe.client.insert", { doc: { doctype: "Tag", name: tag } }).catch(
      // Another request may have created the tag already.
      () => {}
    );
  }
  if (!selectedTags.value.includes(tag)) {
    setTags([...selectedTags.value, tag]);
  }
  query.value = "";
  isOpen.value = true;
}

function removeTag(tag: string) {
  setTags(selectedTags.value.filter((selected) => selected !== tag));
}

function onEnter() {
  const typed = query.value.trim();
  if (!typed) return;
  const firstOption = dropdownOptions.value[0];
  selectTag(firstOption ? firstOption.value : typed);
}

function onBackspace() {
  if (!query.value && selectedTags.value.length) {
    removeTag(selectedTags.value[selectedTags.value.length - 1]);
  }
}

// Escape closes only the open list; the event must not reach an enclosing
// dialog, which closes on Escape too.
function onEscape(event: KeyboardEvent) {
  if (!showPopover.value) return;
  event.stopPropagation();
  isOpen.value = false;
}

function onFocus() {
  isOpen.value = true;
  if (!suggestions.value.length) {
    suggestionsResource.submit({ doctype: "HD Ticket", txt: "" });
  }
}

const suggestionsResource = createResource({
  url: "frappe.desk.doctype.tag.tag.get_tags",
  auto: false,
  onSuccess: (data: string[]) => {
    suggestions.value = data || [];
  },
});

watch(query, (text) => {
  suggestionsResource.submit({ doctype: "HD Ticket", txt: text });
  isOpen.value = true;
});

const dropdownOptions = computed(() => {
  const typed = query.value.trim();
  const needle = typed.toLowerCase();

  const options = suggestions.value
    .filter((tag) => !selectedTags.value.includes(tag))
    .filter((tag) => !needle || tag.toLowerCase().includes(needle))
    .map((tag) => ({ label: tag, value: tag }));

  // Offer to create the typed tag unless it already exists.
  if (
    typed &&
    !suggestions.value.some((tag) => tag.toLowerCase() === needle) &&
    !selectedTags.value.some((tag) => tag.toLowerCase() === needle)
  ) {
    options.unshift({ label: `+ ${__("Create")} "${typed}"`, value: typed });
  }

  return options;
});

suggestionsResource.submit({ doctype: "HD Ticket", txt: "" });
</script>
