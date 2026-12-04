// New file (no stock equivalent): the Automation and AI Triage sections of the agent sidebar. Each item shows
// only to users who can read its doctype; AI Triage only while AI triage is enabled.
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { __ } from "@/translation";
import { computed } from "vue";
import LucideBrain from "~icons/lucide/brain";
import LucideGitBranch from "~icons/lucide/git-branch";
import LucideRotateCw from "~icons/lucide/rotate-cw";
import LucideRoute from "~icons/lucide/route";
import LucideSettings from "~icons/lucide/settings";
import LucideSmile from "~icons/lucide/smile";
import LucideZap from "~icons/lucide/zap";

const automationOptions = [
  {
    label: __("Triggers"),
    icon: LucideRoute,
    to: "TriggerList",
    doctype: "HDX Trigger",
  },
  {
    label: __("Automations"),
    icon: LucideRotateCw,
    to: "Automations",
    doctype: "HDX Automation",
  },
  {
    label: __("Macros"),
    icon: LucideZap,
    to: "MacrosPage",
    doctype: "HDX Macro",
  },
  {
    label: __("Extended Settings"),
    icon: LucideSettings,
    to: "HDXSettings",
    doctype: "HDX Settings",
  },
];

const triageOptions = [
  {
    label: __("Intent"),
    icon: LucideBrain,
    to: "IntentList",
    doctype: "HDX Triage Intent",
  },
  {
    label: __("Sub-intent"),
    icon: LucideGitBranch,
    to: "SubIntentList",
    doctype: "HDX Triage Sub Intent",
  },
  {
    label: __("Sentiment"),
    icon: LucideSmile,
    to: "SentimentList",
    doctype: "HDX Triage Sentiment",
  },
];

export function useEssentialsSidebar() {
  const hdx = useHdxPermissions();
  hdx.init();

  return computed(() =>
    [
      { label: __("Automation"), options: automationOptions },
      {
        label: __("AI Triage"),
        options: hdx.perms.ai_enabled ? triageOptions : [],
      },
    ]
      .map((section) => ({
        ...section,
        options: section.options.filter((option) =>
          hdx.canRead(option.doctype)
        ),
      }))
      .filter((section) => section.options.length)
  );
}
