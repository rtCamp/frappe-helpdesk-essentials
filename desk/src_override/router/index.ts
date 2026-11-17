// Overrides helpdesk desk/src/router/index.ts: adds the Frappe Helpdesk Essentials routes
// and a guard that opens them only to users who can read their doctype.
import { useScreenSize } from "@/composables/screen";
import { canViewPersona, personaInterrupt } from "@/persona";
import { useAuthStore } from "@/stores/auth";
import { useHdxPermissions } from "@/stores/hdxPermissions";
import { useUserStore } from "@/stores/user";
import { isCustomerPortal } from "@/utils";
import { createRouter, createWebHistory } from "vue-router";
const { isMobileView } = useScreenSize();

export const LOGIN_PAGE = "/login";

// type the meta fields
declare module "vue-router" {
  interface RouteMeta {
    auth?: boolean;
    agent?: boolean;
    admin?: boolean;
    public?: boolean;
    onSuccessRoute?: string;
    parent?: string;
    /** Doctype the user must be able to read to open the page. */
    requiresDocPerm?: string;
    /** Open only while AI triage is enabled. */
    requiresAI?: boolean;
  }
}

// Pages that render inside the portal chrome; PortalRoot picks the agent or
// customer shell from the session.
const portalRoutes = [
  // Agent Portal Routes
  {
    path: "",
    redirect: "/home",
  },
  {
    path: "/home",
    name: "Home",
    component: () => import("@/pages/home/Home.vue"),
  },

  {
    path: "/tickets",
    name: "TicketsAgent",
    component: () => import("@/pages/ticket/Tickets.vue"),
  },
  {
    path: "/tickets/:ticketId",
    name: "TicketAgent",
    // Explicit imports: Vite does not expand a template-literal import in a file served from src_override.
    component: () =>
      handleMobileView("TicketAgent") === "MobileTicketAgent"
        ? import("@/pages/ticket/MobileTicketAgent.vue")
        : import("@/pages/ticket/TicketAgent.vue"),
    props: true,
  },
  {
    path: "/tickets/new/:templateId?",
    name: "TicketAgentNew",
    component: () => import("@/pages/ticket/TicketNew.vue"),
    props: true,
    meta: {
      onSuccessRoute: "TicketAgent",
      parent: "TicketsAgent",
    },
  },
  {
    path: "/notifications",
    name: "Notifications",
    component: () => import("@/pages/MobileNotifications.vue"),
  },
  {
    path: "/kb",
    name: "AgentKnowledgeBase",
    component: () => import("@/pages/knowledge-base/KnowledgeBaseAgent.vue"),
  },
  {
    path: "/search",
    name: "SearchAgent",
    component: () => import("@/pages/SearchAgent.vue"),
    meta: { auth: true },
  },
  {
    path: "/kb/articles/:articleId",
    name: "Article",
    component: () => import("@/pages/knowledge-base/Article.vue"),
    props: true,
  },
  {
    path: "/articles/new/:id",
    name: "NewArticle",
    component: () => import("@/pages/knowledge-base/NewArticle.vue"),
    props: true,
  },
  {
    path: "/customers",
    name: "CustomerList",
    component: () => import("@/pages/customer/Customers.vue"),
  },
  {
    path: "/customers/:id",
    name: "Customer",
    component: () => import("@/pages/customer/Customer.vue"),
    props: true,
  },
  {
    path: "/contacts",
    name: "ContactList",
    component: () => import("@/pages/contact/Contacts.vue"),
  },
  {
    path: "/contacts/:id",
    name: "Contact",
    component: () => import("@/pages/contact/Contact.vue"),
    props: true,
  },
  {
    path: "/agents",
    name: "AgentList",
    redirect: "/tickets",
  },
  {
    path: "/teams",
    name: "Teams",
    redirect: "/tickets",
  },
  {
    path: "/teams/:teamId",
    name: "Team",
    redirect: "/tickets",
  },
  {
    path: "/dashboard",
    name: "Dashboard",
    component: () => import("@/pages/dashboard/Dashboard.vue"),
  },
  {
    path: "/triggers",
    name: "TriggerList",
    component: () => import("@/pages/trigger/TriggerList.vue"),
    meta: {
      requiresDocPerm: "HDX Trigger",
    },
  },
  {
    path: "/triggers/:triggerId",
    name: "Trigger",
    component: () => import("@/pages/trigger/Trigger.vue"),
    props: true,
    meta: {
      parent: "TriggerList",
      requiresDocPerm: "HDX Trigger",
    },
  },
  {
    path: "/automations",
    name: "Automations",
    component: () => import("@/pages/automation/Automations.vue"),
    meta: {
      requiresDocPerm: "HDX Automation",
    },
  },
  {
    path: "/automations/:automationId",
    name: "Automation",
    component: () => import("@/pages/automation/Automation.vue"),
    props: true,
    meta: {
      parent: "Automations",
      requiresDocPerm: "HDX Automation",
    },
  },
  {
    path: "/macros",
    name: "MacrosPage",
    component: () => import("@/pages/Macros.vue"),
    meta: {
      requiresDocPerm: "HDX Macro",
    },
  },
  {
    path: "/macros/:macroId",
    name: "MacroView",
    component: () => import("@/pages/MacroViewPage.vue"),
    props: true,
    meta: {
      parent: "MacrosPage",
      requiresDocPerm: "HDX Macro",
    },
  },
  {
    path: "/intent",
    name: "IntentList",
    component: () => import("@/pages/ai_triage/IntentList.vue"),
    meta: {
      requiresDocPerm: "HDX Triage Intent",
      requiresAI: true,
    },
  },
  {
    path: "/intent/:intentId",
    name: "IntentDetail",
    component: () => import("@/pages/ai_triage/IntentDetail.vue"),
    props: true,
    meta: {
      parent: "IntentList",
      requiresDocPerm: "HDX Triage Intent",
      requiresAI: true,
    },
  },
  {
    path: "/sub-intent",
    name: "SubIntentList",
    component: () => import("@/pages/ai_triage/SubIntentList.vue"),
    meta: {
      requiresDocPerm: "HDX Triage Sub Intent",
      requiresAI: true,
    },
  },
  {
    path: "/sub-intent/:subIntentId",
    name: "SubIntentDetail",
    component: () => import("@/pages/ai_triage/SubIntentDetail.vue"),
    props: true,
    meta: {
      parent: "SubIntentList",
      requiresDocPerm: "HDX Triage Sub Intent",
      requiresAI: true,
    },
  },
  {
    path: "/sentiment",
    name: "SentimentList",
    component: () => import("@/pages/ai_triage/SentimentList.vue"),
    meta: {
      requiresDocPerm: "HDX Triage Sentiment",
      requiresAI: true,
    },
  },
  {
    path: "/sentiment/:sentimentId",
    name: "SentimentDetail",
    component: () => import("@/pages/ai_triage/SentimentDetail.vue"),
    props: true,
    meta: {
      parent: "SentimentList",
      requiresDocPerm: "HDX Triage Sentiment",
      requiresAI: true,
    },
  },
  {
    path: "/extended-settings",
    name: "HDXSettings",
    component: () => import("@/pages/HDXSettings.vue"),
    meta: {
      requiresDocPerm: "HDX Settings",
    },
  },
  {
    path: "/call-logs",
    name: "CallLogs",
    component: () => import("@/pages/call-logs/CallLogs.vue"),
  },

  // Customer Portal Routes
  {
    path: "/my-tickets",
    name: "TicketsCustomer",
    component: () => import("@/pages/ticket/Tickets.vue"),
    meta: {
      public: true,
      auth: true,
    },
  },
  {
    path: "/my-tickets/:ticketId",
    name: "TicketCustomer",
    component: () => import("@/pages/ticket/TicketCustomer.vue"),
    meta: {
      public: true,
      auth: true,
    },
    props: true,
  },
  {
    path: "/my-tickets/new",
    name: "TicketNew",
    component: () => import("@/pages/ticket/TicketNew.vue"),
    props: true,
    meta: {
      onSuccessRoute: "TicketCustomer",
      parent: "TicketsCustomer",
      public: true,
      auth: true,
    },
  },
  {
    path: "/kb-public",
    name: "CustomerKnowledgeBase",
    component: () => import("@/pages/knowledge-base/KnowledgeBaseCustomer.vue"),
    meta: {
      public: true,
      auth: true,
    },
  },
  {
    path: "/kb-public/:categoryId",
    name: "Articles",
    component: () => import("@/pages/knowledge-base/Articles.vue"),
    props: true,
    meta: {
      public: true,
      auth: true,
    },
  },
  {
    path: "/kb-public/articles/:articleId",
    name: "ArticlePublic",
    component: () => import("@/pages/knowledge-base/Article.vue"),
    props: true,
    meta: {
      public: true,
      auth: true,
    },
  },

  // Additional routes
  {
    path: "/:pathMatch(.*)*",
    name: "Invalid Page",
    component: () => import("@/pages/InvalidPage.vue"),
  },
];

