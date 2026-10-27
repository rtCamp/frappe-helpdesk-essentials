// New file (no stock equivalent): FormView context (doctype, docname, mutate
// callback) shared with nested fields through provide/inject.

import { inject, provide, ref, type InjectionKey, type Ref } from "vue";

type MutateFn = (...args: unknown[]) => void;

interface FormViewContext {
  docname: Ref<string>;
  doctype: Ref<string>;
  mutateData: Ref<MutateFn | null>;
}

const FORM_VIEW_KEY: InjectionKey<FormViewContext> = Symbol("FormViewContext");

export const provideFormView = () => {
  const docname = ref("");
  const doctype = ref("");
  const mutateData = ref<MutateFn | null>(null);

  const context: FormViewContext = { docname, doctype, mutateData };
  provide(FORM_VIEW_KEY, context);
  return context;
};

export const useFormView = (): FormViewContext => {
  const context = inject(FORM_VIEW_KEY);
  if (!context) {
    throw new Error("useFormView must be used within a FormView component");
  }
  return context;
};
