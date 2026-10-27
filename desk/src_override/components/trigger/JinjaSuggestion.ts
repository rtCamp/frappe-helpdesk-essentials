// New file (no stock equivalent): TipTap extension that suggests Jinja
// variables after {{ in rule and macro message editors.
import { Extension, type Editor } from "@tiptap/core";
import { reactive } from "vue";
import type { JinjaVar } from "@/composables/useJinjaVariables";

export interface JinjaSuggestionState {
  active: boolean;
  items: JinjaVar[];
  selectedIndex: number;
  cursorRect: { top: number; left: number; bottom: number } | null;
}

const LOOK_BEHIND = 500;
const OPEN_BRACE_RE = /\{\{([^}]*)$/;

export function createJinjaSuggestion(filterFn: (query: string) => JinjaVar[]) {
  const state = reactive<JinjaSuggestionState>({
    active: false,
    items: [],
    selectedIndex: 0,
    cursorRect: null,
  });

  let activeEditor: Editor | null = null;

  function doInsert(editor: Editor, item: JinjaVar) {
    const { from } = editor.state.selection;
    const text = editor.state.doc.textBetween(
      Math.max(0, from - LOOK_BEHIND),
      from,
      ""
    );
    const match = OPEN_BRACE_RE.exec(text);
    if (!match) return;
    editor
      .chain()
      .focus()
      .deleteRange({ from: from - match[0].length, to: from })
      .insertContent(`{{ ${item.value} }}`)
      .run();
    state.active = false;
  }

  function insertVariable(item: JinjaVar) {
    if (activeEditor) doInsert(activeEditor, item);
  }

  function syncState(editor: Editor) {
    const { from } = editor.state.selection;
    const text = editor.state.doc.textBetween(
      Math.max(0, from - LOOK_BEHIND),
      from,
      ""
    );
    const match = OPEN_BRACE_RE.exec(text);
    if (!match) {
      state.active = false;
      return;
    }
    const items = filterFn(match[1].trimStart());
    state.items = items;
    if (state.selectedIndex >= items.length) state.selectedIndex = 0;
    try {
      const coords = editor.view.coordsAtPos(from);
      state.cursorRect = {
        top: coords.top,
        left: coords.left,
        bottom: coords.bottom,
      };
    } catch {
      state.cursorRect = null;
    }
    state.active = items.length > 0;
  }

  const extension = Extension.create({
    name: "jinjaSuggestion",

    onFocus() {
      activeEditor = (this as unknown as { editor: Editor }).editor;
    },
    onUpdate() {
      syncState((this as unknown as { editor: Editor }).editor);
    },
    onSelectionUpdate() {
      syncState((this as unknown as { editor: Editor }).editor);
    },

    addKeyboardShortcuts() {
      return {
        ArrowDown: () => {
          if (!state.active || !state.items.length) return false;
          state.selectedIndex = (state.selectedIndex + 1) % state.items.length;
          return true;
        },
        ArrowUp: () => {
          if (!state.active || !state.items.length) return false;
          state.selectedIndex =
            (state.selectedIndex + state.items.length - 1) % state.items.length;
          return true;
        },
        Enter: () => {
          if (!state.active) return false;
          const item = state.items[state.selectedIndex];
          if (!item) return false;
          doInsert((this as unknown as { editor: Editor }).editor, item);
          return true;
        },
        Escape: () => {
          if (!state.active) return false;
          state.active = false;
          return true;
        },
      };
    },
  });

  return { extension, state, insertVariable };
}
