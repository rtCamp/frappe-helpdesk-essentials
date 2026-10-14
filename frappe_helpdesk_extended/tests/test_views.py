"""Views: which views each user is offered, who manages them, and the view filter registry."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from frappe_helpdesk_extended.common import names
from frappe_helpdesk_extended.views import api, overrides
from frappe_helpdesk_extended.views.permissions import has_permission

PREFIX = "_hdx_view_test_"
AGENT = f"{PREFIX}agent@example.com"
AGENT2 = f"{PREFIX}agent2@example.com"
MANAGER = f"{PREFIX}manager@example.com"
WEBSITE_USER = f"{PREFIX}customer@example.com"
TEAM = f"{PREFIX}team"
OTHER_TEAM = f"{PREFIX}other_team"


def make_user(email, roles, user_type="System User"):
    if not frappe.db.exists("User", email):
        frappe.get_doc(
            {
                "doctype": "User",
                "email": email,
                "first_name": email.split("@")[0],
                "send_welcome_email": 0,
                "user_type": user_type,
            }
        ).insert(ignore_permissions=True)
    user = frappe.get_doc("User", email)
    user.add_roles(*[role for role in roles if role not in frappe.get_roles(email)])
    return user


def make_team(team_name, members):
    if frappe.db.exists("HD Team", team_name):
        frappe.delete_doc("HD Team", team_name, force=True, ignore_permissions=True)
    return frappe.get_doc(
        {"doctype": "HD Team", "team_name": team_name, "users": [{"user": m} for m in members]}
    ).insert(ignore_permissions=True)


def view_doc(label, **fields):
    doc = {
        "doctype": "HD View",
        "label": f"{PREFIX}{label}",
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
    }
    doc.update(fields)
    return frappe.get_doc(doc)


def make_view(label, **fields):
    """Insert as Administrator, skipping permission checks."""
    return view_doc(label, **fields).insert(ignore_permissions=True)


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
        view = self.views_for(AGENT)[self.team_view.name]
        self.assertEqual(view[names.VIEW_TEAMS], [{"team": TEAM}])
        self.assertEqual(self.views_for(AGENT)[self.public_view.name][names.VIEW_TEAMS], [])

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
        view = view_doc("agent_personal", user=AGENT).insert()
        self.assertEqual(view.user, AGENT)

    def test_agent_cannot_create_a_public_view(self):
        frappe.set_user(AGENT)
        with self.assertRaises(frappe.PermissionError):
            view_doc("agent_public", user=AGENT, public=1).insert()

    def test_agent_cannot_create_a_team_view(self):
        frappe.set_user(AGENT)
        with self.assertRaises(frappe.PermissionError):
            view_doc(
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
        view.label = f"{PREFIX}renamed"
        with self.assertRaises(frappe.PermissionError):
            view.save()
        with self.assertRaises(frappe.PermissionError):
            frappe.delete_doc("HD View", self.public_view.name)

    def test_agent_cannot_edit_their_team_view(self):
        frappe.set_user(AGENT)
        view = frappe.get_doc("HD View", self.team_view.name)
        view.label = f"{PREFIX}renamed"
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
        view = view_doc(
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
        frappe.set_user(AGENT2)
        visible = set(frappe.get_list("HD View", filters={"label": ["like", f"{PREFIX}%"]}, pluck="name"))
        self.assertIn(self.public_view.name, visible)
        self.assertNotIn(self.team_view.name, visible)
        self.assertNotIn(self.personal_view.name, visible)

        frappe.set_user(AGENT)
        visible = set(frappe.get_list("HD View", filters={"label": ["like", f"{PREFIX}%"]}, pluck="name"))
        self.assertTrue({self.public_view.name, self.team_view.name, self.personal_view.name} <= visible)

    def test_stock_rules_apply_to_customers_and_portal_views(self):
        portal_view = make_view("portal", user=WEBSITE_USER, is_customer_portal=1)
        self.assertTrue(has_permission(portal_view, "write", WEBSITE_USER))
        self.assertTrue(has_permission(portal_view, "write", AGENT2))


# Filter registry: a test resolver over ToDo, so a view key matches tickets with an open assignment.
TODO_KEY = "_hdx_test_todo_status"


def todo_resolver(doctype):
    if doctype != "HD Ticket":
        return []
    return [{"keys": {TODO_KEY: "status"}, "source_doctype": "ToDo", "link_field": "reference_name"}]


def fake_registry(hook, *args, **kwargs):
    """Stands in for common.registry._call_hooks with the test resolver registered."""
    return {
        "hdx_view_filter_resolvers": todo_resolver,
        "hdx_view_filterable_fields": todo_filterable_field,
    }[hook](*args, **kwargs)


REGISTERED = "frappe_helpdesk_extended.common.registry._call_hooks"


def todo_filterable_field(doctype, show_customer_portal_fields=False):
    return [{"fieldname": TODO_KEY, "fieldtype": "Data", "label": "Test ToDo status"}] if doctype == "HD Ticket" else []


def make_ticket(subject):
    return frappe.get_doc(
        {"doctype": "HD Ticket", "subject": f"{PREFIX}{subject}", "raised_by": "customer@example.com"}
    ).insert(ignore_permissions=True)


class TestViewFilterRegistry(ViewsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.assigned = make_ticket("assigned")
        cls.unassigned = make_ticket("unassigned")
        frappe.get_doc(
            {
                "doctype": "ToDo",
                "status": "Open",
                "allocated_to": "Administrator",
                "reference_type": "HD Ticket",
                "reference_name": cls.assigned.name,
                "description": "test",
            }
        ).insert(ignore_permissions=True)
        cls.only_test_tickets = ["subject", "like", f"{PREFIX}%"]

    def test_registered_key_narrows_the_ticket_list(self):
        with patch(REGISTERED, side_effect=fake_registry):
            result = overrides.get_list_data("HD Ticket", filters=[[TODO_KEY, "=", "Open"], self.only_test_tickets])
        self.assertEqual([row["name"] for row in result["data"]], [self.assigned.name])
        self.assertEqual(result["total_count"], 1)

    def test_registered_key_in_a_dict_filter(self):
        with patch(REGISTERED, side_effect=fake_registry):
            result = overrides.get_list_data(
                "HD Ticket", filters={TODO_KEY: "Cancelled", "subject": ["like", f"{PREFIX}%"]}
            )
        self.assertEqual(result["data"], [])

    def test_unregistered_filters_reach_stock_unchanged(self):
        filters = {"status": "Open"}
        with patch("frappe_helpdesk_extended.views.overrides.stock_doc.get_list_data", return_value={}) as stock:
            overrides.get_list_data("HD Ticket", filters=filters)
        self.assertEqual(stock.call_args.kwargs["filters"], filters)

    def test_registered_key_counts(self):
        with patch(REGISTERED, side_effect=fake_registry):
            count = api.get_view_counts(
                view="__all__",
                view_filters=frappe.as_json({"__all__": [[TODO_KEY, "=", "Open"], self.only_test_tickets]}),
            )
        self.assertEqual(count, {"__all__": 1})

    def test_registered_key_in_ticket_navigation(self):
        view = make_view(
            "todo_open", public=1, filters=frappe.as_json([[TODO_KEY, "=", "Open"], self.only_test_tickets])
        )
        with patch(REGISTERED, side_effect=fake_registry):
            tickets = overrides.get_navigation_tickets(self.unassigned.name, view.name)
        self.assertEqual(tickets, [self.unassigned.name, self.assigned.name])

    def test_registered_field_is_offered_once(self):
        with patch(REGISTERED, side_effect=fake_registry):
            fields = overrides.get_filterable_fields("HD Ticket")
        self.assertEqual([f["fieldname"] for f in fields].count(TODO_KEY), 1)

    def test_key_that_names_a_real_field_is_ignored(self):
        def clashing(doctype):
            return [{"keys": {"status": "status"}, "source_doctype": "ToDo", "link_field": "reference_name"}]

        with patch(REGISTERED, return_value=clashing("HD Ticket")):
            from frappe_helpdesk_extended.common.registry import resolve_view_filters

            self.assertEqual(resolve_view_filters("HD Ticket", {"status": "Open"}), {"status": "Open"})


class TestViewCounts(IntegrationTestCase):
    """get_view_counts never reports a count wider than the filters allow."""

    def unfiltered(self):
        return api.get_view_counts(view="__all__")["__all__"]

    def test_malformed_filters_return_no_count(self):
        result = api.get_view_counts(view="__all__", view_filters='{"__all__": {"0": ["like", "%x%"]}}')
        self.assertNotIn("__all__", result)

    def test_malformed_filters_do_not_fall_back_to_unfiltered(self):
        result = api.get_view_counts(view="__all__", view_filters='{"__all__": {"0": ["status", "Open"]}}')
        self.assertEqual(result, {})

    def test_scoped_filter_still_scopes(self):
        vf = frappe.as_json({"__all__": {"subject": ["like", f"%{PREFIX}no_such_subject%"]}})
        self.assertEqual(api.get_view_counts(view="__all__", view_filters=vf)["__all__"], 0)

    def test_assigned_on_filter_is_translated_not_rejected(self):
        vf = '{"__all__": {"__assigned_on": ["timespan", "last 7 days"]}}'
        count = api.get_view_counts(view="__all__", view_filters=vf)["__all__"]
        self.assertLessEqual(count, self.unfiltered())

    def test_filter_field_names_shapes(self):
        self.assertEqual(api._filter_field_names({"status": "Open"}), ["status"])
        self.assertEqual(api._filter_field_names([["subject", "like", "%x%"]]), ["subject"])
        self.assertEqual(api._filter_field_names([["HD Ticket", "subject", "like", "%x%"]]), ["subject"])
        self.assertIsNone(api._filter_field_names([["subject"]]))
        self.assertIsNone(api._filter_field_names("nonsense"))

    def test_tag_and_assignee_filters_still_apply(self):
        for vf in (
            {"__all__": {"_user_tags": ["like", f"%{PREFIX}no_tag%"]}},
            {"__all__": {"_assign": ["like", f"%{PREFIX}no_user%"]}},
        ):
            self.assertEqual(api.get_view_counts(view="__all__", view_filters=frappe.as_json(vf))["__all__"], 0)

    def test_view_hidden_from_the_user_is_not_counted(self):
        make_user(AGENT2, ["Agent"])
        hidden = make_view("hidden_personal", user="Administrator")
        frappe.set_user(AGENT2)
        try:
            self.assertEqual(api.get_view_counts(view=hidden.name), {})
        finally:
            frappe.set_user("Administrator")
