<!-- New file (no stock equivalent): move triggers to another category. -->
<template>
  <Dialog v-model="showDialog" :options="{ title: __('Move To'), actions }">
    <template #body-content>
      <div class="flex flex-col flex-1 gap-3">
        <Link
          v-model="category"
          class="form-control"
          doctype="HDX Trigger Category"
          :placeholder="__('Select Category')"
          :label="__('Category')"
          :page-length="100"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { createResource, Dialog, toast } from "frappe-ui";
import { Link } from "@/components";
import { __ } from "@/translation";

const props = defineProps<{
  triggers: string[];
}>();
const emit = defineEmits(["success"]);
const showDialog = defineModel<boolean>();

const category = ref("");

const moveToCategoryResource = createResource({
  url: "frappe_helpdesk_essentials.rules.api.move_to_category",
  onSuccess() {
    showDialog.value = false;
    category.value = "";
    emit("success");
  },
  onError(err: { messages?: string[]; message?: string }) {
    toast.error(
      err?.messages?.[0] || err?.message || __("Failed to move triggers"),
    );
  },
});

const actions = computed(() => [
  {
    label: __("Move"),
    variant: "solid",
    loading: moveToCategoryResource.loading,
    onClick: () => {
      if (!category.value) {
        toast.error(__("Please select a category"));
        return;
      }
      moveToCategoryResource.submit({
        category: category.value,
        triggers: props.triggers,
      });
    },
  },
]);
</script>
