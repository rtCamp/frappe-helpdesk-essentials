<!-- Overrides helpdesk desk/src/components/ViewModal.vue: managers choose Private, Public or Team visibility, with a team picker for Team. -->
<template>
  <Dialog v-model:open="viewDialogConfig.show" :title="modalInfo.modalTitle">
    <template #default>
      <div class="flex flex-col gap-4">
        <div>
          <div class="mb-1.5 text-base text-ink-gray-5">
            {{ __("Name") }} <span class="text-ink-red-3">*</span>
          </div>
          <FormControl
            size="sm"
            type="text"
            :placeholder="__('My Open Tickets')"
            v-model="view.label"
          />
        </div>
        <div>
          <div class="mb-1.5 text-base text-ink-gray-5">{{ __("Icon") }}</div>
          <div class="flex items-center gap-2">
            <div
              v-if="currentIsEmoji"
              class="grid size-7 shrink-0 place-items-center rounded bg-surface-gray-3 text-base leading-none"
              :title="__('Current icon')"
            >
              {{ view.icon }}
            </div>
            <IconPicker
              v-model="pickerIcon"
              :max-icons="1000"
              class="flex-1"
              :placeholder="
                currentIsEmoji
                  ? __('Replace with an icon...')
                  : __('Select an icon...')
              "
            />
          </div>
        </div>
        <!-- Managers choose who sees the view. Only managers share views, and the
        customer portal has no shared views. -->
        <div v-if="canChooseVisibility">
          <div class="mb-1.5 text-base text-ink-gray-5">
            {{ __("Visibility") }}
          </div>
          <FormControl
            type="select"
            size="sm"
            :options="visibilityOptions"
            v-model="visibility"
          />
        </div>
        <div v-if="canChooseVisibility && visibility === 'team'">
          <div class="mb-1.5 text-base text-ink-gray-5">
            {{ __("Teams") }} <span class="text-ink-red-3">*</span>
          </div>
          <MultiSelect
            v-model="teams"
            :options="teamOptions"
            :placeholder="__('Select teams')"
          />
        </div>
        <div v-if="isCreateMode && visibility === 'private'">
          <FormControl
            type="checkbox"
            :label="__('Pin to sidebar')"
            v-model="view.pinned"
          />
        </div>
      </div>
    </template>
    <template #actions>
      <Button
        :label="modalInfo.buttonLabel"
        variant="solid"
        :disabled="!canSubmit"
        @click="submit"
        class="w-full"
      />
    </template>
  </Dialog>
</template>

<script setup>
import { isViewManager } from "@/composables/viewPermissions";
import { __ } from "@/translation";
import { isCustomerPortal, isEmoji } from "@/utils";
import {
  call,
  createListResource,
  Dialog,
  MultiSelect,
  toast,
} from "frappe-ui";
import { parseFrappeErrorMsg } from "@/utils/frappeError";
import { IconPicker } from "frappe-ui/icons";
import { computed, ref } from "vue";

let viewDialogConfig = defineModel();

// New views start with the ticket icon preselected - it is also what an
// empty icon falls back to when rendering.
const isCreate = !["edit", "duplicate"].includes(viewDialogConfig.value.mode);

const view = ref({
  label: viewDialogConfig.value.view.label || "",
  icon: viewDialogConfig.value.view.icon || (isCreate ? "ticket" : ""),
  name: viewDialogConfig.value.view.name || "",
  pinned: false,
  public: false,
});

// frappe-ui's IconPicker is lucide-only. Legacy views may store an emoji, which
// the picker would otherwise echo as raw text. Hide non-lucide values from the
// picker (showing the placeholder) while keeping the stored icon intact, so a
// no-op edit preserves the emoji and picking a lucide icon migrates it.
const currentIsEmoji = computed(() => isEmoji(view.value.icon));

const pickerIcon = computed({
  get: () => {
    const icon = view.value.icon;
    if (!icon || isEmoji(icon)) return "";
    return icon;
  },
  set: (value) => {
    view.value.icon = value || "";
  },
});

const isCreateMode = computed(() => modalInfo.value.action === "create");

// Duplicates always start private; their owner can share them afterwards.
const canChooseVisibility = computed(
  () =>
    isViewManager() &&
    !isCustomerPortal.value &&
    modalInfo.value.action !== "duplicate",
);

const visibilityOptions = [
  { label: __("Private"), value: "private" },
  { label: __("Public"), value: "public" },
  { label: __("Team"), value: "team" },
];
const visibility = ref("private");
const teams = ref([]);

const teamList = createListResource({
  doctype: "HD Team",
  fields: ["name"],
  filters: { disabled: 0 },
  orderBy: "name asc",
  pageLength: 1000,
  auto: true,
});
const teamOptions = computed(() =>
  (teamList.data || []).map((team) => ({ label: team.name, value: team.name })),
);

// When editing, load the stored visibility and teams first and block saving
// until then, so an early save cannot reset a shared view to private.
const visibilityLoaded = ref(
  !(viewDialogConfig.value.mode === "edit" && view.value.name),
);
if (!visibilityLoaded.value) {
  call("frappe.client.get", { doctype: "HD View", name: view.value.name })
    .then((doc) => {
      visibility.value = doc.public
        ? "public"
        : doc.hdx_team_restricted
          ? "team"
          : "private";
      teams.value = (doc.hdx_teams || []).map((row) => row.team);
      visibilityLoaded.value = true;
    })
    .catch((error) => {
      // Saving stays blocked: without the stored visibility a save could make a shared view private.
      toast.error(
        parseFrappeErrorMsg(
          error,
          __(
            "Could not load this view's visibility. Close the dialog and try again.",
          ),
        ),
      );
    });
}

const canSubmit = computed(
  () =>
    visibilityLoaded.value &&
    view.value.label.trim() &&
    !(
      canChooseVisibility.value &&
      visibility.value === "team" &&
      !teams.value.length
    ),
);

function submit() {
  const payload = { ...view.value };
  if (canChooseVisibility.value) {
    payload.public = visibility.value === "public";
    payload.pinned = visibility.value === "private" && view.value.pinned;
    payload.visibility = {
      public: visibility.value === "public" ? 1 : 0,
      hdx_team_restricted: visibility.value === "team" ? 1 : 0,
      hdx_teams:
        visibility.value === "team"
          ? teams.value.map((team) => ({ team }))
          : [],
    };
  }
  emit("update", payload, modalInfo.value.action);
}

const modalInfo = computed(() => {
  return {
    modalTitle:
      viewDialogConfig.value.mode === "edit"
        ? "Edit View"
        : viewDialogConfig.value.mode === "duplicate"
          ? "Duplicate View"
          : "Create View",
    buttonLabel:
      viewDialogConfig.value.mode === "edit"
        ? "Update"
        : viewDialogConfig.value.mode === "duplicate"
          ? "Duplicate"
          : "Create",
    action:
      viewDialogConfig.value.mode === "edit"
        ? "update"
        : viewDialogConfig.value.mode === "duplicate"
          ? "duplicate"
          : "create",
  };
});

const emit = defineEmits(["update"]);
</script>
