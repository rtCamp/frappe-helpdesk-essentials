// New file (no stock equivalent): meta-driven form types.
/**
 * Override: Created to provide a Vue-based FormView component system
 * equivalent to the React FormView, using frappe-ui components.
 */

import type { Component } from "vue";

export interface Field {
  fieldtype: string;
  label?: string | null;
  value?: string | number | ChildRow[] | null;
  reqd?: string | number;
  read_only?: string | number;
  options?: string;
  description?: string | null;
  dynamicDescription?: (
    value: string | number | ChildRow[] | null | undefined,
    formValues: Record<string, unknown>
  ) => string;
  fieldname: string;
  fetch_from?: string | null;
  depends_on?: string;
  default?: string | number | null;
  link?: {
    doctype?: string;
    name?: string;
    route?: string;
    reference_doctype?: string;
    ignore_user_permissions?: number | boolean;
    page_length?: number;
    searchfield?: string;
    title_field_name?: string;
    title_field_value?: string;
  };
  link_filters?: Array<[string, string, string | number | string[]]>;
  query?: string | null;
  hidden?: number;
  child_meta?: ChildMetaField[];
  collapsible?: number;
  make_attachment_public?: number;
  maxChars?: number;
}

export interface Section {
  title: string;
  collapsible?: number;
  columns: Field[][];
}

export type FieldConfigType = Record<string, Record<string, boolean | string>>;

export interface ChildMetaField {
  label: string | null;
  fieldname: string;
  fieldtype: string;
  in_list_view: number;
  read_only: number;
  reqd: number;
  options: string;
  fetch_from?: string | null;
  description?: string | null;
  parentfield: string;
  link?: Record<string, string>;
  link_filters?: Array<[string, string, string | number | string[]]>;
  title_field?: string | null;
  query?: string | null;
}

export interface ChildRow {
  idx: number;
  [key: string]: unknown;
}

export interface CustomTab {
  component: Component;
}
