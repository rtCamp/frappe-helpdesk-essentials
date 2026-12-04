<!-- New file (no stock equivalent): one row of the Settings > Views list (enable/disable, delete). -->
<template>
  <div
    class="grid grid-cols-12 items-center gap-4 rounded-4 cursor-pointer hover:bg-surface-gray-1"
    @click="openView"
  >
    <div class="col-span-10 pl-2 h-14 flex items-center gap-2">
      <component
        :is="getIcon(data.icon)"
        v-if="data.icon"
        class="flex size-4 shrink-0 items-center justify-center text-ink-gray-7"
      />
      <span class="text-base text-ink-gray-7 font-medium truncate">{{
        data.label
      }}</span>
      <Badge
        v-if="data.is_default"
        variant="subtle"
        theme="blue"
        size="sm"
        :label="__('Default')"
      />
    </div>
    <div class="col-span-2 flex justify-between items-center pr-2" @click.stop>
      <Switch
        size="sm"
        :model-value="!data.hdx_disabled"
        @update:model-value="onToggle"
      />
      <!-- Standard views shipped with Helpdesk cannot be deleted. -->
      <Button
        v-if="!data.is_standard"
        icon="lucide-trash-2"
        variant="ghost"
        @click="confirmDelete"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { inject, type Ref } from "vue";
import { Switch, Badge, toast, Button, call } from "frappe-ui";
import { __ } from "@/translation";
import { getErrorMessage, getIcon } from "@/utils";
import { globalStore } from "@/stores/globalStore";
import type { ViewsActiveScreen } from "./Views.vue";
import { views } from "@/composables/useView";

const props = defineProps({
  data: {
    type: Object,
    required: true,
  },
});

const viewsListData = inject<{ reload: () => void }>("viewsListData");
const viewsActiveScreen = inject<Ref<ViewsActiveScreen>>("viewsActiveScreen")!;

const { $dialog } = globalStore();

function openView() {
  viewsActiveScreen.value = { screen: "view", data: props.data };
}

function confirmDelete() {
  $dialog({
    title: __("Delete View"),
    message: __('Are you sure you want to delete "{0}"?', [props.data.label]),
    actions: [
      {
        label: __("Delete"),
        variant: "solid",
        theme: "red",
        async onClick({ close }: { close: () => void }) {
          try {
            await call("frappe.client.delete", {
              doctype: "HD View",
              name: props.data.name,
            });
            viewsListData?.reload();
            views.reload();
            toast.success(__("View deleted"));
          } catch {
            toast.error(__("Failed to delete view"));
          }
          close();
        },
      },
    ],
  });
}

const onToggle = async (enabled: boolean) => {
  const newDisabled = !enabled;
  try {
    await call("frappe.client.set_value", {
      doctype: "HD View",
      name: props.data.name,
      fieldname: "hdx_disabled",
      value: newDisabled ? 1 : 0,
    });
  } catch (error) {
    getErrorMessage(error, true, __("Failed to update view"));
    return;
  }
  viewsListData?.reload();
  // The sidebar lists only enabled views.
  views.reload();
  toast.success(newDisabled ? __("View disabled") : __("View enabled"));
};
</script>
