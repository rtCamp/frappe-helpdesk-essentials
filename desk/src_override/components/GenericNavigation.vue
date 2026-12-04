<!-- New file (no stock equivalent): previous/next arrows on the trigger, automation and macro pages. -->
<template>
  <div class="flex gap-1">
    <Tooltip
      :text="
        getPrevious()
          ? __('Go to previous: {0}', [getPrevious()])
          : __('No previous record')
      "
      :disabled="disableLeft"
    >
      <Button
        :icon="LucideChevronLeft"
        variant="ghost"
        :disabled="disableLeft"
        @click="goToPrevious()"
      />
    </Tooltip>
    <Tooltip
      :text="
        getNext() ? __('Go to next: {0}', [getNext()]) : __('No next record')
      "
      :disabled="disableRight"
    >
      <Button
        :icon="LucideChevronRight"
        variant="ghost"
        :disabled="disableRight"
        @click="goToNext()"
      />
    </Tooltip>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { Button, Tooltip } from "frappe-ui";
import LucideChevronLeft from "~icons/lucide/chevron-left";
import LucideChevronRight from "~icons/lucide/chevron-right";
import { useShortcut } from "@helpdesk/shared/shortcuts";
import { useRecordNavigation } from "@/composables/useGenericNavigation";
import { __ } from "@/translation";

const props = defineProps<{
  doctype: string;
  currentId: string;
  routeName: string;
  idParam: string;
}>();

const {
  ids,
  currentIndex,
  goToNext,
  goToPrevious,
  getNext,
  getPrevious,
  initNavigation,
} = useRecordNavigation(props.doctype, props.routeName, props.idParam);

// Init on mount and re-init whenever currentId changes (route param change reuses the component).
onMounted(() => initNavigation(props.currentId));
watch(
  () => props.currentId,
  (id) => initNavigation(id)
);

const disableLeft = computed(
  () => !ids.value.length || currentIndex.value === 0
);

const disableRight = computed(
  () => ids.value.length <= 1 || currentIndex.value >= ids.value.length - 1
);

onMounted(() => {
  useShortcut({ key: ">", shift: true }, () => {
    if (!disableRight.value) goToNext();
  });

  useShortcut({ key: "<", shift: true }, () => {
    if (!disableLeft.value) goToPrevious();
  });
});
</script>
