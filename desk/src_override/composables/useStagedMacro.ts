// New file (no stock equivalent): the macro staged on a ticket. Its field
// changes are shown in the sidebar (tinted) and sent with the next reply or
// comment in one request (rules.macros.submit_ticket_changes). Stored in
// localStorage like the draft, so a refresh keeps both. One ref per ticket,
// shared by the bar that stages it, the editors that send it and the fields
// that show it.
import "@/components/ticket-agent/stagedMacro.css";
import { reloadTicket } from "@/composables/useTicket";
import { useAuthStore } from "@/stores/auth";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import { StorageSerializers, useStorage } from "@vueuse/core";
import { getConfig, toast } from "frappe-ui";
import { computed, effectScope, type Ref } from "vue";

export type StagedUpdate = {
  field: string;
  label: string;
  /** The value the macro sets */
  value: unknown;
  /** "Label: value", for the staged-macro bar */
  text: string;
};

export type StagedMacro = {
  name: string;
  title: string;
  updates: StagedUpdate[];
  /** Fields the agent changed by hand after staging: the macro leaves them alone */
  skip: string[];
  /** The macro's response type ("Comment" or "Communication"): the editor its response went to */
  responseType?: string;
};

export const SUBMIT_TICKET_CHANGES =
  "frappe_helpdesk_essentials.rules.macros.submit_ticket_changes";

const stagedByTicket = new Map<string, Ref<StagedMacro | null>>();

export function useStagedMacro(ticketId: string): Ref<StagedMacro | null> {
  let staged = stagedByTicket.get(ticketId);
  if (!staged) {
    // A detached scope: the ref outlives the component that first asked for
    // it, and keeps saving to localStorage when the ticket page is opened again.
    staged = effectScope(true).run(() =>
      useStorage<StagedMacro | null>(
        `hdxStagedMacro${ticketId}`,
        null,
        undefined,
        { serializer: StorageSerializers.object }
      )
    )!;
    stagedByTicket.set(ticketId, staged);
  }
  return staged;
}

function stagedUpdate(staged: StagedMacro | null, field: string) {
  return staged?.updates.find((update) => update.field === field);
}

/** After the agent sets a staged field by hand: the macro no longer sets it. */
export function unstageField(ticketId: string, field: string) {
  const staged = useStagedMacro(ticketId);
  const macro = staged.value;
  if (!macro || !stagedUpdate(macro, field)) return;
  staged.value = {
    ...macro,
    updates: macro.updates.filter((update) => update.field !== field),
    skip: [...macro.skip, field],
  };
}

/** Tags set by hand replace whatever tag changes the macro would make. */
export function unstageTags(ticketId: string) {
  for (const field of ["_add_tags", "_remove_tags", "_set_tags"])
    unstageField(ticketId, field);
}

function splitTags(value: unknown): string[] {
  return String(value ?? "")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
}

/**
 * A ticket's staged macro as its fields show it: `shownValue` is the macro's
 * value while it is staged, `isStaged` tints the field, and `unstage` takes a
 * field set by hand out of the macro.
 */
export function useTicketStagedMacro(getTicketId: () => unknown) {
  const ticketId = computed(() => String(getTicketId() ?? ""));
  const staged = computed(() => useStagedMacro(ticketId.value).value);
  const authStore = useAuthStore();

  function isStaged(field: string) {
    return Boolean(stagedUpdate(staged.value, field));
  }

  function shownValue(field: string, stored: unknown) {
    const update = stagedUpdate(staged.value, field);
    return update ? update.value : stored;
  }

  function unstage(field: string) {
    unstageField(ticketId.value, field);
  }

  // The staged assignee change as text, "" when the macro leaves the assignee
  // alone. "@me" shows as the agent's own name.
  const stagedAssignee = computed(() => {
    const update = stagedUpdate(staged.value, "_assignee");
    if (!update) return "";
    let users: unknown = update.value;
    if (typeof users === "string" && users.trim().startsWith("[")) {
      try {
        users = JSON.parse(users);
      } catch {
        // Not a list: a comma-separated value.
      }
    }
    const list = Array.isArray(users) ? users.map(String) : splitTags(users);
    if (!list.length) return __("Unassigned");
    return list
      .map((user) => (user === "@me" ? authStore.userName || __("You") : user))
      .join(", ");
  });

  // The staged tag changes as chips: "= tag" sets, "+ tag" adds, "− tag" removes.
  // An empty Set Tags clears every tag, shown as one "= No tags" chip.
  const stagedTags = computed(() =>
    (
      [
        ["_set_tags", "= ", "macro-staged-tag-set"],
        ["_add_tags", "+ ", "macro-staged-tag-add"],
        ["_remove_tags", "− ", "macro-staged-tag-remove"],
      ] as const
    ).flatMap(([field, prefix, kind]) => {
      const update = stagedUpdate(staged.value, field);
      const tags = splitTags(update?.value);
      if (update && field === "_set_tags" && !tags.length)
        return [{ label: `${prefix}${__("No tags")}`, kind }];
      return tags.map((tag) => ({ label: `${prefix}${tag}`, kind }));
    })
  );

  return {
    isStaged,
    shownValue,
    unstage,
    unstageTags: () => unstageTags(ticketId.value),
    stagedAssignee,
    stagedTags,
  };
}

const macroSendErrors = new WeakSet<object>();

/**
 * Sends an editor's reply or comment with the ticket's staged macro in one
 * request, so triggers run once and both succeed or fail together. `take`, just
 * before the editor submits, takes the macro off the ticket so the bar can't
 * apply it a second time while the message is in flight. `fetcher` is the send
 * resource's resourceFetcher: with a macro taken it sends the message to
 * submit_ticket_changes, answers with the message's name as run_doc_method
 * does, and stages the macro again if the request fails. `errorMessage` gives
 * the server's reason for a failed send with a macro, else the fallback.
 * `discard` drops a staged macro whose response went to this editor.
 */
export function useStagedMacroSend(
  ticketId: string,
  doctype: string,
  editor: "reply" | "comment"
) {
  const staged = useStagedMacro(ticketId);
  let taken: StagedMacro | null = null;

  function take() {
    taken = doctype === "HD Ticket" ? staged.value : null;
    if (taken) staged.value = null;
  }

  async function fetcher(options: { params: { args: object } }) {
    const send = getConfig("resourceFetcher");
    const macro = taken;
    taken = null;
    if (!macro) return send(options);
    try {
      const result = await send({
        ...options,
        url: SUBMIT_TICKET_CHANGES,
        params: {
          ticket_id: ticketId,
          macro_name: macro.name,
          skip_fields: macro.skip,
          [editor]: options.params.args,
        },
      });
      toast.success(
        editor === "reply"
          ? __("Sent with {0}", [macro.title])
          : __("Added with {0}", [macro.title])
      );
      reloadTicket(ticketId);
      return editor === "reply" ? result?.communication : result?.comment;
    } catch (error) {
      // unless the agent staged another macro meanwhile
      if (!staged.value) staged.value = macro;
      if (error instanceof Object) macroSendErrors.add(error);
      throw error;
    }
  }

  function errorMessage(error: unknown, fallback: string) {
    return error instanceof Object && macroSendErrors.has(error)
      ? getErrorMessage(error, false, fallback)
      : fallback;
  }

  function discard() {
    const responseType = staged.value?.responseType;
    if (doctype !== "HD Ticket" || !staged.value) return;
    // An entry without a response type goes with either editor.
    if (responseType && (responseType === "Comment") !== (editor === "comment"))
      return;
    staged.value = null;
  }

  return { take, fetcher, errorMessage, discard };
}
