# Frappe Helpdesk Essentials by rtCamp

Triggers, automations, macros, team views and AI triage for [Frappe Helpdesk](https://github.com/frappe/helpdesk),
built into Helpdesk's agent UI at `/helpdesk`.

## Requirements

- Frappe v16, Helpdesk v16.2, Python 3.14, Node and yarn.
- The scheduler and a `long` queue worker.

## Install

```bash
bench get-app <repository URL> --branch develop
bench --site <site> install-app frappe_helpdesk_essentials
bench build --app frappe_helpdesk_essentials
bench restart
```

Install before importing tickets: the app adds columns and indexes to `HD Ticket`.
Configure it under **Extended Settings** in the sidebar. Uninstalling removes everything it added.

## Features

**Triggers** run when a ticket is created or updated (save, reply, comment, tag or assignment change), in
category and trigger order. Each fires at most once per change.

**Automations** run hourly on tickets that are not Closed and match time-based conditions.

Rule changes are saved like an agent's edit, so SLA, resolution dates and history stay correct. Rule emails
come from the support address; those to the requester appear in the conversation, those to agents do not.
A failing rule is rolled back and logged. Rules that cannot work are refused on save.

**Macros** apply field changes and an optional reply or comment. On the ticket page the changes are sent with
the message in one request. Bulk apply runs in the background, up to 1,000 tickets.

**Views** are Private, Public or shared with teams, and can be disabled.

**AI triage** (off by default) classifies new tickets: intent, sub-intent, sentiment, language, priority and
summary. Results are ticket fields that rules, macros and filters can use. Agents can correct them or
re-triage; customers never see them, as the fields sit at Helpdesk's agent-only permission level. Optionally, a
new ticket's "created" triggers wait for triage, for up to the configured timeout. The model must support
structured output (`response_format: json_schema`): OpenAI, Azure OpenAI, Gemini, Mistral, OpenRouter, vLLM,
Ollama and LM Studio work; Bedrock and Vertex need a gateway such as LiteLLM.

## Permissions

| | Agents | Agent Managers | System Managers |
|---|---|---|---|
| Triggers, automations | read | manage | manage |
| Macros | use; manage own Personal | manage all | manage all |
| Views | manage own Private | manage all | manage all |
| AI triage fields | read, edit | read, edit | read, edit |
| Extended Settings | – | all except AI provider | all |

Customers get none of these.

## Limits

Bulk macros: 1,000 tickets per run, 10 runs per minute. Re-triage: 30 per minute. Text sent to the model:
20,000 characters.

A "created" trigger cannot match on tags, as Helpdesk tags a ticket after creating it.

## Development

```
frappe_helpdesk_essentials/
├── rules/                 triggers, automations, macros
├── views/                 view permissions
├── ai_triage/             providers and the triage job
├── common/                shared names, permissions, APIs
├── helpdesk_essentials/   doctypes (HDX …)
└── tests/
desk/                      agent UI: Helpdesk's desk/src with desk/src_override laid over it
```

Build the UI with `bench build --app frappe_helpdesk_essentials` (or `yarn build` in `desk/`). It needs the Helpdesk
checkout on the bench (its `desk/src`, `shared/` and `studio/`) and `apps/frappe/ui`.
Each file in `desk/src_override` names the stock file it replaces in its first line. After upgrading
Helpdesk, merge stock changes into each override:

```bash
git -C helpdesk show <old tag>:desk/src/<file> > /tmp/base
git -C helpdesk show <new tag>:desk/src/<file> > /tmp/new
git merge-file -p frappe_helpdesk_essentials/desk/src_override/<file> /tmp/base /tmp/new
```

Tests (site needs `allow_tests`; AI tests mock the provider):

```bash
bench --site <site> run-tests --app frappe_helpdesk_essentials
```

Run `pre-commit install` before contributing. Commits follow Conventional Commits. See `AGENTS.md` and
`SECURITY.md`.

## Data contract

Format of rules, macros and views created through the API.

### 1. Conditions

`meet_all` and `meet_any` are JSON lists of leaves `[category, field, operator, value]`, nested groups (triggers
only), and `"and"` / `"or"` between items. `meet_all` is joined with `and`, `meet_any` with `or`. A rule needs
at least one condition and one action. Malformed leaves never match.

```json
[["Ticket","status","==","Open"],"and",["Ticket","_communication","is","received"]]
```

Categories: `Ticket`, `Requester`, and `Current User` (triggers only).

| Operator | Meaning |
|---|---|
| `==` `!=` | case-insensitive; numbers numerically; Check fields take `"Yes"` / `"No"` |
| `like` `not like` | case-insensitive substring |
| `in` `not in` | comma-separated or JSON list, case-sensitive |
| `is` | `"set"` / `"not set"` |
| `<` `>` `<=` `>=` `between` | numbers or dates; `status` compares by status order; `between` takes `[from, to]` |
| `changed` `not_changed` `changed_from` `changed_to` `not_changed_from` `not_changed_to` | triggers only; not on Check fields |

**`Ticket` fields:** any `HD Ticket` field except system fields, plus:

| Key | Values | Meaning |
|---|---|---|
| `_ticket_event` | `created` / `updated` | the event (triggers) |
| `_assignee` | user, sentinel, `set` / `not set` | among the assignees |
| `_tags` | comma-separated | `in`: any of them; `not in`: none |
| `_comment` | `added`, `set`, `not set` | `added`: a new internal note started this run |
| `_comment_text` | text | that note (triggers, `like` only) |
| `_communication` | `added`, `received`, `sent`, `set`, `not set` | the email that started this run; `set`: 2+ emails |
| `_communication_text` | text | that email (triggers, `like` only) |
| `_ticket_received_on`, `_communication_received_on` | address | recipients of the first / current received email (triggers) |
| `_hours_since_created`, `_hours_since_update`, `_hours_since_requester_update`, `_hours_since_assignee_update` | hours | automations; `==` means within the hour ending N hours ago |
| `_hours_since_status_<S>` | hours | in status `<S>` that long; non-alphanumerics in `<S>` become `_` (`On_Hold`) |

**`Requester` fields:** any `HD Customer` field, or `contact.<field>` for the contact.

**`Current User`:** operators `==` / `!=`, value `(agent)`, `(end-user)` or a user.

**Sentinels:** `_assignee` conditions take `(requester)`, and in triggers `(current-user)`, `(agent)`,
`(end-user)`. The `_assignee` action takes `(current_user)`, `(requester)`, or `-` to unassign. Macros take `@me`.

**AI triage fields:** `hdx_triage_status` (`Pending`, `Completed`, `Failed`), `hdx_intent`, `hdx_sub_intent`,
`hdx_sentiment` (links), `hdx_language`, `hdx_ai_priority` (`low`, `normal`, `high`, `urgent`), `hdx_ai_summary`,
and `hdx_intent_confidence`, `hdx_sentiment_confidence`, `hdx_language_confidence` (0 to 1).

### 2. Actions

Rows `{category, sub_category, value, subject, message}`, run in order. `subject` and `message` are Jinja.

| category | sub_category | value | Effect |
|---|---|---|---|
| `Ticket` | `_add_tags`, `_remove_tags` | comma-separated tags | add / remove tags |
| `Ticket` | `_assignee` | user or sentinel | replace the assignees |
| `Ticket` | `_add_comment` | | internal note from `message` |
| `Ticket` | `_autoreply` | | email `message` to the requester |
| `Ticket` | any `HD Ticket` field | value | set the field |
| `Requester` | `HD Customer` field or `contact.<field>` | value | set it on the customer or contact |
| `Notify By` | `user_email` | `Requester`, `Requester CC`, `Assigned Agent`, `Current User`, `All Agents`, or an email | email |
| `Notify By` | `team_email` | `_assigned_team` or a team | email every member |

Internal notes are Helpdesk's: core `Comment` rows with `comment_type` `Comment` that reference the `HD Ticket`.

Protected fields (refused on save): `customer`, `_assign`, Helpdesk's SLA and response fields, the app's own `hdx_`
fields, `hdx_triage_status` and the confidences.

Templates are sandboxed (no Frappe globals or includes) and get `ticket`, `customer`, `requester` and
`current_user`. A template that fails renders nothing.

### 3. Macros

Rows `{field, value}`: any non-protected `HD Ticket` field, `_assignee` (users or `@me`), `_add_tags`,
`_remove_tags`, `_set_tags`, `_add_follower`. With `has_response`, `response` (Jinja) is sent as a reply or
internal note. `rules.macros.submit_ticket_changes` applies a macro's changes with a message in one request.

### 4. Views

`HD View` fields: `hdx_team_restricted` with `hdx_teams` for team views, `hdx_disabled`.

### 5. Hooks

```python
hdx_defer_created_pass = ["my_app.module.defer"]        # def defer(ticket) -> bool
hdx_macro_before_apply = ["my_app.module.before_apply"]  # raise frappe.ValidationError to block
```

Release a deferred pass with `frappe_helpdesk_essentials.common.rules_bridge.run_deferred_created_pass(ticket_name)`.

## License

AGPL-3.0
