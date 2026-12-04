// Based on helpdesk desk/vite.config.js. Adds helpdeskStudioPlugin and srcOverridePlugin, an @helpdesk/shared
// alias to Helpdesk's shared/src, and this app's output paths; leaves out localFrappeUIAliases.
import frameworkUI from "@framework/ui/vite";
import vue from "@vitejs/plugin-vue";
import vueJsx from "@vitejs/plugin-vue-jsx";
import fs from "fs";
import path from "path";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";
import {
  getLocalFrappeUIDevConfig,
  importFrappeUIPlugin,
} from "./vite-helpers";

// Case-sensitive existence check: on macOS "filter.vue" would otherwise match
// "Filter.vue".
function fileExistsExact(filePath) {
  if (!fs.existsSync(filePath)) return false;
  try {
    return fs
      .readdirSync(path.dirname(filePath))
      .includes(path.basename(filePath));
  } catch {
    return false;
  }
}

// Vite's default resolve.extensions order. ".vue" is left out so that
// "view-controls/filter" resolves to filter/index.ts, not the filter.vue beside it.
const EXTENSIONS = [".mjs", ".js", ".mts", ".ts", ".jsx", ".tsx", ".json"];

function resolveWithExtensions(filePath) {
  if (fileExistsExact(filePath) && fs.statSync(filePath).isFile())
    return filePath;
  for (const ext of EXTENSIONS) {
    if (fileExistsExact(filePath + ext)) return filePath + ext;
  }
  for (const ext of EXTENSIONS) {
    const indexPath = path.join(filePath, `index${ext}`);
    if (fileExistsExact(indexPath)) return indexPath;
  }
  return null;
}

// Resolves an import of a desk/src file to its desk/src_override counterpart
// when one exists. custom-build.js already copies the overrides into desk/src;
// this lets the dev server pick up override edits without re-running it.
// Stock's "@" alias stays because Vite expands dynamic imports such as
// `@/pages/ticket/${name}.vue` through it, so the plugin only swaps paths that
// were already resolved under desk/src.
function srcOverridePlugin() {
  const overrideDir = path.resolve(__dirname, "src_override");
  const srcDir = path.resolve(__dirname, "src");
  const inside = (dir, file) => file.startsWith(dir + path.sep);

  return {
    name: "src-override",
    enforce: "pre",
    resolveId(id, importer) {
      if (id.includes("?") || id.includes("\0")) return;

      // The path under desk/src this import points at.
      let target;
      if (id.startsWith("/src/"))
        target = path.join(srcDir, id.slice("/src/".length));
      else if (inside(srcDir, id)) target = id; // "@/..." after the alias
      else if (importer && (id.startsWith("./") || id.startsWith("../"))) {
        target = path.resolve(path.dirname(importer), id);
        if (inside(overrideDir, target))
          target = path.join(srcDir, path.relative(overrideDir, target));
      }
      if (!target || !inside(srcDir, target)) return;

      const override = resolveWithExtensions(
        path.join(overrideDir, path.relative(srcDir, target))
      );
      if (override) return override;
      // An override importing a stock sibling resolves to the desk/src copy.
      if (importer && inside(overrideDir, importer))
        return resolveWithExtensions(target) || undefined;
    },
  };
}

// Stock desk files import Helpdesk's studio/ components by a relative path ("../../../../studio/..."), which from
// this app's desk/src points into this app instead of Helpdesk; send those imports to Helpdesk's studio/.
function helpdeskStudioPlugin() {
  const ownStudio = path.resolve(__dirname, "../studio");
  const helpdeskStudio = path.resolve(__dirname, "../../helpdesk/studio");

  return {
    name: "helpdesk-studio",
    enforce: "pre",
    resolveId(id, importer) {
      if (!importer || !(id.startsWith("./") || id.startsWith("../"))) return;
      const target = path.resolve(path.dirname(importer), id);
      if (!target.startsWith(ownStudio + path.sep)) return;
      return path.join(helpdeskStudio, path.relative(ownStudio, target));
    },
  };
}

