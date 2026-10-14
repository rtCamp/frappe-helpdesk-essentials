// New file (no stock equivalent): who may see and change a macro, as the server decides it in
// frappe_helpdesk_extended/helpdesk_extended/doctype/hdx_macro/hdx_macro.py. Managers (System Manager,
// Agent Manager, Administrator) manage every macro. Other agents read Global macros and Team macros
// of their teams, and create, edit and delete only their own Personal macros. `roles` is the
// user's role list (useHdxPermissions().perms.roles).

export type MacroPtype = "create" | "read" | "write" | "delete";

const MANAGER_ROLES = ["System Manager", "Agent Manager", "Administrator"];

export function isMacroAdmin(roles: string[]): boolean {
  return roles.some((role) => MANAGER_ROLES.includes(role));
}

/** Whether a scope may be chosen in the Scope dropdown: shared scopes are managers' only. */
export function canOfferMacroScope(ptype: MacroPtype, scope: string, roles: string[]): boolean {
  return isMacroAdmin(roles) || scope === "Personal";
}

/** Every agent may create a Personal macro. */
export function canCreateAnyMacro(roles: string[]): boolean {
  return true;
}

/** List-level bulk delete: only managers, who may delete every row the list shows. */
export function canDeleteAnyMacro(roles: string[]): boolean {
  return isMacroAdmin(roles);
}

/** Teams on offer in the Teams picker: every team for managers; none otherwise (no Team scope). */
export function macroTeamFilter(
  ptype: MacroPtype,
  roles: string[],
  ownTeams: string[],
  isOwnerOfExistingMacro = false
): Record<string, unknown> | undefined {
  return isMacroAdmin(roles) ? undefined : { name: ["in", []] };
}

/** Every agent reads Global macros, so the Macros page is always offered. */
export function hasAnyMacroCapability(roles: string[]): boolean {
  return true;
}

/** `ptype` on a macro's current scope and teams; owners of Personal macros are handled by callers. */
export function hasMacroScopePermission(
  ptype: MacroPtype,
  scope: string,
  teams: string[],
  ownTeams: string[],
  roles: string[]
): boolean {
  if (isMacroAdmin(roles)) return true;
  if (scope === "Personal") return ptype === "create";
  if (ptype !== "read") return false;
  if (scope === "Global") return true;
  const own = new Set(ownTeams);
  return scope === "Team" && teams.some((team) => own.has(team));
}
