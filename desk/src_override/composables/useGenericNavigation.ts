// New file (no stock equivalent): list context for previous/next navigation.
import { ref, type Ref } from "vue";
import { useRouter } from "vue-router";

// Module-level state – shared across all component instances per doctype.
interface NavState {
  ids: Ref<string[]>;
  currentIndex: Ref<number>;
}

const stateMap = new Map<string, NavState>();

const getState = (doctype: string): NavState => {
  if (!stateMap.has(doctype)) {
    stateMap.set(doctype, {
      ids: ref<string[]>([]),
      currentIndex: ref(0),
    });
  }
  return stateMap.get(doctype)!;
};

const SESSION_KEY = (doctype: string) => `navCtx::${doctype}`;

interface ListResource {
  data?: {
    data?: Array<{ name: string }>;
  };
}

interface ListViewBuilderRef {
  list?: ListResource;
}

// Call this from the LIST PAGE before navigating to a detail record.
// Reads the currently rendered rows from a ListViewBuilder ref – filters,
// quick-filters and sorting are already applied, zero API calls needed.
export const setNavigationContext = (
  doctype: string,
  listRef: ListViewBuilderRef | null | undefined,
  currentId: string,
) => {
  const rawRows = listRef?.list?.data?.data;

  const rows: Array<{ name: string }> = rawRows || [];
  const ids = rows.map((r) => String(r.name));

  if (!ids.includes(currentId)) ids.unshift(currentId);
  const idx = ids.indexOf(currentId);

  const state = getState(doctype);
  state.ids.value = ids;
  state.currentIndex.value = idx;
  try {
    const payload = JSON.stringify({ ids, idx });
    sessionStorage.setItem(SESSION_KEY(doctype), payload);
  } catch {
    // Ignore silently.
  }
};

// useRecordNavigation
// Used internally by GenericNavigation.vue only.
export const useRecordNavigation = (
  doctype: string,
  routeName: string,
  idParam: string,
  encodeId: (id: string) => string = encodeURIComponent,
) => {
  const { ids, currentIndex } = getState(doctype);
  const router = useRouter();

  const navigateTo = (id: string) =>
    router.push({ name: routeName, params: { [idParam]: encodeId(id) } });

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

  /**
   * Resolves nav context for a given record ID. Fully synchronous, no API.
   *
   * Priority:
   *  1. In-memory state  – user came from the list or pressed prev/next.
   *  2. sessionStorage   – same list after a detail-page refresh.
   *  3. No context       – direct URL / bookmark: ids = [currentId] so
   *                        prev/next buttons are naturally disabled.
   */
  const initNavigation = (currentId: string) => {
    if (ids.value.length) {
      const idx = ids.value.indexOf(currentId);
      if (idx >= 0) {
        currentIndex.value = idx;
        return;
      }
    }

    try {
      const key = SESSION_KEY(doctype);
      const raw = sessionStorage.getItem(key);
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
      // Ignore silently.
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
