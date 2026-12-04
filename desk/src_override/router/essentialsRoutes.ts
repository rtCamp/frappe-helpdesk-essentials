// New file (no stock equivalent): the Frappe Helpdesk Essentials agent pages. Each opens only to users who can
// read its doctype (and, for AI triage, while AI triage is enabled); others are sent to the ticket list.
import { useHdxPermissions } from "@/stores/hdxPermissions";
import type { NavigationGuard, RouteRecordRaw } from "vue-router";

function canRead(doctype: string, requiresAI = false): NavigationGuard {
  return async () => {
    const hdx = useHdxPermissions();
    await hdx.init();
    // When the permissions failed to load, open the page anyway: the server still checks every request, and
    // a redirect to the ticket list would hide what went wrong.
    if (hdx.loadFailed.value) return true;
    if (hdx.canRead(doctype) && (!requiresAI || hdx.perms.ai_enabled))
      return true;
    return { name: "TicketsAgent" };
  };
}

const canReadTrigger = canRead("HDX Trigger");
const canReadAutomation = canRead("HDX Automation");
const canReadMacro = canRead("HDX Macro");
const canReadIntent = canRead("HDX Triage Intent", true);
const canReadSubIntent = canRead("HDX Triage Sub Intent", true);
const canReadSentiment = canRead("HDX Triage Sentiment", true);

export const essentialsRoutes: RouteRecordRaw[] = [
  {
    path: "/triggers",
    name: "TriggerList",
    component: () => import("@/pages/trigger/TriggerList.vue"),
    beforeEnter: canReadTrigger,
  },
  {
    path: "/triggers/:triggerId",
    name: "Trigger",
    component: () => import("@/components/rules/RulePage.vue"),
    props: (route) => ({ kind: "trigger", docname: route.params.triggerId }),
    meta: { parent: "TriggerList" },
    beforeEnter: canReadTrigger,
  },
  {
    path: "/automations",
    name: "Automations",
    component: () => import("@/pages/automation/Automations.vue"),
    beforeEnter: canReadAutomation,
  },
  {
    path: "/automations/:automationId",
    name: "Automation",
    component: () => import("@/components/rules/RulePage.vue"),
    props: (route) => ({
      kind: "automation",
      docname: route.params.automationId,
    }),
    meta: { parent: "Automations" },
    beforeEnter: canReadAutomation,
  },
  {
    path: "/macros",
    name: "MacrosPage",
    component: () => import("@/components/Settings/Macros/MacrosList.vue"),
    beforeEnter: canReadMacro,
  },
  {
    path: "/macros/:macroId",
    name: "MacroView",
    component: () => import("@/components/Settings/Macros/MacroView.vue"),
    props: true,
    meta: { parent: "MacrosPage" },
    beforeEnter: canReadMacro,
  },
  {
    path: "/intent",
    name: "IntentList",
    component: () => import("@/components/form-view/TriageDocList.vue"),
    props: { doctype: "HDX Triage Intent" },
    beforeEnter: canReadIntent,
  },
  {
    path: "/intent/:intentId",
    name: "IntentDetail",
    component: () => import("@/components/form-view/TriageDocPage.vue"),
    props: (route) => ({
      doctype: "HDX Triage Intent",
      docname: route.params.intentId,
    }),
    meta: { parent: "IntentList" },
    beforeEnter: canReadIntent,
  },
  {
    path: "/sub-intent",
    name: "SubIntentList",
    component: () => import("@/components/form-view/TriageDocList.vue"),
    props: { doctype: "HDX Triage Sub Intent" },
    beforeEnter: canReadSubIntent,
  },
  {
    path: "/sub-intent/:subIntentId",
    name: "SubIntentDetail",
    component: () => import("@/components/form-view/TriageDocPage.vue"),
    props: (route) => ({
      doctype: "HDX Triage Sub Intent",
      docname: route.params.subIntentId,
    }),
    meta: { parent: "SubIntentList" },
    beforeEnter: canReadSubIntent,
  },
  {
    path: "/sentiment",
    name: "SentimentList",
    component: () => import("@/components/form-view/TriageDocList.vue"),
    props: { doctype: "HDX Triage Sentiment" },
    beforeEnter: canReadSentiment,
  },
  {
    path: "/sentiment/:sentimentId",
    name: "SentimentDetail",
    component: () => import("@/components/form-view/TriageDocPage.vue"),
    props: (route) => ({
      doctype: "HDX Triage Sentiment",
      docname: route.params.sentimentId,
    }),
    meta: { parent: "SentimentList" },
    beforeEnter: canReadSentiment,
  },
  {
    path: "/extended-settings",
    name: "HDXSettings",
    component: () => import("@/pages/HDXSettings.vue"),
    beforeEnter: canRead("HDX Settings"),
  },
];
