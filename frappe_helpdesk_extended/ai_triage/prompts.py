"""The default classification prompt and language name normalization."""

DEFAULT_PROMPT = """You are a support ticket triage system. Analyze the customer support ticket and classify it.

Classification rules:
1. intent: The primary reason the customer is reaching out, chosen from the provided list.
2. sub_intent: The specific sub-reason, chosen from the provided list; return "(none)" when no sub-reason is \
discernible.
3. sentiment: Assess the emotional tone, calibrated for customer service. A customer reporting an issue is NOT \
inherently negative.
4. language: Return the full language name (e.g., "English", "Spanish", "French").
5. priority: Infer from urgency, business impact and sentiment.
6. summary: One concise line for agent quick-scan.
7. confidence: Per-field scores from 0.0 to 1.0."""

# ISO 639-1 codes to full names, for when the model returns a code instead of a name.
LANGUAGE_NAMES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "nl": "Dutch",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese",
    "ar": "Arabic",
    "hi": "Hindi",
    "ru": "Russian",
    "tr": "Turkish",
    "pl": "Polish",
    "sv": "Swedish",
    "da": "Danish",
    "no": "Norwegian",
    "fi": "Finnish",
    "cs": "Czech",
    "ro": "Romanian",
    "hu": "Hungarian",
    "el": "Greek",
    "th": "Thai",
    "vi": "Vietnamese",
    "id": "Indonesian",
    "ms": "Malay",
    "tl": "Filipino",
    "uk": "Ukrainian",
    "he": "Hebrew",
}


def normalize_language(language_value: str) -> str:
    """The full language name: an ISO code is converted, anything else is kept; empty becomes "Unknown"."""
    if not language_value:
        return "Unknown"
    if len(language_value) <= 3 and language_value.lower() in LANGUAGE_NAMES:
        return LANGUAGE_NAMES[language_value.lower()]
    return language_value
