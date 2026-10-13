// Overrides helpdesk desk/src/components/layouts/layoutSettings.ts: adds the Helpdesk Extended sidebar options (Automation and AI Triage sections).
import { ref } from "vue";
import LucideBookOpen from "~icons/lucide/book-open";
import LucideUsers from "~icons/lucide/users";
import LucideTicket from "~icons/lucide/ticket";
import LucideLayoutDashboard from "~icons/lucide/layout-dashboard";
import { OrganizationsIcon } from "../icons";
import PhoneIcon from "../icons/PhoneIcon.vue";
import LucideHome from "~icons/lucide/home";
import { __ } from "@/translation";
import LucideRoute from "~icons/lucide/route";
import LucideRotateCw from "~icons/lucide/rotate-cw";
import LucideZap from "~icons/lucide/zap";
import LucideSettings from "~icons/lucide/settings";
import LucideBrain from "~icons/lucide/brain";
import LucideGitBranch from "~icons/lucide/git-branch";
import LucideSmile from "~icons/lucide/smile";

/**
 * Shared rather than local to Sidebar.vue: the command palette opens it too, and
 * the palette is the discovery surface for the shortcut system.
 */
export const showShortcutsModal = ref(false);

export const agentPortalSidebarOptions = [
  {
    label: __("Home"),
    icon: LucideHome,
    to: "Home",
  },
  {
    label: __("Dashboard"),
    icon: LucideLayoutDashboard,
    to: "Dashboard"
  },
  {
    label: __("Tickets"),
    icon: LucideTicket,
    to: "TicketsAgent",
  },
  {
    label: __("Knowledge Base"),
    icon: LucideBookOpen,
    to: "AgentKnowledgeBase",
  },
  {
    label: __("Customers"),
    icon: OrganizationsIcon,
    to: "CustomerList",
  },
  {
    label: __("Contacts"),
    icon: LucideUsers,
    to: "ContactList",
  },
  {
    label: __("Call Logs"),
    icon: PhoneIcon,
    to: "CallLogs",
  },
];

export const customerPortalSidebarOptions = [
  {
    label: __("Tickets"),
    icon: LucideTicket,
    to: "TicketsCustomer",
  },
  {
    label: __("Knowledge Base"),
    icon: LucideBookOpen,
    to: "CustomerKnowledgeBase",
  },
];

// Helpdesk Extended: the sidebar's Automation section. Each item shows only to users who may read its doctype.
export const hdxSidebarOptions = [
  { label: __("Triggers"), icon: LucideRoute, to: "TriggerList", doctype: "HDX Trigger" },
  { label: __("Automations"), icon: LucideRotateCw, to: "Automations", doctype: "HDX Automation" },
  { label: __("Macros"), icon: LucideZap, to: "MacrosPage", doctype: "HDX Macro" },
  { label: __("Extended Settings"), icon: LucideSettings, to: "HDXSettings", doctype: "HDX Settings" },
];

// Helpdesk Extended: the sidebar's AI Triage section, shown while AI triage is on.
export const hdxTriageOptions = [
  { label: __("Intent"), icon: LucideBrain, to: "IntentList", doctype: "HDX Triage Intent" },
  { label: __("Sub Intent"), icon: LucideGitBranch, to: "SubIntentList", doctype: "HDX Triage Sub Intent" },
  { label: __("Sentiment"), icon: LucideSmile, to: "SentimentList", doctype: "HDX Triage Sentiment" },
];
