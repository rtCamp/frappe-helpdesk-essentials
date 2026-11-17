// New file (no stock equivalent): who may change a view, mirroring
// frappe_helpdesk_essentials/views/permissions.py. Managers manage every view;
// other agents only their own views that are neither public nor team-restricted.
import { useAuthStore } from "@/stores/auth";

interface ScopedView {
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
