# Helpdesk Extended

Triggers, automations, macros, team-restricted views and AI triage for [Frappe Helpdesk](https://github.com/frappe/helpdesk).
The app adds these features and serves Helpdesk's agent UI at `/helpdesk` with them built in.

**Status:** 0.1.0. All five features are in place and tested: triggers and trigger categories, hourly
automations, macros, team-restricted and disabled views, and AI triage.

## Requirements

- Frappe v16 (tested on 16.30.0), Helpdesk **v1.30.2** and Python 3.14. The UI is built from that Helpdesk
  version's source; another version needs the UI overrides re-checked (see "UI" below).
- Node and yarn to build the UI.
- The bench's scheduler (hourly automations, the daily triage sweep) and a worker on the `long` queue
  (AI triage jobs, bulk macro apply).

## Install

```bash
bench get-app <repository URL> --branch develop
bench --site <site> install-app frappe_helpdesk_extended
bench build --app frappe_helpdesk_extended   # or: cd apps/frappe_helpdesk_extended && yarn build
bench restart
```

Then, as a System Manager or Agent Manager:

1. **Extended Settings** (sidebar, Automation section): automations run hourly while
   "Automations Enabled" is on. AI triage stays off until you set a provider and switch it on.
2. **Triggers, Automations, Macros**: create rules.
3. **Settings > Views**: restrict views to teams, or disable them.

Install the app before loading a large number of tickets: it adds five columns and indexes to
`HD Ticket`, and altering a table with millions of rows is slow.

What install adds to Helpdesk's own doctypes:

| Doctype | Fields |
|---|---|
| `HD Ticket` | `hdx_status_changed_on`, `hdx_solved_on`, `hdx_direct_closed_on` (Datetime, indexed), `hdx_satisfaction_offered`, `hdx_created_pass_pending` (Check), on an "Extended" tab |
| `HD View` | `hdx_team_restricted`, `hdx_teams` (Table of `HDX View Team`), `hdx_disabled` |

Indexes: `HD Ticket (status, hdx_status_changed_on)`, `HD Ticket (status, modified)`,
`ToDo (reference_type, allocated_to, status)`, `User (email)`, `HD View (user)`, `HD Team Member (user)`.

Uninstalling drops these fields, columns and indexes again, along with the app's own doctypes.

## Layout

The app follows rtCamp's [frappe-skeleton](https://github.com/rtCamp/frappe-skeleton); `AGENTS.md` holds the
development standards. Each feature is its own package with the skeleton's files inside it:

```
frappe_helpdesk_extended/
├── hooks.py, install.py, migrate.py      app hooks; install/uninstall and migrate setup
├── common/        shared: names, registries, permissions, rules bridge, shared APIs (api.py)
├── rules/         triggers, automations, macros: engine, api.py, tags, Jinja sandbox
├── views/         team and disabled views: api.py, permissions.py, list endpoint overrides
├── ai_triage/     AI triage: providers, the job, gate, api.py, permissions.py, registry entries
├── helpdesk_extended/doctype/   the "Helpdesk Extended" module's doctypes (HDX …)
├── www/helpdesk/  serves /helpdesk with this app's UI build
├── patches/, patches.txt
└── tests/
desk/              the agent UI build: stock Helpdesk's source with desk/src_override laid over it
```

## Settings

`HDX Settings`: `automations_enabled` (hourly automations on or off), and the AI triage section: switch,
provider (OpenAI-compatible or Azure OpenAI), endpoint, API key, model (Azure: deployment name), API
version, prompt, and the triage wait for new tickets. With AI triage off, nothing of it runs.

## Views

- **Visibility:** a view is Private (its owner's), Public, or Team (offered only to members of the
  teams in `hdx_teams`; a disabled team does not count). Agent Managers and System Managers see every
  enabled view.
- **Disabled views** (`hdx_disabled`) are hidden from everyone's view list.
- **Who manages views:** managers create, edit and delete any view; other agents only their own
  private views. Customers and customer-portal views keep stock Helpdesk's rules.
- **Settings > Views** (managers) lists every view and edits one in full: name, icon, visibility and
  teams, enabled state, filters and columns.
- **Filter registry:** other apps add filter keys that live on another doctype through
  `hdx_view_filterable_fields` and `hdx_view_filter_resolvers` (section 5 below). The ticket list,
  view counts and ticket navigation turn such a key into `name IN (subquery)`.

## Triggers, automations and macros

- **Pages:** the sidebar's Automation section has Triggers (grouped by category, reorder, move, merge),
  Automations and Macros, each with an editor page and history. The ticket page has **Apply Macro**
  (button, or `/` outside an editor); the ticket list's selection menu applies a macro to many tickets in
  background jobs (`hdx:bulk_macro_chunk_complete` reports progress).
- **Who may do what:** agents read triggers and automations; System and Agent Managers create and edit
  them. Every agent reads Global macros, Team macros of their teams and their own Personal macros;
  agents create and edit only Personal macros, managers any.
- **Hourly automations** run from `scheduler_events.hourly_long` while `HDX Settings.automations_enabled`
  is on.
- **A macro applies all at once.** On the ticket page, a macro with a response puts it in the reply or comment
  editor and *stages* its field changes (a bar under the Reply / Comment buttons, with **Apply now** and
  discard). Send or Comment then calls `rules.macros.submit_ticket_changes`, which applies the changes and
  sends the message in one request; a failure (e.g. no outgoing email account) rolls back both. A macro
  without a response applies when picked.
- **One trigger run per macro:** `rules.triggers.single_trigger_run(ticket)` holds a ticket's "updated"
  passes while a macro writes (field save, assignee, tags, followers, the reply or comment) and then runs
  triggers once, with all of it in view. Without it, triggers ran at the first write and missed the rest.

## AI triage

Off by default (`HDX Settings.ai_enabled`). While it is off nothing registers into rules, macros or views, no
triage row is created and no model is called.

- **Provider:** an OpenAI-compatible `/chat/completions` endpoint or Azure OpenAI (`model` is the deployment).
  The model must support structured output (`response_format: json_schema`): it answers in a strict JSON schema
  in which intents, sub-intents and sentiments are enums of the enabled records, with plain string enums only
  (no sub-reason is `"(none)"`, not `null`), so providers that reject `null` in enums work too. The prompt is
  `prompt_template`, or a neutral default.
  - Works with: OpenAI, Azure OpenAI, Google Gemini (`https://generativelanguage.googleapis.com/v1beta/openai`,
    the Gemini API key, a model such as `gemini-2.5-flash`), Mistral, xAI, OpenRouter / Groq / Together and
    similar for models with structured output, and self-hosted vLLM, Ollama (`http://host:11434/v1`), LM Studio
    and llama.cpp. Providers without an OpenAI-compatible endpoint, such as Bedrock and Vertex, need a gateway such as LiteLLM in front.
  - `extra_headers`: extra request headers, one `Name: value` per line, for gateways and API Management.
    `{api_key}` in a value inserts the API Key; then the default `Authorization` / `api-key` header is not sent.
  - `request_timeout` (seconds, default 45) bounds each attempt. A timeout, a lost connection, a 429 or a 5xx is
    retried once (after the provider's `Retry-After`, at most 10 s); any other error fails the triage with the
    provider's own message.
- **Intents and sub-intents** are named by their title, or by an explicit key (inserted with
  `flags.name_set`); the model always sees titles, which are mapped back to names.
- **New tickets** (`auto_triage_on_create`) get a Pending `HDX Ticket Triage` row and one job on the `long`
  queue (deduplicated per ticket). The ticket page shows the result in a sidebar panel, editable, with
  **Re Triage** in the actions menu; `hdx:triage_complete` refreshes open pages.
- **Rules wait for triage** with `require_triage_before_triggers`: the ticket's "created" trigger pass is held
  until triage settles, so "AI Triage" conditions can match on creation. Meanwhile agents cannot save the ticket,
  reply, comment or apply macros, for at most `lock_timeout_minutes` after creation. A pass released after that
  timeout is claimed but not run, and a daily sweep releases passes whose job was lost, so the ticket is not kept
  out of hourly automations. `block_macros_while_pending` also blocks macros while a re-triage is pending.
- **Rules:** the "AI Triage" condition category reads the triage row (hourly automations push it into SQL); the
  action category sets triage fields. **Macros:** `_triage__<field>` actions. **Views:** `_triage__<field>`
  filters (status, intent, sub_intent, sentiment, language, priority, summary).
- **Read-only fields** (never set by rules, macros or the panel): ticket, status, model, triaged_at, tokens,
  raw_response, error and the confidences.
- **Permissions:** triage rows are for agents, and a row is readable or writable when its ticket is.
- **Ticket page:** the triage panel and Re Triage are on the desktop and mobile ticket pages; intents and
  sub-intents are picked and shown by title.
- **Pages:** Intent, Sub Intent and Sentiment lists in the sidebar's AI Triage section (while AI triage is on),
  and Extended Settings for all of the above.

## Assignment

The app uses Helpdesk's own assignment everywhere: `_assign` and `ToDo` through
`frappe.desk.form.assign_to`, with several assignees allowed and Helpdesk's notifications and
Assignment Rules unchanged.

## UI

`desk/custom-build.js` copies `apps/helpdesk/desk/src` to `desk/src` and lays `desk/src_override` over it.
`desk/vite.config.js` is stock Helpdesk's config plus a resolver that prefers `src_override`, and it writes
the build to `frappe_helpdesk_extended/public/desk` and `frappe_helpdesk_extended/www/helpdesk/index.html`. Frappe
serves a page from the last installed app first, so this app's `/helpdesk` replaces Helpdesk's.

```bash
cd apps/frappe_helpdesk_extended && yarn build      # or: bench build --app frappe_helpdesk_extended
```

The build needs Helpdesk's own build on the bench (icons come from `/assets/helpdesk/desk/manifest`)
and `apps/frappe/ui`. Each file in `desk/src_override` starts with a comment naming the stock file it
replaces; re-check those files when Helpdesk is upgraded.

### Upgrading Helpdesk

The UI overrides are based on Helpdesk v1.30.2's own files. After a Helpdesk upgrade, carry each stock change
into its override before building. A three-way merge does most of it; from the bench's `apps` folder, per file:

```bash
git -C helpdesk show <old tag>:desk/src/<file> > /tmp/base
git -C helpdesk show <new tag>:desk/src/<file> > /tmp/new
git merge-file -p frappe_helpdesk_extended/desk/src_override/<file> /tmp/base /tmp/new
```

Resolve any conflicts by hand, and compare `desk/vite.config.js` and `desk/package.json` with stock's too.
`desk/.prettierrc.json` is Helpdesk's prettier setup, so formatting an override leaves stock's lines as they are.

| Override (in `desk/src_override`) | Adds |
|---|---|
| `router/index.ts` | the app's routes and their access check |
| `components/layouts/AppSidebar.vue`, `layoutSettings.ts` | the Automation and AI Triage sections |
| `components/ListViewBuilder.vue`, `ListRows.vue` | who may save a view; row labels, quick filters |
| `components/ViewModal.vue`, `composables/useView.ts`, `components/Settings/settingsModal.ts` | team views; Settings > Views |
| `components/CommunicationArea.vue`, `pages/ticket/Tickets.vue` | Apply Macro and its staged changes, bulk Apply Macro |
| `components/EmailEditor.vue`, `components/CommentTextEditor.vue` | sending a staged macro's changes with the message |
| `pages/ticket/TicketAgent.vue`, `components/ticket-agent/TicketDetailsTab.vue`, `TicketHeader.vue` | the triage panel, Re Triage, the triage banner |
| `pages/ticket/MobileTicketAgent.vue` | the same on the mobile ticket page |
| `components/EmailContent.vue` | the email stylesheet path under this app's assets |

Every other file there is new and has no stock counterpart.

## Known limitations

- A "created" trigger cannot match on tags: Helpdesk tickets get tags only after they are created.
- Triggers run once per ticket and event in a request. Stock Saved Reply actions save the ticket, then
  assign and tag it in the same request, so triggers see their field changes but not their assignee or
  tag changes. HDX macros write tags before their save, so only their assignee change is missed.

## Tests

```bash
bench --site <test site> run-tests --app frappe_helpdesk_extended
```

The site needs `allow_tests`. AI triage tests mock the provider and make no network calls.

# Rules, macros and views: the data contract

The UI writes rules in this format, and so must any client that creates them through the API.

## 1. Condition JSON

### 1.1 Shape

`meet_all` and `meet_any` are JSON lists. A **leaf** is `[category, field, operator, value]`. A **group** is a
nested list. The strings `"and"` / `"or"` sit between items; a group's conjunction is the last such string in it.

```json
[["Ticket","status","==","Open"],"and",["Ticket","_communication","is","received"]]
```

- `meet_all` is always joined with `"and"`, `meet_any` with `"or"`. `[]`, `null` and `""` mean no conditions.
- A rule matches when (`meet_all` empty or true) and (`meet_any` empty or true), at least one of the two is
  non-empty, and it has at least one action.
- Triggers allow nested groups (the UI goes 3 to 4 levels deep). **Automations are flat**: no groups; the
  conjunction strings may be left out (the runner ignores them).
- An incomplete leaf (`["","","",""]`) is false in a trigger and true in an automation.

### 1.2 Categories

| Category | Triggers | Automations | Owner |
|---|---|---|---|
| `Ticket` | yes | yes | core |
| `Requester` | yes | yes | core |
| `Current User` | yes | no | core |
| `AI Triage` | yes | yes | `ai_triage`, registered only when AI is on |

Client apps add categories through `hdx_rule_conditions` (section 5).

### 1.3 Operators (exact strings)

`==`, `!=`, `like`, `not like`, `in`, `not in`, `is`, `<`, `>`, `<=`, `>=`, `between`, `changed`, `not_changed`,
`changed_from`, `changed_to`, `not_changed_from`, `not_changed_to`.

| Operator | Meaning |
|---|---|
| `==` | Check fields: `"Yes"` / `"No"`; Float: numeric equality; otherwise case-insensitive string equality |
| `!=` | case-insensitive string inequality |
| `like` / `not like` | case-insensitive substring match (`%` is not a wildcard) |
| `in` / `not in` | value is a comma-separated list (or JSON list); exact, case-sensitive membership |
| `is` | value `"set"` or `"not set"` |
| `<` `>` `<=` `>=` | numeric compare; on `status`, compares `HD Ticket Status.order` |
| `between` | value `[from, to]` or `"from,to"` |
| `changed`, `not_changed` | value `""`; triggers only; false on a `created` event |
| `changed_from`, `changed_to`, `not_changed_from`, `not_changed_to` | value is the old / new value; triggers only; not for Check fields |

Operators offered by fieldtype (the UI offers only these):

| Fieldtype | Operators |
|---|---|
| Data, Text, Small Text, Long Text, Text Editor | `==` `!=` `like` `not like` `in` `not in` `is` |
| Int, Float, Currency, Percent | the above plus `<` `>` `<=` `>=` |
| Select | `==` `!=` `in` `not in` `is` |
| Link, Dynamic Link | `==` `!=` `like` `not like` `in` `not in` `is` |
| Check | `==` (`"Yes"` / `"No"`) |
| Date, Datetime | `==` `!=` `is` `<` `>` `<=` `>=` `between` |
| Rating | `==` `!=` `is` `<` `>` `<=` `>=` |
| any `Ticket` field, triggers only | plus `changed` `not_changed` `changed_from` `changed_to` `not_changed_from` `not_changed_to` |

### 1.4 `Ticket` keys

Plain keys: any `HD Ticket` fieldname, except system fields (`name`, `creation`, `modified`, `modified_by`,
`owner`, `docstatus`, `idx`, `parent*`) and names starting with `_`. The `hdx_` fields are plain keys:
`hdx_status_changed_on`, `hdx_satisfaction_offered` (Check: `"Yes"` / `"No"`), `hdx_created_pass_pending`,
`hdx_solved_on`, `hdx_direct_closed_on`.

Virtual keys:

| Key | Value | Operators | Meaning |
|---|---|---|---|
| `_ticket_event` | `created` / `updated` | `is` | which pass is running (triggers only) |
| `_assignee` | user id or email, or a sentinel (1.7); for `is`: `set` / `not set` | triggers: `is` `==` `!=` and the six change operators; automations: `is` `==` `!=` | evaluated on Helpdesk's `_assign` (a list): `==` = the user is one of the assignees |
| `_tags` | comma-separated tag names | `in`, `not in` | `in` = any listed tag is on the ticket; `not in` = none is |
| `_comment` | `added`, `set`, `not set` (automations: `set` / `not set`) | `is` | `added` = this pass was started by a new comment |
| `_comment_text` | text | `like`, `not like` | the comment that started the pass (triggers only) |
| `_communication` | `added`, `received`, `sent`, `set`, `not set` (automations: `set` / `not set`) | `is` | `added`/`received`/`sent` = this pass was started by an email in that direction; `set` = the ticket has at least 2 emails |
| `_communication_text` | text | `like`, `not like` | the email that started the pass (triggers only) |
| `_ticket_received_on` | address | `like`, `not like` | recipients of the ticket's first received email (triggers only) |
| `_communication_received_on` | address | `like`, `not like` | recipients of the received email that started the pass (triggers only) |
| `_hours_since_created` | hours | `==` `<` `>` `<=` `>=` | automations |
| `_hours_since_update` | hours | same | on `modified` |
| `_hours_since_requester_update` | hours | same | on `last_customer_response` |
| `_hours_since_assignee_update` | hours | same | on `last_agent_response` |
| `_hours_since_status_<S>` | hours | same | ticket is in status `<S>` and that many hours have passed since `hdx_status_changed_on`. `<S>` is the status name with every character outside `[A-Za-z0-9_]` replaced by `_` |

Hours `==` means "within the hour that ends N hours ago" (the runner runs hourly).

**Assignment is Helpdesk's own:** `_assign` + `ToDo` through `frappe.desk.form.assign_to`, several assignees
allowed. No single-agent field, no one-assignee, team-membership or takeover checks.

**The assignee key is `_assignee`** in conditions, actions and macros; it is evaluated on `_assign`.

### 1.5 `Requester` keys

| Key | Meaning |
|---|---|
| any `HD Customer` fieldname (`customer_name`, `domain`, …) | read from the ticket's `customer`; false when the ticket has none. No change operators |
| `contact.<fieldname>` | read from the ticket's `contact`. Prefixed because `email_id` and `mobile_no` exist on both doctypes |

### 1.6 `Current User` keys

`["Current User","_current_user",op,value]`; an empty field (`["Current User","",op,value]`) is accepted too.
Operators `==`, `!=`. Value `(agent)`, `(end-user)` or a user id. Triggers only.

### 1.7 Sentinels (exact strings)

| Where | Sentinels |
|---|---|
| `_assignee` condition, triggers | `(requester)`, `(current-user)` (hyphen), `(agent)`, `(end-user)` |
| `_assignee` condition, automations | `(requester)` |
| `Current User` condition | `(agent)`, `(end-user)` |
| `_assignee` action | `(current_user)` (underscore), `(requester)`; `-` or `""` = unassign |
| macro `_assignee` | `@me` |
| `Notify By` / `user_email` value | `Requester`, `Requester CC` (or `Requester CCs`), `Assigned Agent`, `Current User`, `All Agents`, or an email |
| `Notify By` / `team_email` value | `_assigned_team` (singular), or an `HD Team` name |

### 1.8 `AI Triage` keys (registered by `ai_triage`)

Field = the `HDX Ticket Triage` fieldname: `status`, `intent`, `sub_intent`, `sentiment`, `language`, `priority`,
`summary`, `confidence_intent`, `confidence_sentiment`, `confidence_language`. Operators by fieldtype as in 1.3.
No triage row = false. Not offered: `ticket`, `model`, `triaged_at`, `tokens_in`, `tokens_out`, `raw_response`,
`error`.


## 2. Actions

Action rows: `{"category", "sub_category", "value", "subject", "message"}`, run in row order.

| category | sub_category | value | subject / message | Effect |
|---|---|---|---|---|
| `Ticket` | `_add_tags` | comma-separated tags | | add tags (creates missing `Tag` records) |
| `Ticket` | `_remove_tags` | comma-separated tags | | remove tags, case-insensitive |
| `Ticket` | `_assignee` | user / email, `(current_user)`, `(requester)`, `-`, `""` | | set the assignee: `assign_to.clear`, then `assign_to.add` for this user (stock ToDo and notification); `-` / `""` = `assign_to.clear` |
| `Ticket` | `_add_comment` | | message (Jinja) | internal comment; skipped if it renders empty |
| `Ticket` | `_autoreply` | | message (Jinja); subject is always `Re: <ticket subject>` | email to the requester |
| `Ticket` | any `HD Ticket` fieldname | raw value (Check `1`/`0`, option, link name, date) | | set the field |
| `Requester` | any `HD Customer` fieldname | raw value | | set the field on the ticket's customer |
| `Requester` | `contact.<fieldname>` | raw value | | set the field on the ticket's contact |
| `Notify By` | `user_email` (also when empty) | recipient (1.7) | subject (Jinja; default `Update on Ticket <name>`), message (Jinja) | email + Communication |
| `Notify By` | `team_email` | `_assigned_team` or a team | same | email to all team members |
| `AI Triage` | triage fieldname | raw value | | set the field on the triage row (registered by `ai_triage`) |

Fields actions may not set: `customer`, `_assign` (use `_assignee`), `hdx_solved_on`, `hdx_direct_closed_on`,
`hdx_status_changed_on`, `hdx_created_pass_pending`. Triage: `ticket`,
`raw_response`, `tokens_in`, `tokens_out`, `model`, `triaged_at`, `error`.

Triggers: category order, then trigger order; each trigger fires at most once per save; up to 20 passes, stopping
after the first pass in which nothing fired.

### 2.1 Jinja (subject, message, macro response)

Sandboxed (no Frappe globals); undefined values render as empty. Variables: `ticket` (every HD Ticket field,
including earlier changes in the same run), `customer` (the HD Customer, all fields), `requester` and
`current_user` (User: `first_name`, `last_name`, `middle_name`, `full_name`, `username`, `email`, `mobile_no`,
`phone`, `gender`, `language`, `time_zone`, `name`).

## 3. Macros

Macro action rows `{field, value}`, one row per field:

| field | value |
|---|---|
| any `HD Ticket` field except the protected list below, `customer` and layout/table/attach types | Select: an option; Check: `0`/`1`; Date/Datetime: parseable; numbers; Link: existing record |
| `_assignee` | one or more users: user id, comma-separated users, JSON list, or `@me` (whoever applies the macro). Applied after the ticket save with `assign_to.clear` + `assign_to.add` for each user. Only check: each user exists |
| `_add_tags`, `_remove_tags`, `_set_tags` | comma-separated tags |
| `_add_follower` | a user |
| `_triage__<field>` | a field of the ticket's `HDX Ticket Triage` row (AI triage on) |

Protected (never set by a macro): SLA and response-time fields, feedback fields, `hdx_satisfaction_offered`,
`hdx_status_changed_on`, `hdx_solved_on`, `hdx_direct_closed_on`, `hdx_created_pass_pending`, `_assign`,
`status_category`, merge and split fields, `via_customer_portal`, `template`, `key`.

Response: when `has_response`, `response` (Jinja, 2.1) is sent as a reply (`Communication`) or an internal
comment (`Comment`), with copies of the macro's attachments. Bulk apply sends it. On the ticket page the
rendered response goes into the reply or comment editor and the field changes wait for it:
`submit_ticket_changes(ticket_id, macro_name, field_updates, reply | comment)` applies them with what the
agent sends, in one request.

## 4. Views

| Item | Encoding |
|---|---|
| Team restriction | `HD View.hdx_team_restricted` = 1 and rows in `HD View.hdx_teams` (`HDX View Team.team`) |
| Disabled | `HD View.hdx_disabled` = 1 |
| Assigned to me | stock: `{"_assign": ["like", "%@me%"]}` (list form `["_assign","like","%@me%"]`). `@agent` is dropped |
| Unassigned | `{"_assign": ["is", "not set"]}` |
| Triage filter keys | `_triage__<field>` (e.g. `_triage__intent`); `status` and `priority` would clash with HD Ticket fields |

## 5. Hooks

All are read with `frappe.get_hooks(key)` (installed-apps order, HDX first), resolved once per request or job
and cached on `frappe.local`. `ai_triage`'s callables return nothing while `HDX Settings.ai_enabled` is off.

```python
# Conditions: one entry per category. Core registers Ticket, Requester, Current User the same way.
hdx_rule_conditions = ["my_app.rules.get_conditions"]
def get_conditions() -> list[dict]:
    return [{
        "category": "AI Triage",                 # leaf[0]; unique; core categories cannot be replaced
        "label": "AI Triage",
        "contexts": ("trigger", "automation"),
        "fields": "my_app.rules.fields",         # () -> [{fieldname, label, fieldtype, options}] for the editor
        "evaluate": "my_app.rules.evaluate",     # (ticket, field, operator, value, ctx) -> bool
        "sql": "my_app.rules.sql",               # optional, automations: (field, operator, value, Ticket)
    }]                                           #   -> Criterion | None (None = check in Python); no joins

# Actions: one entry per category. Core owns Ticket, Requester, Notify By.
hdx_rule_actions = ["my_app.rules.get_actions"]
def get_actions() -> list[dict]:
    return [{"category": "AI Triage", "label": "AI Triage", "contexts": ("trigger", "automation"),
             "fields": "my_app.rules.action_fields",
             "validate": "my_app.rules.validate_action",   # optional: (row) -> None, raise to refuse the save
             "apply": "my_app.rules.apply_action"}]        # (ticket, row, ctx) -> None; may stage writes in ctx.pending

# After rules changed a ticket (once per save or per automation ticket, only when something was written).
hdx_on_rules_applied = ["my_app.rules.on_rules_applied"]
def on_rules_applied(ticket, *, source, event, fired, changes, previous) -> None: ...
#   source "trigger" | "automation"; fired: rule names; changes: {(doctype, name): {field: value}}
#   (assignee changes under "_assignee"); previous: old values of changed ticket fields. Errors are logged, not raised.

# Hold back the "created" pass. Any True defers it; core sets hdx_created_pass_pending.
hdx_defer_created_pass = ["my_app.rules.defer_created_pass"]
def defer_created_pass(ticket) -> bool: ...
# Release with frappe_helpdesk_extended.common.rules_bridge.run_deferred_created_pass(ticket_name, fire=True).

# Extra macro fields under a prefix.
hdx_macro_fields = ["my_app.rules.get_macro_fields"]
def get_macro_fields() -> list[dict]:
    return [{"prefix": "_triage__", "fields": "...", "read_only": {...},
             "validate": "...",       # (fieldname, value) -> None
             "apply": "...",          # (ticket, updates) -> None, after the ticket save
             "current_value": "..."}] # optional, for the preview

# Block a macro. Raise frappe.ValidationError to stop it.
hdx_macro_before_apply = ["my_app.rules.before_macro_apply"]
def before_macro_apply(ticket, *, macro=None, field_updates=None, source="macro") -> None: ...
#   source "macro" | "macro_bulk"

# Extra fields in the list filter picker.
hdx_view_filterable_fields = ["my_app.views.filterable_fields"]
def filterable_fields(doctype, show_customer_portal_fields=False) -> list[dict]: ...
#   [{fieldname, fieldtype, label, options}]; a fieldname already present is skipped (stock wins)

# Filter keys that live on another doctype linked to the ticket.
hdx_view_filter_resolvers = ["my_app.views.filter_resolvers"]
def filter_resolvers(doctype) -> list[dict]: ...
#   [{"keys": {"_triage__intent": "intent", ...}, "source_doctype": "HDX Ticket Triage", "link_field": "ticket"}]
#   HDX replaces those keys with name IN (SELECT link_field FROM source WHERE ...) in lists, counts and navigation.
```

`ai_triage` also needs to call back into rules (replay the held "created" pass, run an "updated" pass when a
triage row changes) without importing `rules`. `common/rules_bridge.py` provides `run_deferred_created_pass`,
`run_updated_pass`, `claim_created_pass` and `is_created_pass_pending`; `rules` fills them in.

## Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/frappe_helpdesk_extended
pre-commit install
```

Pre-commit runs, as in rtCamp's frappe-skeleton: ruff (imports, lint, format: 4 spaces, 120 columns),
semgrep with Frappe's rules (`frappe/semgrep-rules`, cloned into `.frappe-semgrep`) and Python correctness
rules, prettier and eslint. Commits follow [Conventional Commits](https://www.conventionalcommits.org/);
`AGENTS.md` lists the development standards and `SECURITY.md` how to report a vulnerability.

## License

agpl-3.0
