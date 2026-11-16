// New file (no stock equivalent): the user's Helpdesk Extended permissions from
// common.api.get_ui_context, loaded once per session.
import { __ } from "@/translation";
import { createResource, toast } from "frappe-ui";
import { reactive, ref } from "vue";

interface HdxPerms {
  can_read: string[];
  can_write: string[];
  can_create: string[];
  can_delete: string[];
  roles: string[];
  is_manager: boolean;
  automations_enabled: boolean;
  ai_enabled: boolean;
  block_macros_while_pending: boolean;
  /** HD Ticket fields that macros and rule actions may not set */
  protected_fields: { macro: string[]; rule: string[] };
}

const perms = reactive<HdxPerms>({
  can_read: [],
  can_write: [],
  can_create: [],
  can_delete: [],
  roles: [],
  is_manager: false,
  automations_enabled: false,
  ai_enabled: false,
  block_macros_while_pending: false,
  protected_fields: { macro: [], rule: [] },
});

// Set when the permissions could not be loaded for a reason other than the user not being an agent.
const loadFailed = ref(false);

const context = createResource({
  url: "frappe_helpdesk_extended.common.api.get_ui_context",
  method: "GET",
  onSuccess: (data: HdxPerms) => {
    loadFailed.value = false;
    Object.assign(perms, data);
  },
  onError: (error: { exc_type?: string }) => {
    // Customers and guests are refused: perms stay empty, so HDX pages stay hidden, without a message.
    if (["PermissionError", "AuthenticationError"].includes(error?.exc_type ?? "")) return;
    loadFailed.value = true;
    toast.error(__("Could not load your Helpdesk Extended permissions. Reload the page to try again."));
  },
});

async function init() {
  if (context.fetched || context.loading) return context.promise;
  try {
    await context.fetch();
  } catch {
    // Handled in onError.
  }
}

export function useHdxPermissions() {
  return {
    perms,
    init,
    loadFailed,
    reload: () => context.reload(),
    canRead: (doctype: string) => perms.can_read.includes(doctype),
  };
}
