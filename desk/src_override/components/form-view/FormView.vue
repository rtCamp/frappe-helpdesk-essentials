<!-- New file (no stock equivalent): meta-driven form used by the AI triage and settings pages. -->
<template>
  <div class="w-full">
    <!-- Single tab: render fields directly without tab header -->
    <template v-if="tabKeys.length === 1">
      <div :class="tabBodyClassName" class="border border-outline-gray-1 rounded-lg bg-transparent">
        <template v-if="isCustomTab(tabKeys[0])">
          <component :is="getCustomComponent(tabKeys[0])" />
        </template>
        <template v-else>
          <FieldRenderer
            ref="fieldRendererRef"
            :fields="getTabFields(tabKeys[0])"
            :tabs="standardTabsMap"
            :read-only="readOnly"
            :currency-symbol="currencySymbol"
            :field-config="fieldConfig"
            :class-name="tabBodyClassName"
            :field-renderer-class-name="fieldRendererClassName"
            @change="handleChange"
            @submit="handleSubmit"
          />
        </template>
      </div>
    </template>

    <!-- Multiple tabs: render with tab header navigation -->
    <Tabs
      v-else-if="tabKeys.length > 1"
      v-model="activeTab"
      :tabs="tabDefs"
      class="flex flex-col h-full"
      :class="tabHeaderClassName"
    >
      <template #tab-panel="{ tab }: { tab: any }">
        <div :class="tabBodyClassName" class="border border-outline-gray-1 rounded-lg bg-transparent">
          <template v-if="isCustomTab(tab.name)">
            <component :is="getCustomComponent(tab.name)" />
          </template>
          <template v-else>
            <FieldRenderer
              ref="fieldRendererRef"
              :fields="getTabFields(tab.name)"
              :tabs="standardTabsMap"
              :read-only="readOnly"
              :currency-symbol="currencySymbol"
              :field-config="fieldConfig"
              :class-name="tabBodyClassName"
              @change="handleChange"
              @submit="handleSubmit"
            />
          </template>
        </div>
      </template>
    </Tabs>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, type Component } from "vue";
import { Tabs } from "frappe-ui";
import FieldRenderer from "./FieldRenderer.vue";
import { provideFormView } from "./useFormView";
import type { CustomTab, Field, FieldConfigType } from "./types";

const props = withDefaults(
  defineProps<{
    docname: string;
    doctype: string;
    mutateData?: (...args: unknown[]) => void;
    tabs: Record<string, Field[] | CustomTab>;
    readOnly?: boolean;
    currencySymbol?: string;
    tabHeaderClassName?: string;
    tabBodyClassName?: string;
    fieldConfig?: FieldConfigType;
    fieldRendererClassName?: string;
  }>(),
  {
    readOnly: false,
    currencySymbol: "",
    mutateData: undefined,
    tabHeaderClassName: "",
    tabBodyClassName: "",
    fieldConfig: () => ({}),
    fieldRendererClassName: "",
  }
);

const emit = defineEmits<{
  (e: "change", values: Record<string, unknown> | null): void;
  (e: "submit", values: Record<string, unknown>): void;
}>();

// Provide context
const ctx = provideFormView();
watch(
  () => [props.docname, props.doctype],
  ([dn, dt]) => {
    ctx.docname.value = dn;
    ctx.doctype.value = dt;
    ctx.mutateData.value = props.mutateData || null;
  },
  { immediate: true }
);

// Tab management
const tabKeys = computed(() => Object.keys(props.tabs ?? {}));

const activeTab = ref(0);

const tabDefs = computed(() =>
  tabKeys.value.map((key) => ({ label: key, name: key }))
);

const isCustomTab = (key: string): boolean => {
  const tab = props.tabs[key];
  return tab !== undefined && !Array.isArray(tab);
};

const getCustomComponent = (key: string): Component | null => {
  const tab = props.tabs[key];
  if (tab && !Array.isArray(tab)) return (tab as CustomTab).component;
  return null;
};

const getTabFields = (key: string): Field[] => {
  const tab = props.tabs[key];
  return Array.isArray(tab) ? tab : [];
};

/** Only standard (Field[]) tabs, used by FieldRenderer for baseline computation */
const standardTabsMap = computed(() => {
  const result: Record<string, Field[]> = {};
  for (const [key, val] of Object.entries(props.tabs)) {
    if (Array.isArray(val)) result[key] = val;
  }
  return result;
});

// Ref to child FieldRenderer for imperative submit/reset
const fieldRendererRef = ref<InstanceType<typeof FieldRenderer> | null>(null);

const handleChange = (values: Record<string, unknown> | null) => {
  emit("change", values);
};

const handleSubmit = (values: Record<string, unknown>) => {
  emit("submit", values);
};

// Expose submit/reset so parent can call them via template ref
defineExpose({
  submitForm: () => fieldRendererRef.value?.submitForm(),
  resetForm: () => fieldRendererRef.value?.resetForm(),
});
</script>
