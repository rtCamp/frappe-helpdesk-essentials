// New file (no stock equivalent): dropdown option shape for a person.
// The id (email) goes in the description; it stays empty when it equals the
// label so a name like Administrator is not printed twice.
export function personOption(name: string | null | undefined, id: string) {
  const label = name || id;
  return { label, value: id, description: label !== id ? id : "" };
}
