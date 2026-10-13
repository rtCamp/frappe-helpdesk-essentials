"""AI triage: classify new tickets with a language model and expose the result to rules, macros and views.

Everything here is inert while `HDX Settings.ai_enabled` is off: the registry callables return nothing, the
doc events return at once, and no provider is called.
"""
