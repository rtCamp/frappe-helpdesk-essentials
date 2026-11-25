"""Language model providers.

A provider sends the prompt, the ticket text and a strict JSON schema to a chat completions endpoint and returns
the parsed classification. `HDX Settings.provider` picks one of PROVIDERS. Both use the OpenAI chat completions
format and differ only in the URL, the auth header and whether the model goes in the body. `extra_headers` adds
headers for gateways such as Azure API Management, `request_timeout` bounds each attempt, and a timeout, lost
connection or one of RETRY_STATUSES is retried once.
"""

import json
import re
import time
from dataclasses import dataclass, field

import requests
from frappe import _

from frappe_helpdesk_essentials.helpdesk_essentials.doctype.hdx_settings.hdx_settings import HDXSettings

TIMEOUT_SECONDS = 45
SCHEMA_NAME = "ticket_classification"
API_KEY_PLACEHOLDER = "{api_key}"
RETRY_STATUSES = {429, 500, 502, 503, 504}
# Wait before the retry, unless the provider sends Retry-After; that is honored up to the cap.
RETRY_WAIT_SECONDS = 2
MAX_RETRY_WAIT_SECONDS = 10
ERROR_TEXT_LIMIT = 500
# An answer is a few hundred bytes; anything near this is not one, and storing it would fail the job.
MAX_RESPONSE_BYTES = 1_000_000
# An HTTP header name (RFC 9110 token).
HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")


def parse_extra_headers(raw: str | None, api_key: str) -> dict[str, str]:
    """Parse `extra_headers`, one "Name: value" per line.

    Blank lines and lines starting with # are skipped, and `{api_key}` in a value is replaced with the API key.
    """
    headers = {}
    for number, line in enumerate((raw or "").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition(":")
        name = name.strip()
        if not separator or not name:
            raise ValueError(_('Extra Headers line {0} is not "Name: value".').format(number))
        if not HEADER_NAME.fullmatch(name):
            raise ValueError(_('Extra Headers line {0}: "{1}" is not a valid header name.').format(number, name))
        headers[name] = value.strip().replace(API_KEY_PLACEHOLDER, api_key)
    return headers


@dataclass
class ProviderResult:
    classification: dict
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    raw: dict = field(default_factory=dict)


class ChatCompletionsProvider:
    """Base class: subclasses supply the URL and auth headers, and may add to the body."""

    def __init__(self, settings: HDXSettings) -> None:
        self.settings = settings
        self.endpoint = (settings.endpoint or "").rstrip("/")
        self.api_key = settings.get_password("api_key", raise_exception=False) or ""
        self.model = settings.model or ""
        self.timeout = settings.request_timeout or TIMEOUT_SECONDS
        self.extra_headers = parse_extra_headers(settings.extra_headers, self.api_key)
        # When a custom header carries the key, the default auth header is left out.
        self.custom_auth = API_KEY_PLACEHOLDER in (settings.extra_headers or "")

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

    def send(self, payload: dict) -> tuple[requests.Response, bytes]:
        response = requests.post(self.url(), json=payload, headers=self.headers(), timeout=self.timeout, stream=True)
        return response, _read_limited(response)

    def post(self, payload: dict) -> dict:
        """Send the request; a timeout, lost connection or one of RETRY_STATUSES gets one more try."""
        try:
            response, body = self.send(payload)
            retry_wait = _retry_wait(response) if response.status_code in RETRY_STATUSES else None
        except requests.Timeout, requests.ConnectionError:
            retry_wait = RETRY_WAIT_SECONDS
        if retry_wait is not None:
            time.sleep(retry_wait)
            response, body = self.send(payload)
        if not response.ok:
            # The provider's message says what it rejected, such as a schema feature, the model or the key.
            text = body[:ERROR_TEXT_LIMIT].decode(errors="replace")
            raise requests.HTTPError(
                _("{0} from the AI provider: {1}").format(response.status_code, text), response=response
            )
        return json.loads(body)

    def redact(self, text: str) -> str:
        """The text without the API key, the extra header values or URL query strings, which can carry a key.

        Error text is stored on the triage log, which every agent can read.
        """
        for secret in (self.api_key, *self.extra_headers.values()):
            if secret and len(secret) >= 4:
                text = text.replace(secret, "***")
        return re.sub(r"(https?://[^\s'\"?]*)\?[^\s'\"]+", r"\1?***", text)

    def classify(self, system_prompt: str, ticket_text: str, schema: dict) -> ProviderResult:
        if not self.endpoint:
            raise ValueError(_("The AI provider endpoint is not set in HDX Settings."))
        raw = self.post(self.body(system_prompt, ticket_text, schema))
        choices = raw.get("choices") if isinstance(raw, dict) else None
        content = ((choices or [{}])[0].get("message") or {}).get("content")
        if not content:
            raise ValueError(_("The AI provider returned no answer."))
        classification = json.loads(content)
        if not isinstance(classification, dict):
            raise ValueError(_("The AI provider's answer is not a JSON object."))
        usage = raw.get("usage") or {}
        return ProviderResult(
            classification=classification,
            model=raw.get("model") or self.model,
            tokens_in=usage.get("prompt_tokens") or 0,
            tokens_out=usage.get("completion_tokens") or 0,
            raw=raw,
        )


class OpenAICompatible(ChatCompletionsProvider):
    """Any server with an OpenAI-style /chat/completions endpoint, such as OpenAI, vLLM, Ollama or LiteLLM."""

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


def _read_limited(response: requests.Response) -> bytes:
    body = b""
    for chunk in response.iter_content(chunk_size=65536):
        body += chunk
        if len(body) > MAX_RESPONSE_BYTES:
            response.close()
            raise ValueError(_("The AI provider's answer is larger than {0} KB.").format(MAX_RESPONSE_BYTES // 1000))
    return body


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
    provider_class = PROVIDERS.get(settings.provider or "OpenAI-compatible")
    if not provider_class:
        raise ValueError(_("Unknown AI provider {0}.").format(settings.provider))
    return provider_class(settings)
