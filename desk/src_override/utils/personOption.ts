// New file (no stock equivalent): dropdown option shape for a person.
/**
 * Dropdown option for a person: display name as the label, the id (email)
 * as the description so rows read "name over email". Description stays
 * empty when the two match so Administrator does not print twice.
 */
export function personOption(name: string | null | undefined, id: string) {
  const label = name || id;
  return { label, value: id, description: label !== id ? id : "" };
}
