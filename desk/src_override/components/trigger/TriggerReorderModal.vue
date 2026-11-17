<!-- New file (no stock equivalent): drag-and-drop dialog that orders trigger categories and the triggers in them. -->
<template>
  <Dialog
    v-model="show"
    :options="{
      title: __('Reorder Triggers'),
      size: 'xl',
    }"
  >
    <template #body-content>
      <div v-if="loading" class="flex justify-center py-10">
        <LoadingIndicator :scale="5" />
      </div>
      <div
        v-else-if="!localData.length"
        class="text-center text-sm text-ink-gray-4 py-10"
      >
        {{ __("No triggers found") }}
      </div>
      <div v-else class="flex flex-col gap-2 max-h-[60vh] overflow-y-auto pr-1">
        <p class="text-xs text-ink-gray-4 mb-1">
          {{
            __(
              "Drag categories and triggers to set the execution order. Triggers run top to bottom. Uncategorized triggers can be dragged into a category.",
            )
          }}
        </p>

        <draggable
          v-model="localData"
          item-key="id"
          handle=".category-handle"
          animation="150"
          ghost-class="opacity-40"
        >
          <template #item="{ element: cat }">
            <div
              class="border border-outline-gray-1 rounded-lg bg-surface-base mb-2"
            >
              <div
                class="flex items-center gap-2 px-3 py-2 bg-surface-gray-1 rounded-t-lg border-b border-outline-gray-1"
              >
                <span
                  class="category-handle text-ink-gray-4 hover:text-ink-gray-5"
                  :class="
                    cat.id ? 'cursor-grab active:cursor-grabbing' : 'invisible'
                  "
                >
                  <LucideGripVertical class="h-4 w-4" />
                </span>
                <span class="text-sm font-semibold text-ink-gray-7 flex-1">{{
                  cat.label
                }}</span>
                <span class="text-xs text-ink-gray-4"
                  >{{ cat.triggers.length }} {{ __("trigger(s)") }}</span
                >
              </div>

              <!-- Uncategorized triggers can leave their group but nothing can be dropped into it. -->
              <draggable
                v-model="cat.triggers"
                item-key="name"
                handle=".trigger-handle"
                animation="150"
                ghost-class="opacity-40"
                :group="
                  cat.id
                    ? 'triggers'
                    : { name: 'triggers', pull: true, put: false }
                "
              >
                <template #item="{ element: trigger }">
                  <div
                    class="flex items-center gap-2 px-3 py-2 border-b border-outline-gray-1 last:border-b-0 hover:bg-surface-gray-1"
                  >
                    <span
                      class="trigger-handle cursor-grab active:cursor-grabbing text-ink-gray-2 hover:text-ink-gray-4"
                    >
                      <LucideGripVertical class="h-3.5 w-3.5" />
                    </span>
                    <span
                      class="text-sm flex-1"
                      :class="
                        trigger.disabled
                          ? 'text-ink-gray-4 line-through'
                          : 'text-ink-gray-7'
                      "
                    >
                      {{ trigger.trigger_name }}
                    </span>
                    <span
                      v-if="trigger.disabled"
                      class="text-xs text-ink-gray-4 bg-surface-gray-2 rounded px-1.5 py-0.5"
                    >
                      {{ __("Disabled") }}
                    </span>
                  </div>
                </template>
                <template #header>
                  <div
                    v-if="!cat.triggers.length"
                    class="text-xs text-ink-gray-4 px-3 py-2 italic"
                  >
                    {{ __("No triggers") }}
                  </div>
                </template>
              </draggable>
            </div>
          </template>
        </draggable>
      </div>
    </template>

    <template #actions>
      <div class="flex w-full justify-end gap-2">
        <Button :label="__('Cancel')" @click="show = false" />
        <Button
          :label="__('Save Order')"
          variant="solid"
          :loading="saving"
          :disabled="loading"
          @click="handleSave"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import {
  Button,
  call,
  createResource,
  Dialog,
  LoadingIndicator,
  toast,
} from "frappe-ui";
import { ref, watch } from "vue";
import draggable from "vuedraggable";
import LucideGripVertical from "~icons/lucide/grip-vertical";

interface TriggerItem {
  name: string;
  trigger_name: string;
  trigger_category: string;
  trigger_order: number;
  disabled: boolean;
}

interface CategoryItem {
  id: string;
  label: string;
  order: number;
  triggers: TriggerItem[];
}

const show = defineModel<boolean>({ default: false });
const emit = defineEmits<{ (e: "success"): void }>();

const localData = ref<CategoryItem[]>([]);
const saving = ref(false);

const orderedData = createResource({
  url: "frappe_helpdesk_essentials.rules.api.get_triggers_ordered",
  method: "GET",
  auto: false,
  onSuccess(data: CategoryItem[]) {
    localData.value = data.map((category) => ({
      ...category,
      triggers: [...category.triggers],
    }));
  },
  onError() {
    toast.error(__("Failed to load triggers"));
  },
});

const loading = ref(false);
watch(show, (isOpen) => {
  if (isOpen) {
    loading.value = true;
    orderedData.fetch().finally(() => {
      loading.value = false;
    });
  }
});

async function handleSave() {
  saving.value = true;
  try {
    const payload = localData.value.map((category, categoryIndex) => ({
      id: category.id,
      order: categoryIndex + 1,
      triggers: category.triggers.map((trigger, triggerIndex) => ({
        name: trigger.name,
        order: triggerIndex + 1,
        category: category.id,
      })),
    }));
    await call("frappe_helpdesk_essentials.rules.api.reorder_triggers", {
      data: payload,
    });
    toast.success(__("Order saved"));
    show.value = false;
    emit("success");
  } catch (err: unknown) {
    const error = err as { messages?: string[]; message?: string };
    toast.error(
      error?.messages?.[0] || error?.message || __("Failed to save order"),
    );
  } finally {
    saving.value = false;
  }
}
</script>
