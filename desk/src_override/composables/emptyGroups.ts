// New file (no stock equivalent): the ListViewBuilder emptyGroups option. A group_by list shows these groups
// even when no row falls in them, as long as every row is loaded and no filter is applied, so a group is never
// shown empty wrongly.
import { normalizeFilters } from "@helpdesk/shared/filter";

type GroupOption = { label: string; value: string };

// The groups of the rows plus the missing empty groups, in the server's order: by label (descending when
// sorted so on the group field), General first and the group without a value last.
export function withEmptyGroups(
  groupByField: { name: string; options?: GroupOption[] },
  list: any,
  emptyGroups: GroupOption[] = []
): GroupOption[] {
  const groups = [...(groupByField.options || [])];
  const partial =
    normalizeFilters(list.params?.filters).length > 0 ||
    list.data.row_count < list.data.total_count;
  const missing = partial
    ? []
    : emptyGroups.filter(
        (group) => !groups.some((option) => option.value === group.value)
      );
  if (!missing.length) return groups;

  const descending = new RegExp(`\\b${groupByField.name}\\s+desc\\b`).test(
    list.params?.order_by || ""
  );
  const named = [...groups.filter((option) => option.value), ...missing];
  named.sort((a, b) => {
    const order = (a.label || "") < (b.label || "") ? -1 : 1;
    return descending ? -order : order;
  });
  const general = named.findIndex((option) => option.label === "General");
  if (general > 0) named.unshift(...named.splice(general, 1));
  return [...named, ...groups.filter((option) => !option.value)];
}
