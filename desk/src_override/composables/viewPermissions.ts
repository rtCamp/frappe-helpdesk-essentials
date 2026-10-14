// New file (no stock equivalent). Who may change a view, as the server decides it in
// frappe_helpdesk_extended/views/permissions.py: managers manage every view; other agents only
// their own personal views (not public, not team-restricted).
import { useAuthStore } from "@/stores/auth";

export interface ScopedView {
  user?: string;
  public?: boolean | number;
  hdx_team_restricted?: boolean | number;
  hdx_teams?: { team: string }[];
}

export function isViewManager(): boolean {
  const auth = useAuthStore();
  return Boolean(auth.isAdmin || auth.isManager);
}

export function canManageView(view?: ScopedView | null): boolean {
  if (!view) return false;
  if (isViewManager()) return true;
  const auth = useAuthStore();
  return view.user === auth.userId && !view.public && !view.hdx_team_restricted;
}

export function isSharedView(view?: ScopedView | null): boolean {
  return Boolean(view?.public || view?.hdx_team_restricted);
}
