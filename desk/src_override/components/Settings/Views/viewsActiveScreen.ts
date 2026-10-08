// New file (no stock equivalent): which Settings > Views screen is showing, the list or one view's editor.
import { ref } from "vue";

export const viewsActiveScreen = ref<{
  screen: "list" | "view";
  data: Record<string, unknown> | null;
}>({ screen: "list", data: null });
