<!-- New file (no stock equivalent): create/rename a trigger category. -->
<template>
  <Dialog
    v-model="showDialog"
    :options="{ title: dialogTitle, actions: actionButton }"
  >
    <template #body-content>
      <div class="flex flex-col flex-1 gap-3">
        <textarea
          ref="titleRef"
          v-model="newTitle"
          class="text-base rounded py-1.5 px-2 border border-[--surface-gray-2] bg-surface-gray-2 placeholder-ink-gray-4 hover:border-outline-elevation-2 hover:bg-surface-gray-3 focus:bg-surface-base focus:border-outline-gray-4 focus:shadow-sm focus:ring-0 focus-visible:ring-2 focus-visible:ring-outline-gray-3 text-ink-gray-8 transition-colors w-full block"
          :placeholder="__('Support Issues')"
          :rows="1"
          maxlength="50"
          autofocus
          @input="
            (event: Event) => {
              const target = event.target as HTMLTextAreaElement;
              target.style.height = `${target.scrollHeight}px`;
            }
          "
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { createResource, Dialog, toast } from "frappe-ui";
import { __ } from "@/translation";

interface Props {
  title?: string;
  edit?: boolean;
  categoryId?: string;
  originalTitle?: string;
}

const props = withDefaults(defineProps<Props>(), {
  title: "",
  edit: false,
  categoryId: "",
  originalTitle: "",
});

const emit = defineEmits(["success"]);

const showDialog = defineModel<boolean>();
const newTitle = defineModel<string>("title");

const dialogTitle = computed(() =>
  props.edit ? "Edit Category" : "Create Category",
);

const titleRef = ref(null);
watch(
  () => titleRef.value,
  (textarea) => {
    if (!textarea) return;
    titleRef.value.style.height = textarea.scrollHeight + "px";
  },
);

const createCategory = createResource({
  url: "frappe.client.insert",
  onSuccess() {
    showDialog.value = false;
    emit("success");
  },
  onError(err: { messages?: string[]; message?: string }) {
    toast.error(
      err?.messages?.[0] || err?.message || __("Failed to create category"),
    );
  },
});

const updateCategory = createResource({
  url: "frappe.client.set_value",
  onSuccess() {
    showDialog.value = false;
    emit("success");
  },
  onError(err: { messages?: string[]; message?: string }) {
    toast.error(
      err?.messages?.[0] || err?.message || __("Failed to update category"),
    );
  },
});

function handleCreate() {
  if (!newTitle.value) {
    toast.error(__("Title is required"));
    return;
  }
  createCategory.submit({
    doc: { doctype: "HDX Trigger Category", category_name: newTitle.value },
  });
}

function handleUpdate() {
  if (newTitle.value === props.originalTitle) {
    showDialog.value = false;
    return;
  }
  updateCategory.submit({
    doctype: "HDX Trigger Category",
    name: props.categoryId,
    fieldname: "category_name",
    value: newTitle.value,
  });
}

const actionButton = computed(() => {
  if (props.edit) {
    return [
      {
        label: __("Save"),
        variant: "solid",
        loading: updateCategory.loading,
        onClick: handleUpdate,
      },
    ];
  }
  return [
    {
      label: __("Create"),
      variant: "solid",
      loading: createCategory.loading,
      onClick: handleCreate,
    },
  ];
});
</script>
