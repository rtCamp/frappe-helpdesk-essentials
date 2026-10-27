<!-- New file (no stock equivalent): Settings > Views, the list of every agent view and the view editor. -->
<template>
  <ViewsList v-if="viewsActiveScreen.screen === 'list'" />
  <ViewDetailView v-else-if="viewsActiveScreen.screen === 'view'" />
</template>

<script setup lang="ts">
import { onUnmounted } from "vue";
import ViewsList from "./ViewsList.vue";
import ViewDetailView from "./ViewDetailView.vue";
import { viewsActiveScreen } from "./viewsActiveScreen";

onUnmounted(() => {
  viewsActiveScreen.value = { screen: "list", data: null };
});
</script>
