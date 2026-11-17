"""Views: which views each user is offered and who manages them."""

import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_essentials.common import names
from frappe_helpdesk_essentials.views import api
from frappe_helpdesk_essentials.views.permissions import has_permission

from .utils import make_team, make_user

VIEW_PREFIX = "_hdx_view_test_"
AGENT = f"{VIEW_PREFIX}agent@example.com"
AGENT2 = f"{VIEW_PREFIX}agent2@example.com"
MANAGER = f"{VIEW_PREFIX}manager@example.com"
WEBSITE_USER = f"{VIEW_PREFIX}customer@example.com"
TEAM = f"{VIEW_PREFIX}team"
OTHER_TEAM = f"{VIEW_PREFIX}other_team"


def new_view(label, **fields):
    return frappe.get_doc(
        {
            "doctype": "HD View",
            "label": f"{VIEW_PREFIX}{label}",
            "dt": "HD Ticket",
            "route_name": "TicketsAgent",
            "type": "list",
            "user": "Administrator",
            "public": 0,
            "pinned": 0,
            "is_default": 0,
            "is_customer_portal": 0,
            "filters": "{}",
            "columns": "[]",
            "rows": "[]",
            names.VIEW_TEAM_RESTRICTED: 0,
            names.VIEW_DISABLED: 0,
            **fields,
        }
    )


def make_view(label, **fields):
    """Insert as Administrator, skipping permission checks."""
    return new_view(label, **fields).insert(ignore_permissions=True)


def team_rows(*teams):
    return [{"team": team} for team in teams]


