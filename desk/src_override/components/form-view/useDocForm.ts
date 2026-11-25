// New file (no stock equivalent): loads one document and its doctype meta for
// the @framework/ui FormLayout, tracks edits and saves only the changed fields
// (so saves from two tabs that change different fields both keep).
import {
  computed,
  provide,
  ref,
  toValue,
  watch,
  type MaybeRefOrGetter,
} from "vue";
import { call, createResource, toast } from "frappe-ui";
import { useDoctypeMeta } from "@framework/ui";
import {
  buildLayoutFromMeta,
  CommitKey,
  NO_COMMIT,
  type Decorator,
} from "@framework/ui/FormLayout";
import { useUnsavedChangesGuard } from "@/composables/useUnsavedChangesGuard";
import { getErrorMessage } from "@/utils";
import { useHdxPermissions } from "@/stores/hdxPermissions";

type Doc = Record<string, unknown> & {
  name: string;
  owner: string;
  creation: string;
  modified: string;
};

// Loaded values come as 0/1, numbers and null; controls emit booleans,
// strings and "".
const same = (a: unknown, b: unknown) =>
  (a ?? "") === (b ?? "") || (a != null && b != null && a == b);

export function useDocForm(options: {
  doctype: MaybeRefOrGetter<string>;
  docname: MaybeRefOrGetter<string>;
  decorate?: Decorator;
}) {
  const doctype = () => toValue(options.doctype);
  const docname = () => toValue(options.docname);

  const { perms } = useHdxPermissions();
  const canWrite = computed(
    () => perms.can_write?.includes(doctype()) ?? false
  );

  // Field commits carry no form scripts here.
  provide(CommitKey, NO_COMMIT);

  const { meta } = useDoctypeMeta(doctype);
  const layout = computed(() =>
    buildLayoutFromMeta(
      (meta.value?.fields ?? []).map((field) =>
        canWrite.value ? field : { ...field, read_only: 1 as const }
      ),
      { decorate: options.decorate }
    )
  );

  const resource = createResource({ url: "frappe.client.get" });
  // A response for a record the user has already left is ignored.
  const doc = computed<Doc | null>(() =>
    resource.data?.name === docname() ? resource.data : null
  );
  const values = ref<Record<string, unknown>>({});

  function load() {
    resource.submit({ doctype: doctype(), name: docname() });
  }
  watch([doctype, docname], load, { immediate: true });

  function discard() {
    values.value = { ...(doc.value || {}) };
  }
  watch(doc, discard);

  const changes = computed(() => {
    const loaded = doc.value;
    if (!loaded) return {};
    return Object.fromEntries(
      Object.entries(values.value).filter(
        ([key, value]) => !same(value, loaded[key])
      )
    );
  });
  const isDirty = computed(() => Object.keys(changes.value).length > 0);
  useUnsavedChangesGuard(isDirty);

  const saving = ref(false);
  async function save(successMessage: string) {
    saving.value = true;
    try {
      await call("frappe.client.set_value", {
        doctype: doctype(),
        name: docname(),
        fieldname: changes.value,
      });
      await resource.reload();
      toast.success(successMessage);
      return true;
    } catch (error) {
      getErrorMessage(error, true);
      return false;
    } finally {
      saving.value = false;
    }
  }

  return {
    doc,
    values,
    layout,
    canWrite,
    loading: computed(() => resource.loading && !doc.value),
    isDirty,
    saving,
    save,
    discard,
  };
}
