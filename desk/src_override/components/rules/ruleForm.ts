// New file (no stock equivalent): what the trigger and automation forms share:
// the doctypes and routes of each rule kind, action validation and the rows
// a save writes.
import { __ } from "@/translation";
import type { RuleKind } from "./ruleFields";

export interface RuleAction {
  name?: string;
  category: string;
  sub_category: string;
  value: string;
  subject: string;
  message: string;
}

export const RULE_DOCTYPES = {
  trigger: {
    doctype: "HDX Trigger",
    actionDoctype: "HDX Trigger Action",
    nameField: "trigger_name",
    listRoute: "TriggerList",
    route: "Trigger",
    idParam: "triggerId",
  },
  automation: {
    doctype: "HDX Automation",
    actionDoctype: "HDX Automation Action",
    nameField: "automation_name",
    listRoute: "Automations",
    route: "Automation",
    idParam: "automationId",
  },
} as const;

const REQUIRES_MESSAGE = new Set(["_autoreply", "_add_comment"]);
// Ticket actions that do nothing without a value. (The engine reads an empty
// assignee as "unassign", which the form never offers, so it is a missed pick.)
const REQUIRES_VALUE: Record<string, () => string> = {
  _assignee: () => __("Pick an assignee for the Assignee action"),
  _add_tags: () => __("Enter the tags to add"),
  _remove_tags: () => __("Enter the tags to remove"),
};

const isBlank = (html: string | null) =>
  !(html || "").replace(/<[^>]*>/g, "").trim();

/** The first missing value, message or subject among the actions, if any. */
export function validateActions(actions: RuleAction[]): string | null {
  for (const action of actions) {
    if (
      !action.category ||
      (["Ticket", "Notify By"].includes(action.category) &&
        !action.sub_category)
    ) {
      return __("Complete every action, or remove it");
    }
    const valueMissing = REQUIRES_VALUE[action.sub_category];
    if (
      action.category === "Ticket" &&
      valueMissing &&
      !(action.value || "").trim()
    ) {
      return valueMissing();
    }
    if (
      action.category === "Notify By" &&
      action.sub_category &&
      !(action.value || "").trim()
    ) {
      return __("Pick who the notification goes to");
    }
    if (REQUIRES_MESSAGE.has(action.sub_category) && isBlank(action.message)) {
      return action.sub_category === "_autoreply"
        ? __("Autoreply message cannot be empty")
        : __("Comment body cannot be empty");
    }
    if (
      action.category === "Notify By" &&
      action.sub_category &&
      action.value
    ) {
      if (isBlank(action.message)) {
        return __("Notification message cannot be empty");
      }
      if (!(action.subject || "").trim()) {
        return __("Notification subject cannot be empty");
      }
    }
  }
  return null;
}

/** Child rows for a save. A loaded row keeps its name so the save updates it
 * in place instead of deleting and re-adding it. */
export function actionRows(kind: RuleKind, actions: RuleAction[]) {
  return actions.map((action) => ({
    ...(action.name ? { name: action.name } : {}),
    doctype: RULE_DOCTYPES[kind].actionDoctype,
    category: action.category || "",
    sub_category: action.sub_category || "",
    value: action.value || "",
    subject: action.subject || "",
    message: action.message || "",
  }));
}
