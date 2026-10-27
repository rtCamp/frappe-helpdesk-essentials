<!-- New file (no stock equivalent): picker for Frappe Tags stored as a comma-separated string; can create new tags. -->
<template>
  <Popover
    v-model:show="showPopover"
    placement="bottom-start"
    :match-target-width="true"
  >
    <template #target>
      <div
        class="flex h-7 items-center gap-1 rounded border bg-surface-gray-2 px-2 py-1 w-full cursor-text overflow-hidden focus:bg-surface-base focus:border-outline-gray-4 focus:shadow-none focus:ring-0 focus-visible:ring-0 focus-visible:ring-outline-gray-3"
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
          class="flex-1 min-w-[80px] h-7 border-none bg-transparent text-sm outline-none p-0 focus:ring-0"
          @focus="onFocus"
          @keydown.enter.prevent="onEnter"
          @keydown.backspace="onBackspace"
          @keydown.escape="isOpen = false"
        />
      </div>
    </template>
    <template #body>
      <!-- The #body slot renders unstyled (popover-class has no effect since
           frappe-ui beta.24), so the list draws its own panel. -->
      <ul
        class="max-h-48 overflow-hidden overflow-y-auto rounded-lg bg-surface-elevation-2 py-1 shadow-2xl ring-1 ring-black ring-opacity-5"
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

const props = defineProps<{
  modelValue: string;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: string): void;
}>();

const inputRef = ref<HTMLInputElement | null>(null);
const query = ref("");
const isOpen = ref(false);
const suggestions = ref<string[]>([]);

// Only show the Popover when there are options to display.
const showPopover = computed({
  get: () => isOpen.value && dropdownOptions.value.length > 0,
  set: (open: boolean) => {
    isOpen.value = open;
  },
});

function focusInput() {
  inputRef.value?.focus();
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

async function selectTag(tag: string) {
  const isNew = !suggestions.value.includes(tag);
  if (isNew) {
    try {
      await call("frappe.client.insert", {
        doc: { doctype: "Tag", name: tag },
      });
      suggestions.value = [...suggestions.value, tag];
    } catch {
      // Another request may have created the tag already; select it anyway.
    }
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
