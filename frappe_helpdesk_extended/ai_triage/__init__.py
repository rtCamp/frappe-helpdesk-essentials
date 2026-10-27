"""AI triage: classify new tickets with a language model and write the result to the ticket's `hdx_*` fields,
which rules, macros and views use like any other ticket field.

Everything here is inert while `HDX Settings.ai_enabled` is off: hook callables return nothing, doc events return
at once and no provider is called.
"""
