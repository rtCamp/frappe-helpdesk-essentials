<!-- New file (no stock equivalent): list of AI triage intents, sub-intents or sentiments, with a create dialog. -->
<template>
  <div>
    <LayoutHeader>
      <template #left-header>
        <Breadcrumbs
          :items="[{ label: page.label, route: { name: page.list } }]"
        />
      </template>
      <template #right-header>
        <Button
          v-if="canCreate"
          :label="page.newLabel"
          theme="gray"
          variant="solid"
          @click="openNewDialog"
        >
          <template #prefix>
            <LucidePlus class="h-4 w-4" />
          </template>
        </Button>
      </template>
    </LayoutHeader>

    <!-- Keyed: the route reuses this page when moving between doctypes. -->
    <ListViewBuilder
      :key="doctype"
      ref="listViewRef"
      :options="options"
      @empty-state-action="canCreate && openNewDialog()"
    />

    <Dialog v-model="showNewDialog" :title="page.newLabel">
      <template #default>
        <div v-if="isSentiment" class="flex flex-col gap-4">
          <FormControl
            v-model="newDoc.name"
            :label="__('Name')"
            :required="true"
            type="text"
            :placeholder="__('Enter sentiment name')"
          />
          <EmojiPicker v-model="newDoc.icon" :field="{ label: __('Icon') }" />
        </div>
        <div v-else class="flex flex-col gap-4">
          <FormControl
            v-model="newDoc.title"
            :label="__('Title')"
            :required="true"
            type="text"
            :placeholder="__('Enter title')"
          />
          <FormControl
            v-model="newDoc.description"
            :label="__('Description')"
            type="textarea"
            :placeholder="__('Enter description')"
          />
        </div>
      </template>
      <template #actions>
        <Button
          class="w-full"
          variant="solid"
          :label="__('Create')"
          @click="create"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, h, onUnmounted, ref } from "vue";
import { useRouter } from "vue-router";
import {
  Badge,
  Breadcrumbs,
  Button,
  call,
  Dialog,
  FormControl,
  toast,
} from "frappe-ui";
import { LayoutHeader, ListViewBuilder } from "@/components";
import EmojiPicker from "@/components/EmojiPicker.vue";
import { setNavigationContext } from "@/composables/useGenericNavigation";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import LucidePlus from "~icons/lucide/plus";
import { TRIAGE_PAGES, type TriageDoctype } from "./triagePages";

const props = defineProps<{ doctype: TriageDoctype }>();

const page = computed(() => TRIAGE_PAGES[props.doctype]);
const isSentiment = computed(() => props.doctype === "HDX Triage Sentiment");

const router = useRouter();
const listViewRef = ref<InstanceType<typeof ListViewBuilder> | null>(null);
const { perms } = useHdxPermissions();
const canCreate = computed(
  () => perms.can_create?.includes(props.doctype) ?? false
);
const canDelete = computed(
  () => perms.can_delete?.includes(props.doctype) ?? false
);

const options = computed(() => ({
  doctype: props.doctype,
  rowRoute: { name: page.value.route, prop: page.value.param },
  columnConfig: {
    enabled: {
      custom: ({ item }: { item: unknown }) =>
        h(Badge, {
          label: item ? __("Enabled") : __("Disabled"),
          theme: item ? "green" : "gray",
          variant: "subtle",
        }),
    },
  },
  selectable: canDelete.value,
  showSelectBanner: canDelete.value,
}));

const removeNavGuard = router.beforeEach((to, from) => {
  if (to.name === page.value.route && from.name === page.value.list) {
    setNavigationContext(
      props.doctype,
      listViewRef.value,
      to.params[page.value.param] as string
    );
  }
});
onUnmounted(() => removeNavGuard());

const showNewDialog = ref(false);
const newDoc = ref({ name: "", icon: "", title: "", description: "" });

function openNewDialog() {
  newDoc.value = { name: "", icon: "", title: "", description: "" };
  showNewDialog.value = true;
}

async function create() {
  const { icon, description } = newDoc.value;
  const name = newDoc.value.name.trim();
  const title = newDoc.value.title.trim();
  if (!(isSentiment.value ? name : title)) {
    toast.error(
      isSentiment.value ? __("Please enter a name") : __("Please enter a title")
    );
    return;
  }
  try {
    await call("frappe.client.insert", {
      doc: {
        doctype: props.doctype,
        ...(isSentiment.value ? { name, icon } : { title, description }),
      },
    });
    showNewDialog.value = false;
    toast.success(page.value.created);
    listViewRef.value?.reload();
  } catch (error) {
    getErrorMessage(error, true);
  }
}
</script>
