"""Language model providers. A provider sends the prompt, the ticket text and a strict JSON schema to a chat
completions endpoint and returns the parsed classification.

HDX Settings.provider picks one of PROVIDERS. Both speak the OpenAI chat-completions format; they differ only in
the URL, the auth header and whether the model goes in the body. `extra_headers` adds headers (gateways, API
Management), `request_timeout` bounds each attempt, and a timeout, lost connection, 429 or 5xx is tried once more.
"""

import json
import time
from dataclasses import dataclass, field

import requests

from frappe_helpdesk_extended.helpdesk_extended.doctype.hdx_settings.hdx_settings import HDXSettings

TIMEOUT_SECONDS = 45
SCHEMA_NAME = "ticket_classification"
API_KEY_PLACEHOLDER = "{api_key}"
RETRY_STATUSES = {429, 500, 502, 503, 504}
# Wait before the one retry: the provider's Retry-After when it sends one, within this cap
RETRY_WAIT_SECONDS, MAX_RETRY_WAIT_SECONDS = 2, 10
ERROR_TEXT_LIMIT = 500


def parse_extra_headers(raw: str | None, api_key: str) -> dict[str, str]:
    """`extra_headers`: one "Name: value" per line; blank lines and lines starting with # are skipped.
    `{api_key}` in a value is replaced with the API Key."""
    headers = {}
    for number, line in enumerate((raw or "").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition(":")
        if not separator or not name.strip():
            raise ValueError(f'Extra Headers line {number} is not "Name: value".')
        headers[name.strip()] = value.strip().replace(API_KEY_PLACEHOLDER, api_key)
    return headers


def uses_api_key(raw: str | None) -> bool:
    return API_KEY_PLACEHOLDER in (raw or "")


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
        self.timeout = settings.request_timeout or TIMEOUT_SECONDS
        self.extra_headers = parse_extra_headers(settings.extra_headers, self.api_key)
        # A custom header carries the key, so the default auth header stays out
        self.custom_auth = uses_api_key(settings.extra_headers)

    def url(self) -> str:
        raise NotImplementedError

    def auth_headers(self) -> dict:
        raise NotImplementedError

    def headers(self) -> dict:
        auth = {} if self.custom_auth else self.auth_headers()
        return {"Content-Type": "application/json", **auth, **self.extra_headers}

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
        """Send the request; a timeout, lost connection, 429 or 5xx gets one more try."""
        for attempt in (1, 2):
            try:
                response = requests.post(self.url(), json=payload, headers=self.headers(), timeout=self.timeout)
            except requests.Timeout, requests.ConnectionError:
                if attempt == 2:
                    raise
                time.sleep(RETRY_WAIT_SECONDS)
                continue
            if response.status_code in RETRY_STATUSES and attempt == 1:
                time.sleep(_retry_wait(response))
                continue
            if not response.ok:
                # The provider's own message says what it rejected (a schema feature, the model name, the key)
                raise requests.HTTPError(
                    f"{response.status_code} from the AI provider: {response.text[:ERROR_TEXT_LIMIT]}",
                    response=response,
                )
            return response.json()
        raise RuntimeError("unreachable")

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

    def auth_headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def body(self, system_prompt: str, ticket_text: str, schema: dict) -> dict:
        return {"model": self.model, **super().body(system_prompt, ticket_text, schema)}


class AzureOpenAI(ChatCompletionsProvider):
    """Azure OpenAI: `model` is the deployment name."""

    def url(self) -> str:
        api_version = self.settings.api_version or "2024-12-01-preview"
        return f"{self.endpoint}/openai/deployments/{self.model}/chat/completions?api-version={api_version}"

    def auth_headers(self) -> dict:
        return {"api-key": self.api_key}


def _retry_wait(response: requests.Response) -> float:
    try:
        wait = float(response.headers.get("Retry-After") or RETRY_WAIT_SECONDS)
    except ValueError:
        wait = RETRY_WAIT_SECONDS
    return min(max(wait, 0), MAX_RETRY_WAIT_SECONDS)


PROVIDERS = {
    "OpenAI-compatible": OpenAICompatible,
    "Azure OpenAI": AzureOpenAI,
}


def get_provider(settings: HDXSettings) -> ChatCompletionsProvider:
    provider = PROVIDERS.get(settings.provider or "OpenAI-compatible")
    if not provider:
        raise ValueError(f"Unknown AI provider {settings.provider!r}.")
    return provider(settings)