const routes = [
  // Renders bare — no portal chrome.
  {
    path: "/onboarding",
    name: "Persona",
    component: () => import("@/pages/PersonaForm.vue"),
    beforeEnter: () => canViewPersona(useAuthStore()) || { name: "Home" },
  },
  {
    path: "/",
    component: () => import("@/roots/PortalRoot.vue"),
    children: portalRoutes,
  },
];

const handleMobileView = (componentName: string) => {
  return isMobileView.value ? `Mobile${componentName}` : componentName;
};

export const router = createRouter({
  history: createWebHistory("/helpdesk/"),
  routes,
});

router.beforeEach(async (to, _, next) => {
  const authStore = useAuthStore();
  isCustomerPortal.value = to.meta.public || false;
  if (authStore.isLoggedIn) {
    await authStore.init();
  }

  const interrupt = personaInterrupt(to, authStore);
  if (interrupt) return next(interrupt);

  if (!authStore.isLoggedIn) {
    const redirectURL = to.fullPath !== "/" ? to.fullPath : "";

    window.location.href =
      LOGIN_PAGE +
      (redirectURL ? `?redirect-to=/helpdesk${redirectURL}` : "/helpdesk");
  } else if (!to.meta.public && !authStore.hasDeskAccess) {
    next({ name: "TicketsCustomer" });
  } else if (
    to.meta.requiresDocPerm &&
    !(await canOpenHdxPage(to.meta.requiresDocPerm, to.meta.requiresAI))
  ) {
    next({ name: "TicketsAgent" });
  } else if (to.name === "TicketAgent" && !authStore.isAgent) {
    const ticketId = to.params.ticketId;
    next({
      name: "TicketCustomer",
      params: { ticketId },
    });
  } else {
    next();
  }
});

async function canOpenHdxPage(doctype: string, requiresAI = false): Promise<boolean> {
  const hdx = useHdxPermissions();
  await hdx.init();
  // When the permissions failed to load, open the page anyway: the server still checks every request, and
  // a redirect to the ticket list would hide what went wrong.
  if (hdx.loadFailed.value) return true;
  return hdx.canRead(doctype) && (!requiresAI || hdx.perms.ai_enabled);
}

router.afterEach(async (to) => {
  if (to.meta.public) return;
  const { users } = useUserStore();
  if (!users?.fetched) {
    await users.fetch();
  }
});
