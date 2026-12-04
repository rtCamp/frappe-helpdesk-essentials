// New file (no stock equivalent): display helpers for macro previews.
import { __ } from "@/translation";

/** A value a macro sets, as text; an empty one clears the field. */
export function describeMacroValue(value: unknown): string {
  if (value === undefined || value === null || value === "")
    return __("(clear)");
  return String(value);
}
