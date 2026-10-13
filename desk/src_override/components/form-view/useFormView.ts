// New file (no stock equivalent): meta-driven form state.
/**
 * Override: Composable providing shared form context via Vue provide/inject,
 * equivalent to React's FormContextProvider.
 */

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

  const ctx: FormViewContext = { docname, doctype, mutateData };
  provide(FORM_VIEW_KEY, ctx);
  return ctx;
};

export const useFormView = (): FormViewContext => {
  const ctx = inject(FORM_VIEW_KEY);
  if (!ctx) {
    throw new Error("useFormView must be used within a FormView component");
  }
  return ctx;
};
