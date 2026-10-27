// New file (no stock equivalent): macro permission checks matching hdx_macro.py.
// Managers (System Manager, Agent Manager, Administrator) manage every macro.
// Other agents create and edit only their own Personal macros. `roles` is the
// user's role list from useHdxPermissions().perms.roles.

const MANAGER_ROLES = ["System Manager", "Agent Manager", "Administrator"];

export function isMacroAdmin(roles: string[]): boolean {
  return roles.some((role) => MANAGER_ROLES.includes(role));
}

/** Shared scopes (Team, Global) are offered to managers only. */
export function canOfferMacroScope(scope: string, roles: string[]): boolean {
  return isMacroAdmin(roles) || scope === "Personal";
}

/** Every agent may create a Personal macro. */
export function canCreateAnyMacro(_roles: string[]): boolean {
  return true;
}

/** Bulk delete from the list is for managers only. */
export function canDeleteAnyMacro(roles: string[]): boolean {
  return isMacroAdmin(roles);
}

/** Filter for the Teams picker: every team for managers, none otherwise. */
export function macroTeamFilter(
  roles: string[]
): Record<string, unknown> | undefined {
  return isMacroAdmin(roles) ? undefined : { name: ["in", []] };
}
