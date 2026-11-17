<!-- Overrides helpdesk desk/src/pages/ticket/Tickets.vue: adds bulk Apply Macro to the selection banner. It runs in background jobs that report progress over the socket. -->
<template>
  <div>
    <LayoutHeader>
      <template #left-header>
        <ViewBreadcrumbs
          :label="__('Tickets')"
          :route-name="isCustomerPortal ? 'TicketsCustomer' : 'TicketsAgent'"
          :options="dropdownOptions"
          :dropdown-actions="(view) => viewActions(view, viewDialogConfig)"
          :current-view="currentView"
        />
      </template>
      <template #right-header>
        <RouterLink
          class="inline-flex"
          :to="{ name: isCustomerPortal ? 'TicketNew' : 'TicketAgentNew' }"
        >
          <Button
            class="rtl:flex-row-reverse"
            :label="__('Create')"
            theme="gray"
            variant="solid"
          >
            <template #prefix>
              <LucidePlus class="h-4 w-4" />
            </template>
          </Button>
        </RouterLink>
      </template>
    </LayoutHeader>
    <ListViewBuilder
      ref="listViewRef"
      :options="options"
      @row-click="
        (row) =>
          $router.push({
            name: isCustomerPortal ? 'TicketCustomer' : 'TicketAgent',
            params: { ticketId: row },
          })
      "
    />
    <ExportModal
      v-model="showExportModal"
      :rowCount="$refs.listViewRef?.list?.data?.total_count ?? 0"
      @update="
        ({ export_type, export_all }) => exportRows(export_type, export_all)
      "
    />
    <ViewModal
      v-if="viewDialogConfig.show"
      v-model="viewDialogConfig"
      @update="onViewModalUpdate"
    />
    <BulkReplyModal
      v-model="showBulkReplyModal"
      :selections="listSelections"
      @success="listViewRef?.unselectAll()"
    />
    <BulkEditModal
      v-model="showBulkEditModal"
      :selections="listSelections"
      @success="reset(true)"
    />
    <BulkAssignModal
      v-model="showBulkAssignModal"
      :selections="listSelections"
      @success="reset(true)"
    />
    <MacroSelectorModal
      v-if="showMacroSelectorModal"
      v-model="showMacroSelectorModal"
      mode="select"
      @selected="onBulkMacroSelected"
    />
    <BulkMacroConfirmModal
      v-if="selectedBulkMacro"
      :key="selectedBulkMacro.name"
      v-model="showBulkMacroConfirm"
      :macro="selectedBulkMacro"
      :ticket-count="pendingBulkSelections.size"
      :applying="applyingBulkMacro"
      @confirm="applyBulkMacro"
    />
  </div>
</template>

