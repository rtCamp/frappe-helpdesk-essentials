<!-- New file (no stock equivalent): multi-tag filter control for
     view-controls/FilterInline. The value is a comma-separated tag list. -->
<template>
  <div class="flex flex-col gap-1">
    <Autocomplete
      placeholder="Search..."
      :options="filteredOptions"
      :value="null"
      :class="'[&_button]:h-7'"
      @update:query="onUpdateQuery"
      @change="onSelect"
    />
    <div v-if="selectedTags.length" class="flex flex-wrap gap-1 w-44">
      <Button
        v-for="tag in selectedTags"
        :key="tag"
        :label="tag"
        :tooltip="tag"
        theme="gray"
        variant="subtle"
        class="text-xs truncate max-w-44"
      >
        <template #suffix>
          <FeatherIcon class="h-3.5" name="x" @click.stop="removeTag(tag)" />
        </template>
      </Button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Autocomplete } from "@/components";
import { Button, FeatherIcon, createListResource } from "frappe-ui";
import { computed } from "vue";

const emit = defineEmits(["change"]);

const props = defineProps({
  modelValue: { type: String, required: false, default: "" },
  doctype: { type: String, required: true },
  searchField: { type: String, required: false, default: "name" },
  labelField: { type: String, required: false, default: "name" },
  valueField: { type: String, required: false, default: "name" },
  pageLength: { type: Number, required: false, default: 10 },
  customFilters: { type: Object, required: false, default: () => ({}) },
});

const selectedTags = computed(() =>
  props.modelValue
    ? props.modelValue
        .split(",")
        .map((tag) => tag.replace(/^%+|%+$/g, "").trim())
        .filter(Boolean)
    : []
);

const tagResource = createListResource({
  doctype: props.doctype,
  pageLength: props.pageLength,
  auto: true,
  fields: [props.labelField, props.searchField, props.valueField],
  filters: {
    [props.searchField]: ["like", "%%"],
    ...props.customFilters,
  },
});

const filteredOptions = computed(
  () =>
    tagResource.data
      ?.map((result) => ({
        label: result[props.labelField],
        value: result[props.valueField],
      }))
      .filter((option) => !selectedTags.value.includes(option.value)) || []
);

function onUpdateQuery(query: string) {
  tagResource.update({
    filters: {
      [props.searchField]: ["like", `%${query}%`],
      ...props.customFilters,
    },
  });
  tagResource.reload();
}

function onSelect(option: { label: string; value: string } | null) {
  if (!option) return;
  emit("change", [...selectedTags.value, option.value].join(","));
}

function removeTag(tag: string) {
  emit(
    "change",
    selectedTags.value.filter((selected) => selected !== tag).join(",")
  );
}
</script>
