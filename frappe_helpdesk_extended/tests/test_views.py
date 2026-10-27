"""Views: which views each user is offered and who manages them."""

import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.views import api
from frappe_helpdesk_extended.views.permissions import has_permission

from .utils import as_user, make_team, make_user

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


class TestGetUserViews(ViewsTestCase):
    def views_for(self, user):
        frappe.set_user(user)
        return {view["name"]: view for view in api.get_user_views(dt="HD Ticket")}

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

    def test_team_rows_are_attached(self):
        views = self.views_for(AGENT)
        self.assertEqual(views[self.team_view.name][names.VIEW_TEAMS], [{"team": TEAM}])
        self.assertEqual(views[self.public_view.name][names.VIEW_TEAMS], [])

    def test_ordering_is_default_first_then_modified(self):
        regular = make_view("order_regular", public=1)
        frappe.db.set_value("HD View", regular.name, "modified", "2020-01-01 00:00:00")
        default = make_view("order_default", public=1)
        frappe.db.set_value("HD View", default.name, "is_default", 1)

        ordered = list(self.views_for(AGENT))
        self.assertLess(ordered.index(default.name), ordered.index(regular.name))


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

    def test_manager_creates_and_edits_shared_views(self):
        frappe.set_user(MANAGER)
        view = new_view(
            "manager_team",
            user=MANAGER,
            **{names.VIEW_TEAM_RESTRICTED: 1, names.VIEW_TEAMS: team_rows(OTHER_TEAM)},
        ).insert()
        view.public, view.hdx_team_restricted, view.hdx_teams = 1, 0, []
        view.save()
        frappe.get_doc("HD View", self.personal_view.name).save()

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


class TestViewCounts(IntegrationTestCase):
    """get_view_counts never reports a count wider than the filters allow."""

    def test_malformed_filters_return_no_count(self):
        result = api.get_view_counts(view="__all__", view_filters='{"__all__": {"0": ["like", "%x%"]}}')
        self.assertNotIn("__all__", result)

    def test_malformed_filters_do_not_fall_back_to_unfiltered(self):
        result = api.get_view_counts(view="__all__", view_filters='{"__all__": {"0": ["status", "Open"]}}')
        self.assertEqual(result, {})

    def test_scoped_filter_still_scopes(self):
        view_filters = frappe.as_json({"__all__": {"subject": ["like", f"%{VIEW_PREFIX}no_such_subject%"]}})
        self.assertEqual(api.get_view_counts(view="__all__", view_filters=view_filters)["__all__"], 0)

    def test_assigned_on_filter_is_translated_not_rejected(self):
        view_filters = '{"__all__": {"__assigned_on": ["timespan", "last 7 days"]}}'
        filtered = api.get_view_counts(view="__all__", view_filters=view_filters)["__all__"]
        unfiltered = api.get_view_counts(view="__all__")["__all__"]
        self.assertLessEqual(filtered, unfiltered)

    def test_filter_field_names_shapes(self):
        self.assertEqual(api._filter_field_names({"status": "Open"}), ["status"])
        self.assertEqual(api._filter_field_names([["subject", "like", "%x%"]]), ["subject"])
        self.assertEqual(api._filter_field_names([["HD Ticket", "subject", "like", "%x%"]]), ["subject"])
        self.assertIsNone(api._filter_field_names([["subject"]]))
        self.assertIsNone(api._filter_field_names("nonsense"))

    def test_tag_and_assignee_filters_still_apply(self):
        for view_filters in (
            {"__all__": {"_user_tags": ["like", f"%{VIEW_PREFIX}no_tag%"]}},
            {"__all__": {"_assign": ["like", f"%{VIEW_PREFIX}no_user%"]}},
        ):
            with self.subTest(view_filters=view_filters):
                counts = api.get_view_counts(view="__all__", view_filters=frappe.as_json(view_filters))
                self.assertEqual(counts["__all__"], 0)

    def test_view_hidden_from_the_user_is_not_counted(self):
        make_user(AGENT2, ["Agent"])
        hidden = make_view("hidden_personal", user="Administrator")
        with as_user(AGENT2):
            self.assertEqual(api.get_view_counts(view=hidden.name), {})
