// New file (no stock equivalent): macro form state, field options and
// validation shared by NewMacroModal and MacroView.
import { computed, ref, watch, type Component } from "vue";
import { __ } from "@/translation";
import { getMeta } from "@/stores/meta";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import UserIcon from "~icons/lucide/user";
import UsersIcon from "~icons/lucide/users";
import GlobeIcon from "~icons/lucide/globe";

export interface MacroAction {
  field: string;
  value: string;
}

export interface MacroForm {
  name: string;
  title: string;
  description: string;
  available_for: string;
  enabled: boolean;
  teams: string[];
  actions: MacroAction[];
  has_response: boolean;
  response_type: string;
  response: string;
}

export interface MacroDocRow {
  name?: string;
  team?: string;
  field?: string;
  value?: string | null;
}

export interface MacroDoc {
  name: string;
  title: string;
  description?: string;
  available_for: string;
  enabled?: number;
  teams?: MacroDocRow[];
  actions?: MacroDocRow[];
  has_response?: number;
  response_type?: string;
  response?: string;
  owner?: string;
  creation?: string;
  modified?: string;
}

export interface TicketField {
  fieldname: string;
  label?: string;
  fieldtype?: string;
  options?: string | null;
}

type MacroErrors = Record<"title" | "teams" | "response" | "actions", string>;

export const MACRO_SCOPE_ICONS: Record<string, Component> = {
  Personal: UserIcon,
  Team: UsersIcon,
  Global: GlobeIcon,
};

const MANAGER_ROLES = ["System Manager", "Agent Manager", "Administrator"];

/**
 * Managers manage every macro; other agents only their own Personal ones
 * (as in hdx_macro.py).
 */
export function isMacroAdmin(roles: string[]): boolean {
  return roles.some((role) => MANAGER_ROLES.includes(role));
}

// HD Ticket field types a macro may not set; mirrors EXCLUDED_FIELDTYPES in
// hdx_macro.py.
const EXCLUDED_FIELDTYPES = new Set([
  "Section Break",
  "Column Break",
  "Tab Break",
  "Table",
  "Table MultiSelect",
  "HTML",
  "Button",
  "Heading",
  "Fold",
  "Geolocation",
]);

/** Special actions, then the HD Ticket fields a macro may set. */
export function useMacroActionFields() {
  const { perms } = useHdxPermissions();
  const { getFields } = getMeta("HD Ticket");

  const fields = computed(() =>
    (getFields() as TicketField[]).filter(
      (f) =>
        !EXCLUDED_FIELDTYPES.has(f.fieldtype || "") &&
        !perms.protected_fields.macro.includes(f.fieldname)
    )
  );

  const options = computed(() => [
    { value: "_assignee", label: __("Assignee") },
    { value: "_add_tags", label: __("Add Tags") },
    { value: "_remove_tags", label: __("Remove Tags") },
    { value: "_set_tags", label: __("Set Tags") },
    { value: "_add_follower", label: __("Add Follower") },
    ...fields.value.map((f) => ({
      label: f.label || f.fieldname,
      value: f.fieldname,
    })),
  ]);

  const meta = computed(() =>
    Object.fromEntries(fields.value.map((f) => [f.fieldname, f]))
  );

  return { options, meta };
}

export function newMacro(): MacroForm {
  return {
    name: "",
    title: "",
    description: "",
    // Personal is the one scope every agent may create.
    available_for: "Personal",
    enabled: true,
    teams: [],
    actions: [],
    has_response: false,
    response_type: "Communication",
    response: "",
  };
}

export function macroFromDoc(doc: MacroDoc): MacroForm {
  return {
    name: doc.name,
    title: doc.title,
    description: doc.description || "",
    available_for: doc.available_for,
    enabled: Boolean(doc.enabled ?? 1),
    teams: doc.teams?.map((row) => row.team || "").filter(Boolean) || [],
    actions:
      doc.actions?.map((row) => ({
        field: row.field || "",
        value: row.value || "",
      })) || [],
    has_response: Boolean(doc.has_response),
    response_type: doc.response_type || "Communication",
    response: doc.response || "",
  };
}

/** The doc's plain fields; callers add the teams and actions rows. */
export function macroDocValues(macro: MacroForm) {
  return {
    title: macro.title,
    description: macro.description,
    available_for: macro.available_for,
    enabled: macro.enabled ? 1 : 0,
    has_response: macro.has_response ? 1 : 0,
    response_type: macro.response_type,
    response: macro.response,
  };
}

const noErrors = (): MacroErrors => ({
  title: "",
  teams: "",
  response: "",
  actions: "",
});

export function useMacroForm() {
  const macroData = ref<MacroForm>(newMacro());
  const errors = ref<MacroErrors>(noErrors());
  const { options: fieldOptions } = useMacroActionFields();

  function duplicateActionField() {
    const seen = new Set<string>();
    for (const { field } of macroData.value.actions) {
      if (!field) continue;
      if (seen.has(field)) return field;
      seen.add(field);
    }
    return "";
  }

  function check(key: keyof MacroErrors): string {
    const macro = macroData.value;
    switch (key) {
      case "title":
        return macro.title.trim() ? "" : __("Title is required");
      case "teams":
        return macro.available_for === "Team" && !macro.teams.length
          ? __("At least one team is required")
          : "";
      case "response":
        return macro.has_response &&
          !macro.response.replace(/<[^>]*>/g, "").trim()
          ? __("Response is required")
          : "";
      case "actions": {
        if (!macro.actions.length && !macro.has_response)
          return __("A macro must have at least one action or a response");
        if (macro.actions.some((action) => !action.field))
          return __("Please select a field for each action");
        const duplicate = duplicateActionField();
        if (!duplicate) return "";
        const label =
          fieldOptions.value.find((option) => option.value === duplicate)
            ?.label || duplicate;
        return __(
          "Duplicate action for field {0}. Each field can only be targeted once.",
          [label]
        );
      }
    }
  }

  /** Validates one field, or all of them; returns the first error. */
  function validate(key?: keyof MacroErrors): string {
    const keys = key
      ? [key]
      : (Object.keys(errors.value) as (keyof MacroErrors)[]);
    for (const k of keys) errors.value[k] = check(k);
    return Object.values(errors.value).find(Boolean) || "";
  }

  // Shown errors follow the actions and response they depend on.
  watch(
    [() => macroData.value.actions.length, () => macroData.value.has_response],
    () => {
      if (errors.value.actions) validate("actions");
      if (errors.value.response) validate("response");
    }
  );

  function reset(macro: MacroForm) {
    macroData.value = macro;
    errors.value = noErrors();
  }

  return { macroData, errors, validate, reset };
}
