<!-- New file (no stock equivalent): Settings > Views, the list of every agent view and the view editor. -->
<template>
  <ViewsList v-if="viewsActiveScreen.screen === 'list'" />
  <ViewDetailView v-else-if="viewsActiveScreen.screen === 'view'" />
</template>

<script setup lang="ts">
import { provide, ref } from "vue";
import ViewsList from "./ViewsList.vue";
import ViewDetailView from "./ViewDetailView.vue";

export type ViewsActiveScreen = {
  screen: "list" | "view";
  data: Record<string, unknown> | null;
};

const viewsActiveScreen = ref<ViewsActiveScreen>({
  screen: "list",
  data: null,
});
provide("viewsActiveScreen", viewsActiveScreen);
</script>
