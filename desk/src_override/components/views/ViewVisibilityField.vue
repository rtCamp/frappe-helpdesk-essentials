<!-- New file (no stock equivalent): who sees a view: only its owner, everyone, or the members of chosen teams. Only managers share views; others are offered Private and the current choice. -->
<template>
  <div>
    <div class="mb-1.5 text-base text-ink-gray-5">
      {{ __("Visibility") }}
    </div>
    <FormControl
      v-model="choice"
      type="select"
      size="sm"
      :options="options"
      :disabled="disabled || !visibility"
    />
  </div>
  <div v-if="choice === 'team'">
    <div class="mb-1.5 text-base text-ink-gray-5">
      {{ __("Teams") }} <span class="text-ink-red-3">*</span>
    </div>
    <LinkMultiSelect
      v-model="teams"
      doctype="HD Team"
      :filters="{ disabled: 0 }"
      :placeholder="__('Select teams')"
      :disabled="disabled"
    />
  </div>
</template>

<script setup lang="ts">
import LinkMultiSelect from "@/components/frappe-ui/LinkMultiSelect.vue";
import {
  isViewManager,
  toViewVisibility,
  visibilityChoice,
} from "@/composables/viewPermissions";
import type {
  ViewVisibility,
  ViewVisibilityChoice,
} from "@/composables/viewPermissions";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import { call, FormControl } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{
  // Load the stored visibility of this HD View into the model.
  viewName?: string;
  disabled?: boolean;
}>();

// null while the stored visibility loads, so the caller can hold back saving.
const visibility = defineModel<ViewVisibility | null>();

const choice = computed({
  get: () => visibilityChoice(visibility.value),
  set: (value: ViewVisibilityChoice) => {
    visibility.value = toViewVisibility(value, teams.value);
  },
});

const teams = computed({
  get: () => (visibility.value?.hdx_teams ?? []).map((row) => row.team),
  set: (value: string[]) => {
    visibility.value = toViewVisibility(choice.value, value);
  },
});

const options = computed(() =>
  [
    { label: __("Private"), value: "private" },
    { label: __("Public"), value: "public" },
    { label: __("Team"), value: "team" },
  ].filter(
    (option) =>
      isViewManager() ||
      option.value === "private" ||
      option.value === choice.value
  )
);

if (props.viewName) {
  visibility.value = null;
  call("frappe.client.get", { doctype: "HD View", name: props.viewName })
    .then((doc) => {
      visibility.value = toViewVisibility(
        visibilityChoice(doc),
        (doc.hdx_teams || []).map((row: { team: string }) => row.team)
      );
    })
    .catch((error) =>
      getErrorMessage(
        error,
        true,
        __(
          "Could not load this view's visibility. Close the dialog and try again."
        )
      )
    );
} else if (!visibility.value) {
  visibility.value = toViewVisibility("private");
}
</script>
