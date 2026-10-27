<!-- New file (no stock equivalent): dialog that creates an HDX Trigger and opens it. -->
<template>
  <Dialog v-model="show" :options="{ title: __('New Trigger'), size: '3xl' }">
    <template #body-content>
      <div class="flex flex-col gap-5 py-2">
        <div class="border rounded-lg p-4 flex flex-col gap-4">
          <div class="text-sm font-semibold text-ink-gray-8">
            {{ __("Trigger Details") }}
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-sm font-medium text-ink-gray-7">
              {{ __("Trigger Name") }}
              <span class="text-ink-red-6">*</span>
            </label>
            <FormControl
              v-model="form.trigger_name"
              type="text"
              :placeholder="__('Enter trigger name')"
              autofocus
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-sm font-medium text-ink-gray-7">{{
              __("Description")
            }}</label>
            <FormControl
              v-model="form.description"
              type="textarea"
              :placeholder="__('Optional description')"
              :rows="2"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-sm font-medium text-ink-gray-7">
              {{ __("Category") }}
              <span class="text-ink-red-6">*</span>
            </label>
            <Link
              v-model="form.category"
              doctype="HDX Trigger Category"
              :placeholder="__('Select category')"
              :page-length="20"
            />
          </div>

          <div class="flex items-center gap-2">
            <FormControl v-model="form.disable" type="checkbox" />
            <label
              class="text-sm font-medium text-ink-gray-7 cursor-pointer"
              @click="form.disable = !form.disable"
            >
              {{ __("Disable") }}
            </label>
          </div>
        </div>

        <div class="border rounded-lg p-4 flex flex-col gap-4">
          <div class="text-sm font-semibold text-ink-gray-8">
            {{ __("Conditions") }}
          </div>
          <div class="text-xs text-ink-gray-4">
            {{
              __(
                "Define when this trigger fires. Conditions are evaluated against the HD Ticket doctype."
              )
            }}
          </div>

          <div class="flex flex-col gap-2">
            <div class="text-sm font-medium text-ink-gray-7">
              {{ __("Meet ALL of the following") }}
            </div>
            <TriggerConditionsSection
              :conditions="form.meet_all"
              conjunction="and"
              @update:conditions="form.meet_all = $event"
            />
          </div>

          <div class="flex flex-col gap-2">
            <div class="text-sm font-medium text-ink-gray-7">
              {{ __("Meet ANY of the following") }}
            </div>
            <TriggerConditionsSection
              :conditions="form.meet_any"
              conjunction="or"
              @update:conditions="form.meet_any = $event"
            />
          </div>
        </div>

        <div class="border rounded-lg p-4 flex flex-col gap-4">
          <div class="text-sm font-semibold text-ink-gray-8">
            {{ __("Actions") }}
          </div>
          <TriggerActionsSection
            :actions="form.actions"
            @update:actions="form.actions = $event"
          />
        </div>
      </div>
    </template>

    <template #actions>
      <div class="flex gap-2 justify-end">
        <Button :label="__('Cancel')" @click="show = false" />
        <Button
          :label="__('Create')"
          variant="solid"
          :loading="createTrigger.loading"
          :disabled="!form.trigger_name || !form.category"
          @click="handleCreate"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import TriggerActionsSection from "@/components/trigger/TriggerActionsSection.vue";
import TriggerConditionsSection from "@/components/trigger/TriggerConditionsSection.vue";
import { Link } from "@/components";
import { __ } from "@/translation";
import { Button, createResource, Dialog, FormControl, toast } from "frappe-ui";
import { reactive, watch } from "vue";
import { useRouter } from "vue-router";

interface ActionItem {
  category: string;
  sub_category: string;
  value: string;
  subject: string;
  message: string;
}

interface TriggerResult {
  name: string;
}

interface FrappeError {
  messages?: string[];
  message?: string;
}

const router = useRouter();

const show = defineModel<boolean>();
watch(show, (isOpen) => {
  if (isOpen) resetForm();
});

const createTrigger = createResource({ url: "frappe.client.insert" });

const form = reactive({
  trigger_name: "",
  description: "",
  category: "",
  disable: false,
  meet_all: [] as unknown[],
  meet_any: [] as unknown[],
  actions: [] as ActionItem[],
});

function resetForm() {
  form.trigger_name = "";
  form.description = "";
  form.category = "";
  form.disable = false;
  form.meet_all = [];
  form.meet_any = [];
  form.actions = [];
}

const REQUIRES_MESSAGE = new Set(["_autoreply", "_add_comment"]);

function validateActions(actions: ActionItem[]): string | null {
  for (const action of actions) {
    if (action.sub_category && REQUIRES_MESSAGE.has(action.sub_category)) {
      const stripped = (action.message || "").replace(/<[^>]*>/g, "").trim();
      if (!stripped) {
        return action.sub_category === "_autoreply"
          ? __("Autoreply message cannot be empty")
          : __("Comment body cannot be empty");
      }
    }
    if (
      action.category === "Notify By" &&
      action.sub_category &&
      action.value
    ) {
      const stripped = (action.message || "").replace(/<[^>]*>/g, "").trim();
      if (!stripped) {
        return __("Notification message cannot be empty");
      }
      if (!(action.subject || "").trim()) {
        return __("Notification subject cannot be empty");
      }
    }
  }
  return null;
}

function handleCreate() {
  if (!form.trigger_name || !form.category) return;

  const actionError = validateActions(form.actions);
  if (actionError) {
    toast.error(actionError);
    return;
  }

  createTrigger.submit(
    {
      doc: {
        doctype: "HDX Trigger",
        trigger_name: form.trigger_name,
        trigger_category: form.category,
        description: form.description,
        disabled: form.disable,
        meet_all: JSON.stringify(form.meet_all),
        meet_any: JSON.stringify(form.meet_any),
        actions: form.actions.map((action) => ({
          doctype: "HDX Trigger Action",
          category: action.category || "",
          sub_category: action.sub_category || "",
          value: action.value || "",
          subject: action.subject || "",
          message: action.message || "",
        })),
      },
    },
    {
      onSuccess(data: TriggerResult) {
        show.value = false;
        toast.success(__("Trigger created"));
        router.push({ name: "Trigger", params: { triggerId: data.name } });
      },
      onError(err: FrappeError) {
        const msg =
          err?.messages?.[0] || err?.message || __("Failed to create trigger");
        toast.error(msg);
      },
    }
  );
}
</script>