<script setup lang="ts">
import { LayoutHeader, ListViewBuilder } from "@/components";
import { TicketIcon } from "@/components/icons";
import IndicatorIcon from "@/components/icons/IndicatorIcon.vue";
import TicketPriority from "@/components/TicketPriority.vue";
import BulkAssignModal from "@/components/ticket-agent/BulkAssignModal.vue";
import BulkEditModal from "@/components/ticket-agent/BulkEditModal.vue";
import BulkReplyModal from "@/components/ticket-agent/BulkReplyModal.vue";
import ExportModal from "@/components/ticket/ExportModal.vue";
import ViewBreadcrumbs from "@/components/ViewBreadcrumbs.vue";
import { normalizeFilters } from "@/components/view-controls/filter";
import ViewModal from "@/components/ViewModal.vue";
import { currentView, useView } from "@/composables/useView";
import { useAuthStore } from "@/stores/auth";
import { globalStore } from "@/stores/globalStore";
import { useTicketStatusStore } from "@/stores/ticketStatus";
import { __ } from "@/translation";
import { View } from "@/types";
import { isCustomerPortal, shortDuration } from "@/utils";
import BulkMacroConfirmModal from "@/components/BulkMacroConfirmModal.vue";
import MacroSelectorModal from "@/components/MacroSelectorModal.vue";
import type { MacroListItem } from "@/hdx-types";
import {
  Badge,
  createResource,
  dayjsLocal,
  toast,
  Tooltip,
  usePageMeta,
} from "frappe-ui";
import { computed, h, onMounted, onUnmounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

const router = useRouter();
const route = useRoute();

const {
  getCurrentUserViews,
  publicViews,
  pinnedViews,
  findView,
  standardViews,
  viewActions,
  handleView,
  resetViewDialog,
} = useView("HD Ticket");

const activeView = computed(() => findView(route.query.view as string).value);
const hasActiveFilters = computed(
  () => Object.keys(listViewRef.value?.list?.params?.filters || {}).length > 0,
);

const { $socket } = globalStore();
const { userId } = useAuthStore();

const listViewRef = ref(null);
const showExportModal = ref(false);

const { getStatus } = useTicketStatusStore();

const listSelections = ref(new Set());

const showBulkReplyModal = ref(false);
const showBulkEditModal = ref(false);
const showBulkAssignModal = ref(false);

// Replying, assigning and editing in bulk are agent-side actions only.
const agentOnly = () => !isCustomerPortal.value;

const pendingBulkSelections = ref<Set<string>>(new Set());
const selectedBulkMacro = ref<MacroListItem | null>(null);
const showMacroSelectorModal = ref(false);
const showBulkMacroConfirm = ref(false);
const applyingBulkMacro = ref(false);

// Collects per-chunk completion events, keyed by the client-generated bulk_id, into one toast.
type BulkMacroProgress = {
  chunkCount: number | null;
  chunksReceived: number;
  success: number;
  failed: number;
};
const bulkMacroProgress = reactive<Record<string, BulkMacroProgress>>({});

const finalizeBulkMacroProgress = (
  bulkId: string,
  progress: BulkMacroProgress,
) => {
  if (progress.failed) {
    toast.warning(
      __("Macro applied to {0} ticket(s), {1} failed", [
        progress.success,
        progress.failed,
      ]),
    );
  } else {
    toast.success(__("Macro applied to {0} ticket(s)", [progress.success]));
  }
  delete bulkMacroProgress[bulkId];
  listViewRef.value?.reload();
};

const applyMacroBulkResource = createResource({
  url: "frappe_helpdesk_essentials.rules.macros.apply_macro_bulk",
  onSuccess(result: {
    enqueued: boolean;
    bulk_id: string;
    total_count: number;
    chunk_count: number;
  }) {
    if (result?.enqueued && result?.bulk_id) {
      const progress = bulkMacroProgress[result.bulk_id];
      if (progress) {
        progress.chunkCount = result.chunk_count;
        if (progress.chunksReceived >= progress.chunkCount)
          finalizeBulkMacroProgress(result.bulk_id, progress);
      }
      toast.success(
        __("Applying macro to {0} ticket(s)", [result.total_count]),
      );
    }
  },
});

const onBulkMacroChunkComplete = (data: {
  bulk_id: string;
  success_count: number;
  failed_count: number;
}) => {
  const progress = bulkMacroProgress[data.bulk_id];
  if (!progress) return;

  progress.chunksReceived += 1;
  progress.success += data.success_count;
  progress.failed += data.failed_count;

  if (
    progress.chunkCount !== null &&
    progress.chunksReceived >= progress.chunkCount
  ) {
    finalizeBulkMacroProgress(data.bulk_id, progress);
  }
};

function onBulkMacroAction(selections: Set<string>) {
  if (!selections.size) {
    toast.warning(__("Please select at least one ticket"));
    return;
  }
  pendingBulkSelections.value = new Set(selections);
  showMacroSelectorModal.value = true;
}

function onBulkMacroSelected(payload: { macro: MacroListItem }) {
  selectedBulkMacro.value = payload.macro;
  showMacroSelectorModal.value = false;

  if (!selectedBulkMacro.value || !pendingBulkSelections.value.size) {
    return;
  }

  // Modal lists the macro's field actions before anything is sent.
  showBulkMacroConfirm.value = true;
}

async function applyBulkMacro() {
  if (applyingBulkMacro.value) return;
  if (!selectedBulkMacro.value || !pendingBulkSelections.value.size) {
    showBulkMacroConfirm.value = false;
    return;
  }

  const bulkId = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  bulkMacroProgress[bulkId] = {
    chunkCount: null,
    chunksReceived: 0,
    success: 0,
    failed: 0,
  };
  applyingBulkMacro.value = true;

  try {
    await applyMacroBulkResource.submit({
      macro_name: selectedBulkMacro.value.name,
      ticket_ids: Array.from(pendingBulkSelections.value).map((ticketId) =>
        String(ticketId),
      ),
      bulk_id: bulkId,
    });
  } catch {
    delete bulkMacroProgress[bulkId];
    // frappe-ui already shows the error toast.
  } finally {
    applyingBulkMacro.value = false;
    // Keep selectedBulkMacro for the close transition; :key remounts on next pick.
    showBulkMacroConfirm.value = false;
    pendingBulkSelections.value.clear();
    listViewRef.value?.unselectAll();
    scheduleBulkMacroFallbackReload(bulkId);
  }
}

// Chunks run in background jobs and report back over the socket. If that
// event is late or lost, reload anyway so the list reflects the new values.
const BULK_MACRO_FALLBACK_RELOAD_MS = [3000, 10000, 30000];
const bulkMacroFallbackTimers = new Set<ReturnType<typeof setTimeout>>();
function scheduleBulkMacroFallbackReload(bulkId: string) {
  for (const delay of BULK_MACRO_FALLBACK_RELOAD_MS) {
    const timer = setTimeout(() => {
      bulkMacroFallbackTimers.delete(timer);
      if (bulkMacroProgress[bulkId]) listViewRef.value?.reload();
    }, delay);
    bulkMacroFallbackTimers.add(timer);
  }
}

const selectBannerActions = [
  {
    label: __("Apply Macro"),
    icon: "lucide-zap",
    condition: agentOnly,
    onClick: (selections: Set<string>) => onBulkMacroAction(selections),
  },
  {
    label: __("Reply"),
    icon: "lucide-corner-up-left",
    inline: true,
    condition: agentOnly,
    onClick: (selections: Set<string>) => {
      listSelections.value = new Set(selections);
      showBulkReplyModal.value = true;
    },
  },
  {
    label: __("Assign"),
    icon: "lucide-user-plus",
    inline: true,
    condition: agentOnly,
    onClick: (selections: Set<string>) => {
      listSelections.value = new Set(selections);
      showBulkAssignModal.value = true;
    },
  },
  {
    label: __("Export"),
    icon: "lucide-download",
    onClick: (selections: Set<string>) => {
      listSelections.value = new Set(selections);
      showExportModal.value = true;
    },
  },
  {
    label: __("Edit"),
    icon: "lucide-pencil",
    condition: agentOnly,
    onClick: (selections: Set<string>) => {
      listSelections.value = new Set(selections);
      showBulkEditModal.value = true;
    },
  },
];

const options = computed(() => ({
  doctype: "HD Ticket",
  columnConfig: {
    subject: {
      custom: ({ row, item }) => {
        const seenBy = row._seen ? JSON.parse(row._seen) : [];
        const isSeen = seenBy.includes(userId || "");
        return h(
          "span",
          {
            class: ["truncate flex-1", !isSeen && "font-semibold"],
          },
          item,
        );
      },
    },
    status: {
      custom: ({ item }) => {
        const status = getStatus(item);
        const label = isCustomerPortal.value
          ? status?.["label_customer"]
          : status?.["label_agent"];
        return h(
          "div",
          { class: "flex items-center gap-1.5 justify-start w-full" },
          [
            h(IndicatorIcon, { class: status?.["parsed_color"] }),
            h("span", { class: "truncate flex-1 text-base" }, label),
          ],
        );
      },
    },
    priority: {
      custom: ({ item }) => h(TicketPriority, { priority: item }),
    },
    agreement_status: {
      custom: ({ item }) => {
        if (!item) return null;
        return h(Badge, {
          label: __(item),
          theme: slaStatusColorMap[item],
          variant: "subtle",
        });
      },
    },
    response_by: {
      custom: ({ row, item }) => handleResponseByField(row, item),
    },
    resolution_by: {
      custom: ({ row, item }) => handleResolutionByField(row, item),
    },
  },
  isCustomerPortal: isCustomerPortal.value,
  selectable: true,
  showSelectBanner: true,
  selectBannerActions,
  emptyState: {
    title: __("No tickets found"),
    icon: h(TicketIcon, {
      class: "h-10 w-10",
    }),
    description:
      activeView.value?.public || activeView.value?.pinned
        ? __(
            "No tickets found for this view. Try adjusting your filters or creating a new view.",
          )
        : hasActiveFilters.value
          ? __(
              "No tickets found for the applied filters. Try adjusting or clearing your filters.",
            )
          : undefined,
  },
  rowRoute: {
    name: isCustomerPortal.value ? "TicketCustomer" : "TicketAgent",
    prop: "ticketId",
  },
  hideColumnSetting: false,
}));

function handleResponseByField(row: any, item: string) {
  if (!row.sla) return null; // nothing promised, so nothing to report against
  if (row.first_responded_on) {
    // no target means it was never breached, so responding at all fulfils it
    const fulfilled =
      !item || dayjsLocal(row.first_responded_on).isBefore(dayjsLocal(item));
    return slaOutcomeBadge(fulfilled);
  }
  if (!item) return null;
  if (dayjsLocal(item).isBefore(dayjsLocal())) return slaOutcomeBadge(false);
  return h(
    Tooltip,
    {
      text: dayjsLocal(item).format("LLLL"),
    },
    h(Badge, {
      label: shortDuration(item),
      variant: "subtle",
      theme: "orange",
    }),
  );
}

function slaOutcomeBadge(fulfilled: boolean) {
  return h(Badge, {
    label: fulfilled ? __("Fulfilled") : __("Failed"),
    theme: fulfilled ? "gray" : "red",
    variant: "subtle",
  });
}

function handleResolutionByField(row: any, item: string) {
  if (!row.sla) return null;
  const status = getStatus(row.status) || {};
  if (status.category === "Paused") {
    return h(Badge, {
      label: __("Paused"),
      theme: "blue",
      variant: "subtle",
    });
  }
  if (row.resolution_date) {
    const fulfilled =
      !item || dayjsLocal(row.resolution_date).isBefore(dayjsLocal(item));
    return slaOutcomeBadge(fulfilled);
  }
  if (!item) return null;
  // In progress but the resolution deadline has already passed.
  if (dayjsLocal(item).isBefore(dayjsLocal())) return slaOutcomeBadge(false);
  // In progress with a future deadline: show the live countdown.
  return h(
    Tooltip,
    {
      text: dayjsLocal(item).format("LLLL"),
    },
    h(Badge, {
      label: shortDuration(item),
      variant: "subtle",
      theme: "violet",
    }),
  );
}

async function exportRows(
  export_type: "CSV" | "Excel" = "Excel",
  export_all: boolean = false,
) {
  const list = listViewRef.value?.list;
  if (!list) return;

  const fields = JSON.stringify(list.data.columns.map((f) => f.key));
  const order_by = list.params.order_by;

  // Resolve `@me` filters to the current session user before export
  const resolveAtMe = (entry: any) => {
    if (Array.isArray(entry)) return entry.map(resolveAtMe);
    if (entry === "@me") return userId;
    if (entry === "%@me%") return `%${userId}%`;
    return entry;
  };
  const conditions = normalizeFilters(list.params.filters).map(
    ([field, operator, value]) => [field, operator, resolveAtMe(value)],
  );
  let pageLength: number;

  if (export_all) {
    pageLength = list.data.total_count;
  } else {
    pageLength = listSelections.value.size;
    conditions.push(["name", "in", Array.from(listSelections.value)]);
  }
  const filters = JSON.stringify(conditions);

  window.location.href = `/api/method/frappe.desk.reportview.export_query?file_format_type=${export_type}&title=HD Ticket&doctype=HD Ticket&fields=${fields}&filters=${encodeURIComponent(
    filters,
  )}&order_by=${order_by}&page_length=${pageLength}&start=0&view=Report&with_comment_count=1`;
  reset();
  showExportModal.value = false;
}

function reset(reload = false) {
  listViewRef.value?.unselectAll();
  listSelections.value?.clear();
  if (reload) listViewRef.value.reload();
}

const slaStatusColorMap = {
  Fulfilled: "gray",
  Failed: "red",
  "Resolution Due": "orange",
  "First Response Due": "orange",
  Paused: "blue",
};

let viewDialogConfig = reactive({
  show: false,
  view: {
    label: "",
    icon: "",
    name: "",
  },
  mode: "create",
});

const dropdownOptions = computed(() => {
  const items = [
    {
      group: __("Default Views"),
      items: [
        {
          label: __("List View"),
          icon: "lucide-align-justify",
          onClick: () =>
            router.push({
              name: isCustomerPortal.value ? "TicketsCustomer" : "TicketsAgent",
            }),
        },
      ],
    },
  ];

  // Saved Views
  if (getCurrentUserViews.value?.length !== 0) {
    items.push({
      group: __("Saved Views"),
      items: parseViews(getCurrentUserViews.value),
    });
  }
  if (pinnedViews.value?.length !== 0) {
    items.push({
      group: __("Private Views"),
      items: parseViews(pinnedViews.value),
    });
  }

  const allPublicViews = [
    ...(standardViews.value || []),
    ...(publicViews.value || []),
  ];

  const uniquePublicViews = Array.from(
    new Map(allPublicViews.map((v) => [v.name, v])).values(),
  );

  items.push({
    group: __("Public Views"),
    items: parseViews(uniquePublicViews),
  });

  items.push({
    group: __("Create View"),
    hideLabel: true,
    items: [
      {
        label: __("Create View"),
        icon: "lucide-plus",
        onClick: () => {
          resetViewDialog(viewDialogConfig);
          viewDialogConfig.show = true;
        },
      },
    ],
  });

  return items;
});

function parseViews(views: View[]) {
  return views?.map((view) => {
    return {
      ...view,
      onClick: () => {
        currentView.value = {
          label: view.label,
          icon: view.icon,
        };
        router.push({
          name: view.route_name,
          query: {
            view: view.name,
          },
        });
      },
    };
  });
}

function onViewModalUpdate(viewInfo: any, action: string) {
  handleView(viewInfo, action, viewDialogConfig, () => listViewRef.value?.list);
}

onMounted(() => {
  if (!route.query.view) {
    currentView.value = {
      label: __("List"),
      icon: LucideAlignJustify,
    };
  }
  if (!isCustomerPortal.value) {
    $socket.on("helpdesk:new-ticket", () => {
      listViewRef.value?.reload();
    });
    $socket.on("hdx:bulk_macro_chunk_complete", onBulkMacroChunkComplete);
  }
});

onUnmounted(() => {
  bulkMacroFallbackTimers.forEach(clearTimeout);
  bulkMacroFallbackTimers.clear();
  if (!isCustomerPortal.value) {
    $socket.off("helpdesk:new-ticket");
    $socket.off("hdx:bulk_macro_chunk_complete", onBulkMacroChunkComplete);
  }
});

usePageMeta(() => {
  return {
    title: __("Tickets"),
  };
});
</script>
