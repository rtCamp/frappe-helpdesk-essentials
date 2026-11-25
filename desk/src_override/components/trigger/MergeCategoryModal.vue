<!-- New file (no stock equivalent): merge trigger categories. -->
<template>
  <Dialog v-model="showDialog" :title="__('Merge with another category')">
    <template #default>
      <p class="text-p-base text-ink-gray-8 mb-4">
        This will move all triggers of the
        <span class="whitespace-nowrap font-semibold">{{ categoryTitle }}</span>
        category to the selected category. This change is irreversible!
      </p>
      <Link
        v-model="toCategory"
        class="form-control"
        doctype="HDX Trigger Category"
        :placeholder="__('Select Category')"
        :label="__('Category')"
        :page-length="100"
        :filters="{ name: ['!=', categoryId] }"
      />
    </template>
    <template #actions>
      <Button
        class="w-full"
        variant="solid"
        :label="__('Merge')"
        :loading="mergeCategoryResource.loading"
        @click="handleMerge"
      />
    </template>
  </Dialog>
</template>
<script setup lang="ts">
import { ref } from "vue";
import { Button, createResource, Dialog, toast } from "frappe-ui";
import { Link } from "@/components";
import { __ } from "@/translation";

const props = defineProps<{
  categoryId: string;
  categoryTitle: string;
}>();
const emit = defineEmits(["success"]);
const showDialog = defineModel<boolean>();

const toCategory = ref("");

const mergeCategoryResource = createResource({
  url: "frappe_helpdesk_essentials.rules.api.merge_category",
  onSuccess() {
    showDialog.value = false;
    toCategory.value = "";
    emit("success");
  },
  onError(err: { messages?: string[]; message?: string }) {
    toast.error(
      err?.messages?.[0] || err?.message || __("Failed to merge category")
    );
  },
});

function handleMerge() {
  if (!toCategory.value) {
    toast.error(__("Please select a category"));
    return;
  }
  mergeCategoryResource.submit({
    source: props.categoryId,
    target: toCategory.value,
  });
}
</script>
