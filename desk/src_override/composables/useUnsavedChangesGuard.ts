// New file (no stock equivalent): warns before an editor with unsaved changes is left, by a reload or close
// (like stock's SLA and holiday editors) or by navigating inside the app.
import { onBeforeUnmount, onMounted, Ref } from "vue";
import { onBeforeRouteLeave, onBeforeRouteUpdate } from "vue-router";
import { __ } from "@/translation";

export function useUnsavedChangesGuard(isDirty: Ref<boolean>) {
  function onBeforeUnload(event: BeforeUnloadEvent) {
    if (!isDirty.value) return;
    event.preventDefault();
    event.returnValue = true;
  }
  onMounted(() => addEventListener("beforeunload", onBeforeUnload));
  onBeforeUnmount(() => removeEventListener("beforeunload", onBeforeUnload));

  const confirmLeave = () =>
    !isDirty.value ||
    window.confirm(__("You have unsaved changes. Leave without saving?"));
  onBeforeRouteLeave(confirmLeave);
  onBeforeRouteUpdate((to, from) => to.path === from.path || confirmLeave());
}
