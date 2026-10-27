// New file (no stock equivalent): the user's Helpdesk Extended permissions from
// common.api.get_ui_context, loaded once per session.
import { createResource } from "frappe-ui";
import { reactive } from "vue";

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

const context = createResource({
  url: "frappe_helpdesk_extended.common.api.get_ui_context",
  method: "GET",
  onSuccess: (data: HdxPerms) => Object.assign(perms, data),
});

async function init() {
  if (context.fetched || context.loading) return context.promise;
  try {
    await context.fetch();
  } catch {
    // Not an agent or not logged in: perms stay empty, so HDX pages stay hidden.
  }
}

export function useHdxPermissions() {
  return {
    perms,
    init,
    reload: () => context.reload(),
    canRead: (doctype: string) => perms.can_read.includes(doctype),
  };
}
