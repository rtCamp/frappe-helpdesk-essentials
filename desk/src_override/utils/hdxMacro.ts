// New file (no stock equivalent): display helpers for macro previews.

export function describeMacroValue(value: unknown, emptyLabel: string): string {
  if (value === undefined || value === null || value === "") return emptyLabel;
  return String(value);
}
