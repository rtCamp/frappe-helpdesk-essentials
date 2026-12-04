"""Names of the doctypes and fields the app provides, and of the Helpdesk ones it relies on. Code refers to these, not
to string literals."""

# Rules
TRIGGER_CATEGORY = "HDX Trigger Category"
TRIGGER = "HDX Trigger"
TRIGGER_ACTION = "HDX Trigger Action"
AUTOMATION = "HDX Automation"
AUTOMATION_ACTION = "HDX Automation Action"
MACRO = "HDX Macro"
MACRO_ACTION = "HDX Macro Action"
MACRO_TEAM = "HDX Macro Team"

# Views
VIEW_TEAM = "HDX View Team"

# AI triage
TRIAGE_LOG = "HDX Triage Log"
TRIAGE_INTENT = "HDX Triage Intent"
TRIAGE_SUB_INTENT = "HDX Triage Sub Intent"
TRIAGE_SENTIMENT = "HDX Triage Sentiment"

SETTINGS = "HDX Settings"

# Fields added to HD Ticket
STATUS_CHANGED_ON = "hdx_status_changed_on"
SOLVED_ON = "hdx_solved_on"
DIRECT_CLOSED_ON = "hdx_direct_closed_on"
SATISFACTION_OFFERED = "hdx_satisfaction_offered"
CREATED_PASS_PENDING = "hdx_created_pass_pending"

# Fields added to HD View
VIEW_TEAM_RESTRICTED = "hdx_team_restricted"
VIEW_TEAMS = "hdx_teams"
VIEW_DISABLED = "hdx_disabled"

# AI triage results on HD Ticket, at Helpdesk's agent-only permission level (see install.py)
TRIAGE_STATUS = "hdx_triage_status"
TRIAGE_INTENT_FIELD = "hdx_intent"
TRIAGE_SUB_INTENT_FIELD = "hdx_sub_intent"
TRIAGE_SENTIMENT_FIELD = "hdx_sentiment"
TRIAGE_LANGUAGE = "hdx_language"
TRIAGE_PRIORITY = "hdx_ai_priority"
TRIAGE_SUMMARY = "hdx_ai_summary"
TRIAGE_INTENT_CONFIDENCE = "hdx_intent_confidence"
TRIAGE_SENTIMENT_CONFIDENCE = "hdx_sentiment_confidence"
TRIAGE_LANGUAGE_CONFIDENCE = "hdx_language_confidence"
# The model's answer key mapped to the ticket field that holds it
TRIAGE_TICKET_FIELDS = {
    "status": TRIAGE_STATUS,
    "intent": TRIAGE_INTENT_FIELD,
    "sub_intent": TRIAGE_SUB_INTENT_FIELD,
    "sentiment": TRIAGE_SENTIMENT_FIELD,
    "language": TRIAGE_LANGUAGE,
    "priority": TRIAGE_PRIORITY,
    "summary": TRIAGE_SUMMARY,
    "confidence_intent": TRIAGE_INTENT_CONFIDENCE,
    "confidence_sentiment": TRIAGE_SENTIMENT_CONFIDENCE,
    "confidence_language": TRIAGE_LANGUAGE_CONFIDENCE,
}
# Written only by the triage job: never by a rule, a macro or an agent
TRIAGE_READ_ONLY_FIELDS = frozenset(
    {TRIAGE_STATUS, TRIAGE_INTENT_CONFIDENCE, TRIAGE_SENTIMENT_CONFIDENCE, TRIAGE_LANGUAGE_CONFIDENCE}
)


# Helpdesk keeps a ticket's internal notes as core Comments of this type that reference the ticket.
TICKET = "HD Ticket"
NOTE_TYPE = "Comment"


def is_ticket_note(doc) -> bool:
    """Whether a Comment is an internal note on a ticket, not another document's comment or a timeline entry."""
    return (
        doc.get("reference_doctype") == TICKET
        and doc.get("comment_type") == NOTE_TYPE
        and bool(doc.get("reference_name"))
    )
