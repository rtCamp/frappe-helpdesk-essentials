<div align="center">

# Frappe Helpdesk Essentials by rtCamp

Triggers, automations, macros, team views and AI triage for [Frappe Helpdesk](https://github.com/frappe/helpdesk),
built into the agent UI at `/helpdesk`.

[![Frappe v16](https://img.shields.io/badge/Frappe-v16-0089ff)](https://github.com/frappe/frappe)
[![Helpdesk 16.2](https://img.shields.io/badge/Helpdesk-16.2-7c3aed)](https://github.com/frappe/helpdesk)
[![Python 3.14](https://img.shields.io/badge/Python-3.14-3776ab)](https://www.python.org)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-16a34a)](license.txt)

[Features](#features) · [Install](#install) · [Documentation](https://github.com/rtCamp/frappe-helpdesk-essentials/wiki) · [Data contract](#data-contract)

<img src="docs/images/ticket-macro-staged.png" alt="A ticket with the Approve refund macro staged: status, priority and tags are tinted, and the reply is ready to send" width="100%">

<sub>A macro staged on a ticket. Its changes are tinted until the reply goes out with them.</sub>

</div>

## Features

### Macros

One click sets fields, assignees and tags and drafts the reply or internal comment. On the ticket page the changes
are staged, not saved: they show tinted in the header and sidebar, the agent can adjust them, and they are saved
together with the message. Macros can be global, shared with teams or personal, and bulk-applied from the ticket list
in the background.

<table>
  <tr>
    <td width="50%"><img src="docs/images/macro-picker.png" alt="Macro picker on a ticket"></td>
    <td width="50%"><img src="docs/images/bulk-macro.png" alt="Applying a macro to three selected tickets"></td>
  </tr>
  <tr>
    <td align="center"><sub>Pick a macro on any ticket</sub></td>
    <td align="center"><sub>Or apply one to many tickets at once</sub></td>
  </tr>
</table>

### Triggers

Rules that run the moment a ticket is created or updated: by a save, reply, comment, tag or assignment change. They
route tickets, set fields, add tags, reply to the requester and email agents or teams. Triggers are grouped into
ordered categories, and each fires at most once per change.

<table>
  <tr>
    <td width="50%"><img src="docs/images/triggers.png" alt="Triggers grouped into Routing, Escalation and Customer updates"></td>
    <td width="50%"><img src="docs/images/trigger-editor.png" alt="Trigger editor with conditions and actions"></td>
  </tr>
  <tr>
    <td align="center"><sub>Triggers in ordered categories</sub></td>
    <td align="center"><sub>Conditions and actions, no code</sub></td>
  </tr>
</table>

### Automations

Time-based rules checked every hour on tickets that are not Closed: close resolved tickets after three days, check in
on customers who went quiet, flag urgent tickets nobody owns.

<img src="docs/images/automation-editor.png" alt="Automation that tags unassigned urgent tickets and emails the team" width="100%">

### Team views

Saved ticket lists that are private, public or shared with specific teams. A view can be turned off without deleting
it, and every view can show the AI triage fields as columns and filters.

<table>
  <tr>
    <td width="50%"><img src="docs/images/view-team-settings.png" alt="A view shared with the Billing team"></td>
    <td width="50%"><img src="docs/images/view-negative-sentiment.png" alt="A view of open tickets with negative sentiment"></td>
  </tr>
  <tr>
    <td align="center"><sub>Share a view with a team</sub></td>
    <td align="center"><sub>Filter and sort by triage results</sub></td>
  </tr>
</table>

### AI triage

Off by default. When on, each new ticket is classified by intent, sub-intent, sentiment, language and priority, with
a one-line summary. Results are ordinary ticket fields: rules, macros, views and filters can use them, agents can
correct them or re-run triage, and customers never see them, as the fields sit at Helpdesk's agent-only permission
level. A new ticket's "created" triggers can wait for triage, up to a set timeout. Intents, sub-intents and sentiments
are your own lists. Works with any model that supports structured output (`response_format: json_schema`): OpenAI, Azure OpenAI, Gemini,
Mistral, OpenRouter, vLLM, Ollama and LM Studio, and Bedrock or Vertex through a gateway such as LiteLLM.

<table>
  <tr>
    <td width="50%"><img src="docs/images/ticket-ai-triage.png" alt="Triage results in the ticket sidebar"></td>
    <td width="50%"><img src="docs/images/ai-intents.png" alt="The list of intents used for classification"></td>
  </tr>
  <tr>
    <td align="center"><sub>Results in the ticket sidebar</sub></td>
    <td align="center"><sub>Your own intents, sub-intents and sentiments</sub></td>
  </tr>
</table>

### How rules behave

- Rule changes are saved like an agent's edit, so SLA, resolution dates and history stay correct.
- Rule emails come from the support address. Those to the requester appear in the conversation, those to agents do not.
- A failing rule is rolled back and logged, and a rule is checked when it is saved.
- Templates are sandboxed: no Frappe globals or includes.

## Requirements

- Frappe v16, Helpdesk v16.2, Python 3.14, Node and yarn.
- The scheduler and a `long` queue worker.

## Install

```bash
bench get-app https://github.com/rtCamp/frappe-helpdesk-essentials --branch develop
bench --site <site> install-app frappe_helpdesk_essentials
bench build --app frappe_helpdesk_essentials
bench restart
```

Install before importing tickets: the app adds columns and indexes to `HD Ticket`. Then open **Extended Settings** in
the agent sidebar to turn on automations and AI triage. Uninstalling removes everything the app added.

<details>
<summary>Extended Settings</summary>
<br>
<img src="docs/images/extended-settings.png" alt="Extended Settings: rules, AI triage and provider" width="100%">
</details>

## Documentation

The [wiki](https://github.com/rtCamp/frappe-helpdesk-essentials/wiki) covers day-to-day use for agents and team
leads, ready-made recipes, AI triage setup, administration and troubleshooting.

## Permissions

| | Agents | Agent Managers | System Managers |
|---|---|---|---|
| Triggers, automations | read | manage | manage |
| Macros | use; manage own Personal | manage all | manage all |
| Views | manage own Private | manage all | manage all |
| AI triage fields | read, edit | read, edit | read, edit |
| Extended Settings | – | all except AI provider | all |

Customers get none of these.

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
docs/images/               screenshots used in this README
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

<details>
<summary>Conditions, actions, macros, views and hooks</summary>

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
| `Ticket` | `_set_tags` | comma-separated tags | replace all of the ticket's tags (empty clears them) |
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

</details>

## License

AGPL-3.0
