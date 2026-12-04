<!-- New file (no stock equivalent): dialog that creates a macro and opens it. -->
<template>
  <Dialog v-model="show" :title="__('New Macro')" size="3xl">
    <template #default>
      <div class="flex flex-col gap-4 py-2 max-h-[70vh] overflow-y-auto pr-1">
        <MacroFormContent
          :macro-data="macroData"
          :errors="errors"
          @validate="validate"
        />
      </div>
    </template>

    <template #actions>
      <div class="flex gap-2 justify-end">
        <Button :label="__('Cancel')" @click="show = false" />
        <Button
          :label="__('Create')"
          variant="solid"
          theme="gray"
          :loading="saving"
          @click="onSave"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Button, call, Dialog, toast } from "frappe-ui";
import { __ } from "@/translation";
import { getErrorMessage } from "@/utils";
import MacroFormContent from "./MacroFormContent.vue";
import { macroDocValues, newMacro, useMacroForm } from "./useMacroForm";

const show = defineModel<boolean>();

const router = useRouter();
const { macroData, errors, validate, reset } = useMacroForm();
const saving = ref(false);

watch(show, (isOpen) => {
  if (isOpen) reset(newMacro());
});

async function onSave() {
  const error = validate();
  if (error) {
    toast.error(error);
    return;
  }
  saving.value = true;
  try {
    const macro = await call("frappe.client.insert", {
      doc: {
        doctype: "HDX Macro",
        ...macroDocValues(macroData.value),
        teams: macroData.value.teams.map((team) => ({ team })),
        actions: macroData.value.actions,
      },
    });
    show.value = false;
    toast.success(__("Macro created"));
    router.push({ name: "MacroView", params: { macroId: macro.name } });
  } catch (e) {
    getErrorMessage(e, true, __("Failed to save macro"));
  } finally {
    saving.value = false;
  }
}
</script>
