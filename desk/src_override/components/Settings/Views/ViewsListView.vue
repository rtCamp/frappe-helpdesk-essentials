<!-- New file (no stock equivalent): Settings > Views list body with search. -->
<template>
  <div
    v-if="viewsListData.loading && !viewsListData.data"
    class="flex items-center justify-center mt-12"
  >
    <LoadingIndicator class="w-4" />
  </div>
  <div v-else class="-ml-2 grow">
    <div
      v-if="!viewsListData.loading && !viewsListData.data?.length"
      class="flex flex-col items-center justify-center gap-4 h-full"
    >
      <div
        class="p-4 size-14.5 rounded-full bg-surface-gray-1 flex justify-center items-center"
      >
        <LucideLayoutList class="size-6 text-ink-gray-6" />
      </div>
      <div class="flex flex-col items-center gap-1">
        <div class="text-base font-medium text-ink-gray-6">
          {{ __("No views found") }}
        </div>
        <div class="text-p-sm text-ink-gray-5 max-w-60 text-center">
          {{ __("Views can be created from the ticket list sidebar.") }}
        </div>
      </div>
    </div>
    <div v-else>
      <div class="relative my-2">
        <TextInput
          :model-value="search"
          :placeholder="__('Search by view name')"
          type="text"
          :debounce="300"
          @update:model-value="search = $event"
        >
          <template #prefix>
            <LucideSearch class="size-4" />
          </template>
        </TextInput>
      </div>
      <div
        class="grid grid-cols-12 items-center gap-4 text-sm text-ink-gray-5 pt-4"
      >
        <div class="col-span-10 ml-2">
          {{ __("View") }}
        </div>
        <div class="col-span-2">
          {{ __("Enabled") }}
        </div>
      </div>
      <hr class="mt-2 mx-2" />
      <div
        v-if="!filteredViews.length"
        class="text-p-sm text-ink-gray-5 text-center py-8"
      >
        {{ __("No views match your search.") }}
      </div>
      <div v-for="(view, index) in filteredViews" :key="view.name">
        <ViewsListItem :data="view" />
        <hr v-if="index !== filteredViews.length - 1" class="mx-2" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, inject, ref } from "vue";
import { __ } from "@/translation";
import { LoadingIndicator, TextInput } from "frappe-ui";
import LucideLayoutList from "~icons/lucide/layout-list";
import LucideSearch from "~icons/lucide/search";
import ViewsListItem from "./ViewsListItem.vue";

const viewsListData = inject("viewsListData");

const search = ref("");

const filteredViews = computed(() => {
  const views = viewsListData.data ?? [];
  const query = search.value.trim().toLowerCase();
  if (!query) return views;
  return views.filter((view) =>
    (view.label ?? "").toLowerCase().includes(query)
  );
});
</script>