export default defineConfig(async ({ mode }) => {
  const { useLocalFrappeUI } = getLocalFrappeUIDevConfig({
    mode,
    rootDir: __dirname,
  });

  const frappeui = await importFrappeUIPlugin({ useLocalFrappeUI });
  const config = {
    plugins: [
      helpdeskStudioPlugin(),
      srcOverridePlugin(),
      frappeui({
        frappeProxy: true,
        lucideIcons: true,
        jinjaBootData: true,
        buildConfig: {
          outDir: `../frappe_helpdesk_essentials/public/desk`,
          emptyOutDir: true,
          indexHtmlPath:
            "../frappe_helpdesk_essentials/www/helpdesk/index.html",
        },
        frappeTypes: {
          input: {
            helpdesk: [
              "hd_ticket_status",
              "hd_ticket",
              "hd_service_holiday_list",
              "hd_service_level_agreement",
              "hd_agent",
              "hd_team",
              "hd_customer",
            ],
            frappe: ["assignment_rule", "contact"],
          },
        },
      }),
      frameworkUI(),

      vue(),
      vueJsx(),
      VitePWA({
        registerType: "autoUpdate",
        devOptions: {
          enabled: true,
        },
        workbox: {
          cleanupOutdatedCaches: true,
          maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
        },
        manifest: {
          display: "standalone",
          name: "Frappe Helpdesk",
          short_name: "Helpdesk",
          start_url: "/helpdesk",
          description:
            "Modern, Streamlined, Free and Open Source Customer Service Software",
          icons: [
            {
              src: "/assets/helpdesk/desk/manifest/manifest-icon-192.maskable.png",
              sizes: "192x192",
              type: "image/png",
              purpose: "any",
            },
            {
              src: "/assets/helpdesk/desk/manifest/manifest-icon-192.maskable.png",
              sizes: "192x192",
              type: "image/png",
              purpose: "maskable",
            },
            {
              src: "/assets/helpdesk/desk/manifest/manifest-icon-512.maskable.png",
              sizes: "512x512",
              type: "image/png",
              purpose: "any",
            },
            {
              src: "/assets/helpdesk/desk/manifest/manifest-icon-512.maskable.png",
              sizes: "512x512",
              type: "image/png",
              purpose: "maskable",
            },
          ],
        },
      }),
    ],
    server: {
      allowedHosts: true,
      fs: {
        // ".." = apps/frappe_helpdesk_essentials; "../.." = apps/, so the linked @framework/ui
        // (apps/frappe/ui) can be served from source in dev.
        allow: ["..", "../.."],
      },
    },
    resolve: {
      alias: {
        "@": path.resolve(__dirname, "src"),
        "tailwind.config.js": path.resolve(__dirname, "tailwind.config.js"),
        // Helpdesk links its shared/ package from its own root node_modules, which this app's desk/ cannot
        // see; point at the source in the Helpdesk checkout.
        "@helpdesk/shared": path.resolve(
          __dirname,
          "../../helpdesk/shared/src"
        ),
        // @framework/ui imports the `frappe-ui/editor-style.css` subpath, which
        // frappe-ui does not export (its editor entrypoint pulls in its own
        // stylesheet). Point it at the stylesheet file.
        "frappe-ui/editor-style.css": path.resolve(
          __dirname,
          "node_modules/frappe-ui/src/molecules/editor/style.css"
        ),
      },
      // frappe-ui is served from source (excluded from optimizeDeps) and the
      // submodule ships its own node_modules with older tiptap/ProseMirror.
      // Force a single copy of each so the editor doesn't load two
      // prosemirror-state instances (RangeError: different instances of a keyed plugin).
      dedupe: [
        // @framework/ui imports from vue/frappe-ui; force a single instance of
        // each so its Combobox shares helpdesk's frappe-ui, not a second copy.
        // vue-router and dompurify are peers of @framework/ui, so they have
        // to come from helpdesk's copies
        "vue",
        "vue-router",
        "frappe-ui",
        // studio's NewTicketForm imports it from outside desk/
        "@framework/ui",
        "dompurify",
        "reka-ui",
        "@tiptap/core",
        "@tiptap/pm",
        // shared/ imports these from outside desk/
        "@tiptap/extension-table",
        "@tiptap/extension-text-align",
        "@tiptap/extension-text-style",
        "@tiptap/starter-kit",
        "prosemirror-state",
        "prosemirror-model",
        "prosemirror-transform",
        "prosemirror-view",
        "prosemirror-keymap",
        "prosemirror-commands",
        "prosemirror-history",
        "prosemirror-gapcursor",
        "prosemirror-tables",
        // shared/ imports it from outside desk/
        "vuedraggable",
      ],
    },
    optimizeDeps: {
      include: [
        "tailwind.config.js",
        "prosemirror-state",
        "prosemirror-view",
        "prosemirror-gapcursor",
        "prosemirror-tables",
        "lowlight",
        "interactjs",
      ],
      exclude: ["frappe-ui", "@framework/ui", "@helpdesk/shared"],
    },
  };
  return config;
});
