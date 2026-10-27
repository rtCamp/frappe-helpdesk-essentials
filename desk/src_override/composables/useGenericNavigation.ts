// New file (no stock equivalent): list context for previous/next navigation.
import { ref, type Ref } from "vue";
import { useRouter } from "vue-router";

interface NavState {
  ids: Ref<string[]>;
  currentIndex: Ref<number>;
}

// Module-level, so the list page and the detail page share it per doctype.
const stateByDoctype = new Map<string, NavState>();

const getState = (doctype: string): NavState => {
  if (!stateByDoctype.has(doctype)) {
    stateByDoctype.set(doctype, {
      ids: ref<string[]>([]),
      currentIndex: ref(0),
    });
  }
  return stateByDoctype.get(doctype)!;
};

const sessionKey = (doctype: string) => `navCtx::${doctype}`;

interface ListResource {
  data?: {
    data?: Array<{ name: string }>;
  };
}

interface ListViewBuilderRef {
  list?: ListResource;
}

// Called by a list page before opening a record. Uses the rows the
// ListViewBuilder already rendered, so filters and sorting are applied.
export const setNavigationContext = (
  doctype: string,
  listRef: ListViewBuilderRef | null | undefined,
  currentId: string
) => {
  const rows = listRef?.list?.data?.data || [];
  const ids = rows.map((row) => String(row.name));

  if (!ids.includes(currentId)) ids.unshift(currentId);
  const idx = ids.indexOf(currentId);

  const state = getState(doctype);
  state.ids.value = ids;
  state.currentIndex.value = idx;
  try {
    sessionStorage.setItem(sessionKey(doctype), JSON.stringify({ ids, idx }));
  } catch {
    // sessionStorage unavailable: navigation still works from memory.
  }
};

export const useRecordNavigation = (
  doctype: string,
  routeName: string,
  idParam: string
) => {
  const { ids, currentIndex } = getState(doctype);
  const router = useRouter();

  const navigateTo = (id: string) =>
    router.push({
      name: routeName,
      params: { [idParam]: encodeURIComponent(id) },
    });

  const goToNext = () => {
    if (!ids.value.length || currentIndex.value >= ids.value.length - 1)
      return null;
    currentIndex.value += 1;
    const next = ids.value[currentIndex.value];
    navigateTo(next);
    return next;
  };

  const goToPrevious = () => {
    if (currentIndex.value <= 0) return null;
    currentIndex.value -= 1;
    const prev = ids.value[currentIndex.value];
    navigateTo(prev);
    return prev;
  };

  const getNext = (): string | null =>
    ids.value.length && currentIndex.value < ids.value.length - 1
      ? ids.value[currentIndex.value + 1]
      : null;

  const getPrevious = (): string | null =>
    currentIndex.value > 0 ? ids.value[currentIndex.value - 1] : null;

  // Context comes from memory (opened from the list or via prev/next), then
  // sessionStorage (detail page refreshed). Opened directly, the list is just
  // this record, so both arrows are disabled.
  const initNavigation = (currentId: string) => {
    if (ids.value.length) {
      const idx = ids.value.indexOf(currentId);
      if (idx >= 0) {
        currentIndex.value = idx;
        return;
      }
    }

    try {
      const raw = sessionStorage.getItem(sessionKey(doctype));
      if (raw) {
        const saved = JSON.parse(raw) as { ids: string[]; idx: number };
        const idx = saved.ids.indexOf(currentId);
        if (idx >= 0) {
          ids.value = saved.ids;
          currentIndex.value = idx;
          return;
        }
      }
    } catch {
      // Missing or unreadable saved context: fall through.
    }

    ids.value = [currentId];
    currentIndex.value = 0;
  };

  return {
    ids,
    currentIndex,
    goToNext,
    goToPrevious,
    getNext,
    getPrevious,
    initNavigation,
  };
};
