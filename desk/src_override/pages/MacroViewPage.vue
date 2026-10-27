<!-- New file (no stock equivalent): route wrapper for the macro page. -->
<template>
  <MacroView :macro-id="macroId" />
</template>

<script setup lang="ts">
import MacroView from "@/components/Settings/Macros/MacroView.vue";
import { computed } from "vue";
import { useRoute } from "vue-router";

const route = useRoute();
const props = defineProps<{ macroId?: string }>();

const macroId = computed(
  () => props.macroId || (route.params.macroId as string) || null
);
</script>
