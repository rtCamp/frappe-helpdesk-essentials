<!-- New file (no stock equivalent): the Activity tab of a document page. Lists
     the document's field changes from get_doc_history in the @framework/ui
     timeline; it fills the height its flex-column parent leaves it. -->
<template>
  <TimelineContainer>
    <ActivityTimeline
      :activities="activities"
      :loading="history.loading"
      class="md:px-5"
    >
      <template #empty>
        <div class="text-ink-gray-4 text-center mt-10 text-sm">
          {{ __("No activity found") }}
        </div>
      </template>
    </ActivityTimeline>
  </TimelineContainer>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import {
  ActivityTimeline,
  TimelineContainer,
  type LogActivity,
} from "@framework/ui/ActivityTimeline";
import { createResource } from "frappe-ui";
import { computed, watch } from "vue";

const props = defineProps<{
  doctype: string;
  docname: string;
}>();

interface HistoryEntry {
  name: string;
  user: string;
  content: string;
  creation: string;
}

const history = createResource({
  url: "frappe_helpdesk_essentials.common.api.get_doc_history",
  method: "GET",
});

watch(
  () => [props.doctype, props.docname],
  () => history.submit({ doctype: props.doctype, docname: props.docname }),
  { immediate: true }
);

// The history comes newest first; the timeline lists oldest first.
const activities = computed<LogActivity[]>(() =>
  ((history.data as HistoryEntry[]) ?? [])
    .map((entry, index) => ({
      type: "log" as const,
      key: `log:${entry.name}-${index}`,
      timestamp: entry.creation,
      author: { fullname: entry.user },
      data: {
        name: entry.name,
        subtype: "edited" as const,
        text: entry.user + entry.content,
      },
    }))
    .reverse()
);
</script>
