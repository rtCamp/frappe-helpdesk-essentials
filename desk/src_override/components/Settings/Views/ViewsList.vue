<!-- New file (no stock equivalent): Settings > Views list. -->
<template>
  <SettingsLayoutBase>
    <template #title>
      <h1 class="text-lg font-semibold text-ink-gray-8">
        {{ __("Views") }}
      </h1>
    </template>
    <template #description>
      <p class="text-p-sm max-w-md text-ink-gray-6">
        {{
          __(
            "Every saved ticket view. Disabled views are hidden from everyone; team views are offered only to members of their teams."
          )
        }}
      </p>
    </template>
    <template #header-actions>
      <Button
        :label="__('New')"
        theme="gray"
        variant="solid"
        icon-left="lucide-plus"
        @click="goToNew()"
      />
    </template>
    <template #content>
      <ViewsListView />
    </template>
  </SettingsLayoutBase>
</template>

<script setup lang="ts">
import { createResource, Button } from "frappe-ui";
import { inject, provide, type Ref } from "vue";
import { __ } from "@/translation";
import ViewsListView from "./ViewsListView.vue";
import SettingsLayoutBase from "@/components/layouts/SettingsLayoutBase.vue";
import type { ViewsActiveScreen } from "./Views.vue";

const viewsActiveScreen = inject<Ref<ViewsActiveScreen>>("viewsActiveScreen")!;

const viewsListData = createResource({
  url: "frappe_helpdesk_essentials.views.api.get_all_views",
  method: "GET",
  params: { dt: "HD Ticket" },
  auto: true,
});

provide("viewsListData", viewsListData);

const goToNew = () => {
  viewsActiveScreen.value = { screen: "view", data: null };
};
</script>
