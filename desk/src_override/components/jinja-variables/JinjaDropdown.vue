<!-- New file (no stock equivalent): floating list of Jinja variables grouped by
     source, positioned at a caret and flipped above it near the viewport bottom. -->
<template>
  <Teleport to="body">
    <div
      v-if="active && items.length"
      :style="style"
      class="fixed z-[9999] min-w-[220px] max-w-[320px] overflow-y-auto rounded-lg border border-outline-gray-1 bg-surface-base shadow-xl pb-1"
      @mousedown.prevent.stop
      @pointerdown.stop
      @click.stop
    >
      <template v-for="group in groups" :key="group">
        <div
          class="sticky top-0 bg-surface-base border-b border-outline-gray-1 px-3 py-1 text-[10px] font-semibold uppercase tracking-wide text-ink-gray-4"
        >
          {{ group }}
        </div>
        <button
          v-for="(item, indexInGroup) in groupedItems[group]"
          :key="item.value"
          class="flex w-full items-center gap-2 px-3 py-1.5 text-left text-sm transition-colors"
          :class="
            flatIndex(group, indexInGroup) === selectedIndex
              ? 'bg-surface-gray-2 text-ink-gray-9'
              : 'text-ink-gray-8 hover:bg-surface-gray-1'
          "
          @click="$emit('select', item)"
          @mouseover="$emit('hover', flatIndex(group, indexInGroup))"
        >
          <span class="flex flex-col items-start min-w-0">
            <span class="truncate w-full text-ink-gray-9">{{
              item.label
            }}</span>
            <span
              class="font-mono text-[11px] text-ink-gray-4 truncate w-full"
              >{{ item.value }}</span
            >
          </span>
        </button>
      </template>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { JinjaVar } from "@/composables/useJinjaVariables";

const props = defineProps<{
  active: boolean;
  items: JinjaVar[];
  selectedIndex: number;
  anchorRect: { top: number; left: number; bottom: number } | null;
}>();

defineEmits<{
  select: [item: JinjaVar];
  hover: [index: number];
}>();

const style = computed(() => {
  if (!props.anchorRect) return { display: "none" };

  const GAP = 4;
  const MAX_HEIGHT = 288;
  const MAX_WIDTH = 320;
  const { innerWidth: viewportWidth, innerHeight: viewportHeight } = window;
  const { top, left: anchorLeft, bottom } = props.anchorRect;

  const spaceBelow = viewportHeight - bottom - GAP;
  const spaceAbove = top - GAP;
  const flipUp =
    spaceBelow < Math.min(MAX_HEIGHT, 160) && spaceAbove > spaceBelow;
  const left = Math.min(anchorLeft, viewportWidth - MAX_WIDTH - 8);

  return flipUp
    ? {
        bottom: `${viewportHeight - top + GAP}px`,
        left: `${left}px`,
        maxHeight: `${Math.min(spaceAbove, MAX_HEIGHT)}px`,
      }
    : {
        top: `${bottom + GAP}px`,
        left: `${left}px`,
        maxHeight: `${Math.min(spaceBelow, MAX_HEIGHT)}px`,
      };
});

const groups = computed(() => {
  const seen: string[] = [];
  for (const item of props.items) {
    if (!seen.includes(item.group)) seen.push(item.group);
  }
  return seen;
});

const groupedItems = computed(() => {
  const map: Record<string, JinjaVar[]> = {};
  for (const item of props.items) {
    (map[item.group] ??= []).push(item);
  }
  return map;
});

// Index across all groups in display order, the order selectedIndex counts in.
function flatIndex(group: string, indexInGroup: number): number {
  let offset = 0;
  for (const name of groups.value) {
    if (name === group) return offset + indexInGroup;
    offset += groupedItems.value[name].length;
  }
  return indexInGroup;
}
</script>
