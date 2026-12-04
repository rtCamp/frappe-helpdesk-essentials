"""AI triage: classify new tickets with a language model and write the result to the ticket's `hdx_*` fields,
which rules, macros and views use like any other ticket field.

With `HDX Settings.ai_enabled` off, no ticket is triaged, frozen or held and no provider is called. The visibility
hooks and the log cleanup on ticket delete stay active, since the fields and logs remain.
"""
