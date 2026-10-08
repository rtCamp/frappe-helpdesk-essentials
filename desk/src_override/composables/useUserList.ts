// New file (no stock equivalent): user search for pickers.
import { createResource } from "frappe-ui";
import { computed, ref } from "vue";

export interface UserOption {
  name: string;
  email: string;
  full_name: string;
  user_image: string | null;
}

// Shape returned by frappe.desk.search.search_link
interface SearchLinkResult {
  value: string;       // user name (email)
  label: string;
  description: string; // full_name
}

export function useUserSearch() {
  const searchQuery = ref("");
  let searchTimer: ReturnType<typeof setTimeout> | null = null;

  const searchResource = createResource({
    url: "frappe.desk.search.search_link",
    initialData: [] as SearchLinkResult[],
  });

  function onUserSearch(query: string) {
    searchQuery.value = query;
    if (searchTimer) clearTimeout(searchTimer);
    if (!query.trim()) return;
    searchTimer = setTimeout(() => {
      searchResource.submit({
        doctype: "User",
        txt: query.trim(),
        filters: JSON.stringify({ enabled: 1, user_type: "System User" }),
        page_length: 30,
      });
    }, 300);
  }

  // null when idle or in-flight — components fall back to userStore.users.data
  const searchResults = computed<UserOption[] | null>(() => {
    if (!searchQuery.value.trim() || searchResource.loading) return null;
    return ((searchResource.data || []) as SearchLinkResult[]).map((r) => ({
      name: r.value,
      email: r.value,
      full_name: r.description || r.value,
      user_image: null,
    }));
  });

  const userSearchLoading = computed(() => !!searchResource.loading);

  return { searchResults, onUserSearch, userSearchLoading };
}
