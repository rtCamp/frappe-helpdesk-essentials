// New file (no stock equivalent): meta-driven form exports.
/**
 * Override: FormView component system barrel export.
 * Provides a Vue-based form rendering system equivalent to the React FormView.
 */

export { default as FormView } from "./FormView.vue";
export { default as FieldRenderer } from "./FieldRenderer.vue";
export { default as RenderField } from "./RenderField.vue";
export { default as ChildTable } from "./ChildTable.vue";
export { default as TableMultiSelect } from "./TableMultiSelect.vue";
export { default as DynamicFormDialog } from "./DynamicFormDialog.vue";
export { useFormView, provideFormView } from "./useFormView";
export type {
  Field,
  Section,
  FieldConfigType,
  ChildMetaField,
  ChildRow,
  CustomTab,
} from "./types";
