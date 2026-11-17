<!-- New file (no stock equivalent): confirm dialog that lists a macro's field
     changes before it is applied to the selected tickets. -->
<template>
  <Dialog
    v-model="show"
    :options="{
      title: __('Apply Macro'),
      size: 'sm',
      actions: [
        {
          label: __('Confirm'),
          variant: 'solid',
          disabled: applying || actionsResource.loading || !!loadError,
          onClick: () => emit('confirm'),
        },
      ],
    }"
  >
    <template #body-content>
      <div class="flex flex-col gap-3 text-p-base text-ink-gray-7">
        <p>
          {{ __("Apply {0} to {1} ticket(s)?", [macro.title, shownCount]) }}
        </p>

        <div v-if="actionsResource.loading" class="flex justify-center py-2">
          <LoadingIndicator :scale="3" />
        </div>

        <p v-else-if="loadError" class="text-ink-red-4">
          {{ __("Could not load this macro's actions. Close and try again.") }}
        </p>

        <template v-else>
          <template v-if="fieldActions.length">
            <p class="text-ink-gray-6">
              {{ __("Ticket fields this macro sets:") }}
            </p>
            <ul class="flex flex-col gap-1 rounded bg-surface-gray-1 px-3 py-2">
              <li
                v-for="action in fieldActions"
                :key="action.field"
                class="flex gap-2"
              >
                <span class="min-w-24 shrink-0 text-ink-gray-6">{{
                  action.label
                }}</span>
                <span class="font-medium text-ink-gray-8">
                  {{ describeMacroValue(action.value, __("(clear)")) }}
                </span>
              </li>
            </ul>
          </template>
          <p v-else class="text-ink-gray-6">
            {{ __("This macro sets no ticket field.") }}
          </p>
          <p class="text-sm text-ink-gray-5">
            {{
              __(
                "Any tag, follower or response actions of this macro are applied as well.",
              )
            }}
          </p>
        </template>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Dialog, LoadingIndicator, createResource } from "frappe-ui";
import type { MacroListItem } from "@/hdx-types";
import { describeMacroValue } from "@/utils/hdxMacro";
import { __ } from "@/translation";

interface MacroFieldAction {
  field: string;
  label: string;
  fieldtype: string;
  options: string | null;
  value: string | null;
}

const props = defineProps<{
  macro: MacroListItem;
  ticketCount: number;
  applying?: boolean;
}>();

const show = defineModel<boolean>({ default: false });

const emit = defineEmits<{
  (event: "confirm"): void;
}>();

const loadError = ref(false);
// Frozen while open so the closing dialog does not flash "0 ticket(s)".
const shownCount = ref(props.ticketCount);
let fetchSeq = 0;

const actionsResource = createResource({
  url: "frappe_helpdesk_essentials.rules.macros.get_macro_actions",
  makeParams: () => ({ macro_name: props.macro.name }),
});

const fieldActions = computed<MacroFieldAction[]>(
  () => actionsResource.data?.actions ?? [],
);

watch(
  show,
  (open) => {
    if (!open) return;
    shownCount.value = props.ticketCount;
    loadError.value = false;
    actionsResource.data = null;
    const fetchId = ++fetchSeq;
    // The global error toast reports the failure. A superseded fetch is ignored.
    actionsResource.fetch().catch(() => {
      if (fetchId !== fetchSeq) return;
      // frappe-ui restores the previous data on failure, so clear it again.
      actionsResource.data = null;
      loadError.value = true;
    });
  },
  { immediate: true },
);
</script>