class ViewsTestCase(IntegrationTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frappe.set_user("Administrator")
        make_user(AGENT, ["Agent"])
        make_user(AGENT2, ["Agent"])
        make_user(MANAGER, ["Agent Manager"])
        make_user(WEBSITE_USER, [], user_type="Website User")
        make_team(TEAM, [AGENT])
        make_team(OTHER_TEAM, [AGENT2])

        cls.public_view = make_view("public", public=1)
        cls.team_view = make_view("team", **{names.VIEW_TEAM_RESTRICTED: 1, names.VIEW_TEAMS: team_rows(TEAM)})
        cls.disabled_view = make_view("disabled", public=1, **{names.VIEW_DISABLED: 1})
        cls.personal_view = make_view("personal", user=AGENT)

    def setUp(self):
        frappe.set_user("Administrator")

    def tearDown(self):
        frappe.set_user("Administrator")


class TestAgentViewList(ViewsTestCase):
    """The view list the agent UI loads (useView.ts): HD View through permission_query, disabled views left out."""

    def views_for(self, user):
        frappe.set_user(user)
        return set(
            frappe.get_list(
                "HD View",
                filters={"dt": "HD Ticket", "is_customer_portal": 0, names.VIEW_DISABLED: 0},
                pluck="name",
            )
        )

    def test_disabled_view_hidden_from_agent(self):
        self.assertNotIn(self.disabled_view.name, self.views_for(AGENT))

    def test_disabled_view_hidden_from_manager(self):
        self.assertNotIn(self.disabled_view.name, self.views_for(MANAGER))

    def test_public_view_visible_to_agent(self):
        self.assertIn(self.public_view.name, self.views_for(AGENT))

    def test_public_view_visible_to_manager(self):
        self.assertIn(self.public_view.name, self.views_for(MANAGER))

    def test_team_view_visible_to_team_member(self):
        self.assertIn(self.team_view.name, self.views_for(AGENT))

    def test_team_view_hidden_from_non_member(self):
        self.assertNotIn(self.team_view.name, self.views_for(AGENT2))

    def test_team_view_visible_to_manager_bypass(self):
        self.assertIn(self.team_view.name, self.views_for(MANAGER))

    def test_team_view_hidden_when_the_team_is_disabled(self):
        frappe.db.set_value("HD Team", TEAM, "disabled", 1)
        self.addCleanup(frappe.db.set_value, "HD Team", TEAM, "disabled", 0)
        self.assertNotIn(self.team_view.name, self.views_for(AGENT))

    def test_personal_view_visible_to_owner(self):
        self.assertIn(self.personal_view.name, self.views_for(AGENT))

    def test_personal_view_hidden_from_other_agent(self):
        self.assertNotIn(self.personal_view.name, self.views_for(AGENT2))

    def test_personal_view_visible_to_manager_bypass(self):
        self.assertIn(self.personal_view.name, self.views_for(MANAGER))


class TestGetAllViews(ViewsTestCase):
    def all_views(self, user="Administrator"):
        frappe.set_user(user)
        return {view["name"]: view for view in api.get_all_views(dt="HD Ticket")}

    def test_includes_disabled_views(self):
        self.assertIn(self.disabled_view.name, self.all_views())

    def test_includes_active_views(self):
        self.assertIn(self.public_view.name, self.all_views())

    def test_includes_default_views(self):
        default = make_view("all_default", public=1)
        frappe.db.set_value("HD View", default.name, "is_default", 1)
        self.assertIn(default.name, self.all_views())

    def test_raises_for_plain_agent(self):
        with self.assertRaises(frappe.PermissionError):
            self.all_views(AGENT)

    def test_manager_can_call(self):
        views = self.all_views(MANAGER)
        self.assertIn(self.team_view.name, views)
        self.assertIn(self.personal_view.name, views)
        self.assertEqual(views[self.team_view.name][names.VIEW_TEAMS], [{"team": TEAM}])


class TestViewPermissions(ViewsTestCase):
    def test_agent_creates_a_personal_view(self):
        frappe.set_user(AGENT)
        view = new_view("agent_personal", user=AGENT).insert()
        self.assertEqual(view.user, AGENT)

    def test_agent_cannot_create_a_public_view(self):
        frappe.set_user(AGENT)
        with self.assertRaises(frappe.PermissionError):
            new_view("agent_public", user=AGENT, public=1).insert()

    def test_agent_cannot_create_a_team_view(self):
        frappe.set_user(AGENT)
        with self.assertRaises(frappe.PermissionError):
            new_view(
                "agent_team", user=AGENT, **{names.VIEW_TEAM_RESTRICTED: 1, names.VIEW_TEAMS: team_rows(TEAM)}
            ).insert()

    def test_agent_cannot_share_their_personal_view(self):
        frappe.set_user(AGENT)
        view = frappe.get_doc("HD View", self.personal_view.name)
        view.public = 1
        with self.assertRaises(frappe.PermissionError):
            view.save()

    def test_agent_edits_their_personal_view(self):
        frappe.set_user(AGENT)
        view = frappe.get_doc("HD View", self.personal_view.name)
        view.pinned = 1
        view.save()
        self.assertEqual(frappe.db.get_value("HD View", view.name, "pinned"), 1)

    def test_agent_cannot_edit_or_delete_a_public_view(self):
        frappe.set_user(AGENT)
        view = frappe.get_doc("HD View", self.public_view.name)
        view.label = f"{VIEW_PREFIX}renamed"
        with self.assertRaises(frappe.PermissionError):
            view.save()
        with self.assertRaises(frappe.PermissionError):
            frappe.delete_doc("HD View", self.public_view.name)

    def test_agent_cannot_edit_their_team_view(self):
        frappe.set_user(AGENT)
        view = frappe.get_doc("HD View", self.team_view.name)
        view.label = f"{VIEW_PREFIX}renamed"
        with self.assertRaises(frappe.PermissionError):
            view.save()

    def test_read_follows_scope_and_membership(self):
        self.assertTrue(has_permission(self.team_view, "read", AGENT))
        self.assertFalse(has_permission(self.team_view, "read", AGENT2))
        self.assertTrue(has_permission(self.personal_view, "read", AGENT))
        self.assertFalse(has_permission(self.personal_view, "read", AGENT2))
        self.assertTrue(has_permission(self.public_view, "read", AGENT2))
        self.assertTrue(has_permission(self.public_view, "select", AGENT2))
        self.assertFalse(has_permission(self.personal_view, "select", AGENT2))

    def test_manager_creates_and_edits_shared_views(self):
        frappe.set_user(MANAGER)
        view = new_view(
            "manager_team",
            user=MANAGER,
            **{names.VIEW_TEAM_RESTRICTED: 1, names.VIEW_TEAMS: team_rows(OTHER_TEAM)},
        ).insert()
        self.assertEqual([row.team for row in frappe.get_doc("HD View", view.name).hdx_teams], [OTHER_TEAM])

        view.public, view.hdx_team_restricted, view.hdx_teams = 1, 0, []
        view.save()
        stored = frappe.get_doc("HD View", view.name)
        self.assertEqual((stored.public, stored.hdx_team_restricted, stored.hdx_teams), (1, 0, []))

        # A manager may edit another agent's private view, and it stays that agent's.
        other = make_view("managed_private", user=AGENT)
        other = frappe.get_doc("HD View", other.name)
        other.icon = "star"
        other.save()
        self.assertEqual(frappe.db.get_value("HD View", other.name, ["icon", "user"]), ("star", AGENT))

    def test_team_view_needs_a_team(self):
        with self.assertRaises(frappe.ValidationError):
            make_view("no_team", **{names.VIEW_TEAM_RESTRICTED: 1})

    def test_view_is_not_public_and_team_restricted_at_once(self):
        with self.assertRaises(frappe.ValidationError):
            make_view("both", public=1, **{names.VIEW_TEAM_RESTRICTED: 1, names.VIEW_TEAMS: team_rows(TEAM)})

    def test_list_shows_each_agent_only_their_views(self):
        test_views = {"label": ["like", f"{VIEW_PREFIX}%"]}

        frappe.set_user(AGENT2)
        visible = set(frappe.get_list("HD View", filters=test_views, pluck="name"))
        self.assertIn(self.public_view.name, visible)
        self.assertNotIn(self.team_view.name, visible)
        self.assertNotIn(self.personal_view.name, visible)

        frappe.set_user(AGENT)
        visible = set(frappe.get_list("HD View", filters=test_views, pluck="name"))
        self.assertTrue({self.public_view.name, self.team_view.name, self.personal_view.name} <= visible)

    def test_stock_rules_apply_to_customers_and_portal_views(self):
        portal_view = make_view("portal", user=WEBSITE_USER, is_customer_portal=1)
        self.assertTrue(has_permission(portal_view, "write", WEBSITE_USER))
        self.assertTrue(has_permission(portal_view, "write", AGENT2))


class TestViewTakeover(ViewsTestCase):
    """Write access is judged on the view as saved, so a write cannot grant itself access by changing it."""

    def attempt(self, actor, view, **changes):
        doc = frappe.get_doc("HD View", view.name)
        doc.update(changes)
        frappe.set_user(actor)
        with self.assertRaises(frappe.PermissionError):
            doc.save()
        frappe.set_user("Administrator")
        self.assertEqual(
            {key: frappe.db.get_value("HD View", view.name, key) for key in changes if key != names.VIEW_TEAMS},
            {key: view.get(key) for key in changes if key != names.VIEW_TEAMS},
        )

    def test_another_agents_personal_view(self):
        view = make_view("theirs", user=AGENT)
        self.attempt(AGENT2, view, user=AGENT2, label=f"{VIEW_PREFIX}mine now")

    def test_a_global_view_made_personal(self):
        view = make_view("global", public=1)
        self.attempt(AGENT, view, public=0, user=AGENT)

    def test_another_teams_view_made_personal(self):
        view = make_view("team only", **{names.VIEW_TEAM_RESTRICTED: 1, names.VIEW_TEAMS: team_rows(TEAM)})
        self.attempt(AGENT2, view, **{names.VIEW_TEAM_RESTRICTED: 0, "user": AGENT2})

    def test_a_global_view_moved_to_the_portal(self):
        view = make_view("global portal", public=1)
        self.attempt(AGENT, view, is_customer_portal=1, label=f"{VIEW_PREFIX}renamed")

    def test_an_agent_still_edits_their_own_view(self):
        view = make_view("own", user=AGENT)
        doc = frappe.get_doc("HD View", view.name)
        doc.label = f"{VIEW_PREFIX}own renamed"
        frappe.set_user(AGENT)
        doc.save()
        frappe.set_user("Administrator")
        self.assertEqual(frappe.db.get_value("HD View", view.name, "label"), f"{VIEW_PREFIX}own renamed")
