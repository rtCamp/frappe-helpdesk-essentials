"""Language model providers. A provider sends the prompt, the ticket text and a strict JSON schema to a chat
completions endpoint and returns the parsed classification.

HDX Settings.provider picks one of PROVIDERS. Both speak the OpenAI chat-completions format; they differ only in
the URL, the auth header and whether the model goes in the body.
"""

import json
from dataclasses import dataclass, field

import requests

from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_settings.hdx_settings import HDXSettings

TIMEOUT_SECONDS = 45
SCHEMA_NAME = "ticket_classification"


@dataclass
class ProviderResult:
    classification: dict
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    raw: dict = field(default_factory=dict)


class ChatCompletionsProvider:
    """Base class: subclasses give the URL and headers, and may add to the body."""

    def __init__(self, settings: HDXSettings) -> None:
        self.settings = settings
        self.endpoint = (settings.endpoint or "").rstrip("/")
        self.api_key = settings.get_password("api_key", raise_exception=False) or ""
        self.model = settings.model or ""

    def url(self) -> str:
        raise NotImplementedError

    def headers(self) -> dict:
        raise NotImplementedError

    def body(self, system_prompt: str, ticket_text: str, schema: dict) -> dict:
        return {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": ticket_text},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": SCHEMA_NAME, "schema": schema, "strict": True},
            },
        }

    def post(self, payload: dict) -> dict:
        response = requests.post(self.url(), json=payload, headers=self.headers(), timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()

    def classify(self, system_prompt: str, ticket_text: str, schema: dict) -> ProviderResult:
        if not self.endpoint:
            raise ValueError("The AI provider endpoint is not set in HDX Settings.")
        raw = self.post(self.body(system_prompt, ticket_text, schema))
        content = raw.get("choices", [{}])[0].get("message", {}).get("content") or "{}"
        usage = raw.get("usage") or {}
        return ProviderResult(
            classification=json.loads(content),
            model=raw.get("model") or self.model,
            tokens_in=usage.get("prompt_tokens") or 0,
            tokens_out=usage.get("completion_tokens") or 0,
            raw=raw,
        )


class OpenAICompatible(ChatCompletionsProvider):
    """Any server with an OpenAI-style /chat/completions endpoint (OpenAI, vLLM, Ollama, LiteLLM, …)."""

    def url(self) -> str:
        return f"{self.endpoint}/chat/completions"

    def headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def body(self, system_prompt: str, ticket_text: str, schema: dict) -> dict:
        return {"model": self.model, **super().body(system_prompt, ticket_text, schema)}


class AzureOpenAI(ChatCompletionsProvider):
    """Azure OpenAI: `model` is the deployment name."""

    def url(self) -> str:
        api_version = self.settings.api_version or "2024-12-01-preview"
        return f"{self.endpoint}/openai/deployments/{self.model}/chat/completions?api-version={api_version}"

    def headers(self) -> dict:
        return {"Content-Type": "application/json", "api-key": self.api_key}


PROVIDERS = {
    "OpenAI-compatible": OpenAICompatible,
    "Azure OpenAI": AzureOpenAI,
}


def get_provider(settings: HDXSettings) -> ChatCompletionsProvider:
    provider = PROVIDERS.get(settings.provider or "OpenAI-compatible")
    if not provider:
        raise ValueError(f"Unknown AI provider {settings.provider!r}.")
    return provider(settings)
