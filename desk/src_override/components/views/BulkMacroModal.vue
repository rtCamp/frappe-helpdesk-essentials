<!-- New file (no stock equivalent): bulk Apply Macro for the ticket list. Picks a macro, lists its field actions for confirmation, and applies it to the selected tickets in background jobs that report progress over the socket. -->
<template>
  <MacroSelectorModal
    v-if="show"
    v-model="show"
    mode="select"
    @selected="onSelected"
  />
  <BulkMacroConfirmModal
    v-if="macro"
    :key="macro.name"
    v-model="showConfirm"
    :macro="macro"
    :ticket-count="selections.size"
    :applying="applyMacro.loading"
    @confirm="apply"
  />
</template>

<script setup lang="ts">
import BulkMacroConfirmModal from "@/components/BulkMacroConfirmModal.vue";
import MacroSelectorModal from "@/components/MacroSelectorModal.vue";
import type { MacroListItem } from "@/hdx-types";
import { globalStore } from "@/stores/globalStore";
import { __ } from "@/translation";
import { createResource, toast } from "frappe-ui";
import { onMounted, onUnmounted, ref } from "vue";

const props = defineProps<{ selections: Set<string> }>();
const show = defineModel<boolean>({ default: false });
const emit = defineEmits<{
  // The macro was sent to the server.
  (event: "success"): void;
  // The tickets may have changed: reload the list.
  (event: "reload"): void;
}>();

const { $socket } = globalStore();

// Kept after the confirm dialog closes so it can transition out; :key remounts it for the next macro.
const macro = ref<MacroListItem | null>(null);
const showConfirm = ref(false);

function onSelected(payload: { macro: MacroListItem }) {
  macro.value = payload.macro;
  showConfirm.value = true;
}

// Per-chunk completion events of each run, keyed by the client-generated bulk_id, summed into one toast.
type Progress = {
  chunkCount: number | null;
  chunksReceived: number;
  success: number;
  failed: number;
};
const progress: Record<string, Progress> = {};

function finishIfComplete(bulkId: string) {
  const run = progress[bulkId];
  if (!run || run.chunkCount === null || run.chunksReceived < run.chunkCount)
    return;
  if (run.failed) {
    toast.warning(
      __("Macro applied to {0} ticket(s), {1} failed", [
        run.success,
        run.failed,
      ])
    );
  } else {
    toast.success(__("Macro applied to {0} ticket(s)", [run.success]));
  }
  delete progress[bulkId];
  emit("reload");
}

function onChunkComplete(data: {
  bulk_id: string;
  success_count: number;
  failed_count: number;
}) {
  const run = progress[data.bulk_id];
  if (!run) return;
  run.chunksReceived += 1;
  run.success += data.success_count;
  run.failed += data.failed_count;
  finishIfComplete(data.bulk_id);
}

const applyMacro = createResource({
  url: "frappe_helpdesk_essentials.rules.macros.apply_macro_bulk",
  onSuccess(result: {
    bulk_id: string;
    total_count: number;
    chunk_count: number;
  }) {
    if (progress[result.bulk_id]) {
      progress[result.bulk_id].chunkCount = result.chunk_count;
      finishIfComplete(result.bulk_id);
    }
    toast.success(__("Applying macro to {0} ticket(s)", [result.total_count]));
  },
});

async function apply() {
  if (applyMacro.loading || !macro.value) return;
  const bulkId = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  progress[bulkId] = {
    chunkCount: null,
    chunksReceived: 0,
    success: 0,
    failed: 0,
  };
  try {
    await applyMacro.submit({
      macro_name: macro.value.name,
      ticket_ids: Array.from(props.selections, String),
      bulk_id: bulkId,
    });
  } catch {
    // frappe-ui already shows the error toast.
    delete progress[bulkId];
  } finally {
    showConfirm.value = false;
    emit("success");
    scheduleFallbackReload(bulkId);
  }
}

// If the socket events of a run are late or lost, reload anyway so the list shows the new values.
const FALLBACK_RELOAD_MS = [3000, 10000, 30000];
const fallbackTimers = new Set<ReturnType<typeof setTimeout>>();
function scheduleFallbackReload(bulkId: string) {
  for (const delay of FALLBACK_RELOAD_MS) {
    const timer = setTimeout(() => {
      fallbackTimers.delete(timer);
      if (progress[bulkId]) emit("reload");
    }, delay);
    fallbackTimers.add(timer);
  }
}

onMounted(() => $socket.on("hdx:bulk_macro_chunk_complete", onChunkComplete));
onUnmounted(() => {
  fallbackTimers.forEach(clearTimeout);
  $socket.off("hdx:bulk_macro_chunk_complete", onChunkComplete);
});
</script>
