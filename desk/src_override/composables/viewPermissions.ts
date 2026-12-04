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

/** Who sees a view, as the view editors save it. A shared view is never pinned. */
export interface ViewVisibility {
  public: 0 | 1;
  hdx_team_restricted: 0 | 1;
  hdx_teams: { team: string }[];
  pinned?: 0;
}

export type ViewVisibilityChoice = "private" | "public" | "team";

export function visibilityChoice(
  view?: ScopedView | null
): ViewVisibilityChoice {
  if (view?.public) return "public";
  if (view?.hdx_team_restricted) return "team";
  return "private";
}

export function toViewVisibility(
  choice: ViewVisibilityChoice,
  teams: string[] = []
): ViewVisibility {
  if (choice === "private")
    return { public: 0, hdx_team_restricted: 0, hdx_teams: [] };
  return {
    public: choice === "public" ? 1 : 0,
    hdx_team_restricted: choice === "team" ? 1 : 0,
    hdx_teams: choice === "team" ? teams.map((team) => ({ team })) : [],
    pinned: 0,
  };
}

/** False while the visibility is still loading (null) or a team view has no team. */
export function isVisibilityComplete(
  visibility?: ViewVisibility | null
): boolean {
  if (visibility === undefined) return true;
  return Boolean(
    visibility &&
      !(visibility.hdx_team_restricted && !visibility.hdx_teams.length)
  );
}
