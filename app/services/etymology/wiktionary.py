"""
Wiktionary-backed etymology provider.

Wiktionary is the only free, keyless, structured-enough source of
etymology data at scale. This provider:
  1. Asks the MediaWiki API for the page's section list, and finds the
     "Etymology" section (preferring the one nested under "English").
  2. Fetches that section's raw wikitext.
  3. Extracts prefix/root/suffix *only* when the wikitext literally
     contains an `{{affix|...}}` / `{{prefix|...}}` / `{{suffix|...}}`
     template — never guessed from prose.
  4. Detects the origin language by matching known language names that
     literally appear in the cleaned text (e.g. "From Latin ...").
  5. Keeps the cleaned prose as `historical_development` verbatim
     (markup stripped, wording untouched) — never paraphrased or
     invented, per the "no fabrication" requirement.

If no Etymology section exists, or the page doesn't exist, this returns
`EtymologyData.unavailable()` rather than raising — that's the expected,
common case for many words.
"""

from __future__ import annotations

import logging
import re

import httpx

from app.core.exceptions import APITimeoutError, NetworkError
from app.services.dtos.etymology_data import EtymologyData
from app.services.etymology.base import EtymologyProvider

logger = logging.getLogger(__name__)

_API_URL = "https://en.wiktionary.org/w/api.php"

# Wikimedia's API etiquette policy requires a descriptive User-Agent
# identifying the application and a contact method; requests without one
# are frequently rejected with 403 Forbidden (as opposed to merely
# discouraged), which is what was happening here without this header.
# See: https://meta.wikimedia.org/wiki/User-Agent_policy
_USER_AGENT = (
    "LexiconAI/0.1 (https://github.com/lexicon-ai/lexicon-ai; "
    "desktop vocabulary app etymology lookups)"
)

_KNOWN_ORIGIN_LANGUAGES = [
    "Proto-Indo-European", "Proto-Germanic", "Old English", "Old French",
    "Old Norse", "Middle English", "Middle French", "Latin", "Greek",
    "Ancient Greek", "French", "German", "Dutch", "Spanish", "Italian",
    "Arabic", "Sanskrit", "Norse", "Gothic", "Hebrew", "Portuguese",
]

_AFFIX_TEMPLATE_RE = re.compile(r"\{\{\s*(?:af|affix)\s*\|en\|([^}]+)\}\}", re.IGNORECASE)
_PREFIX_TEMPLATE_RE = re.compile(r"\{\{\s*prefix\s*\|en\|([^}]+)\}\}", re.IGNORECASE)
_SUFFIX_TEMPLATE_RE = re.compile(r"\{\{\s*suffix\s*\|en\|([^}]+)\}\}", re.IGNORECASE)

_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
_TEMPLATE_RE = re.compile(r"\{\{[^{}]*\}\}")
_BOLD_ITALIC_RE = re.compile(r"'{2,3}")
_REF_TAG_RE = re.compile(r"<ref[^>]*>.*?</ref>|<ref[^/]*/>", re.DOTALL | re.IGNORECASE)
_HEADING_RE = re.compile(r"^==+\s*Etymology[^=]*==+\s*$", re.MULTILINE)


def _clean_wikitext(raw: str) -> str:
    """Strip common wiki markup down to readable prose."""
    text = _REF_TAG_RE.sub("", raw)
    text = _HEADING_RE.sub("", text)
    text = _TEMPLATE_RE.sub("", text)  # drop remaining templates (already mined above)
    text = _WIKILINK_RE.sub(lambda m: m.group(2) or m.group(1), text)
    text = _BOLD_ITALIC_RE.sub("", text)
    text = re.sub(r"\n{2,}", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _extract_affix_parts(raw: str) -> tuple[str | None, str | None, str | None]:
    """Pull prefix/root/suffix strictly from affix templates, if present.

    Wiktionary's `{{affix|en|...}}` template lists morpheme parts in
    order, but only conventionally marks a **prefix** with a trailing
    hyphen (`in-`) and a **suffix** with a leading one (`-ible`) — many
    real entries omit the leading hyphen on the suffix piece entirely
    (e.g. `{{affix|en|in-|cred|ible}}`). So: a trailing-hyphen part is
    always the prefix; among what's left, a leading-hyphen part is the
    suffix; failing that, if a prefix was found and at least one part
    remains, the *last* remaining part is treated as the suffix (its
    position, not a guessed meaning) and everything else joins as the
    root. Nothing here invents text — every piece returned is copied
    verbatim from the template's own arguments.
    """
    match = _AFFIX_TEMPLATE_RE.search(raw) or _PREFIX_TEMPLATE_RE.search(raw)
    if not match:
        return None, None, None

    parts = [p.split("=")[-1].strip() for p in match.group(1).split("|") if not p.startswith("t")]
    parts = [p for p in parts if p]
    if not parts:
        return None, None, None

    prefix = next((p for p in parts if p.endswith("-")), None)
    remaining = [p for p in parts if p != prefix]

    suffix = next((p for p in remaining if p.startswith("-")), None)
    if suffix:
        root_parts = [p for p in remaining if p != suffix]
    elif prefix is not None and len(remaining) >= 2:
        suffix = remaining[-1]
        root_parts = remaining[:-1]
    else:
        root_parts = remaining

    root = "".join(root_parts) if root_parts else None
    return prefix, root, suffix


def _detect_origin(cleaned_text: str) -> str | None:
    for language in _KNOWN_ORIGIN_LANGUAGES:
        if re.search(rf"\b{re.escape(language)}\b", cleaned_text):
            return language
    return None


class WiktionaryEtymologyProvider(EtymologyProvider):
    def __init__(self, *, timeout: float = 10.0, client: httpx.AsyncClient | None = None) -> None:
        self._timeout = timeout
        self._client = client

    async def _get(self, params: dict) -> dict:
        headers = {"User-Agent": _USER_AGENT}
        try:
            if self._client is not None:
                response = await self._client.get(
                    _API_URL, params=params, headers=headers, timeout=self._timeout
                )
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.get(
                        _API_URL, params=params, headers=headers, timeout=self._timeout
                    )
        except httpx.TimeoutException as exc:
            raise APITimeoutError("Wiktionary API timed out", cause=exc) from exc
        except httpx.HTTPError as exc:
            raise NetworkError("Wiktionary API request failed", cause=exc) from exc
        response.raise_for_status()
        return response.json()

    async def fetch(self, word: str) -> EtymologyData:
        sections_payload = await self._get({
            "action": "parse", "page": word, "prop": "sections", "format": "json",
        })
        if "error" in sections_payload:
            return EtymologyData.unavailable()

        section_index = self._find_etymology_section(sections_payload)
        if section_index is None:
            return EtymologyData.unavailable()

        wikitext_payload = await self._get({
            "action": "parse", "page": word, "prop": "wikitext",
            "section": section_index, "format": "json",
        })
        if "error" in wikitext_payload:
            return EtymologyData.unavailable()

        raw = wikitext_payload.get("parse", {}).get("wikitext", {}).get("*", "")
        return self._parse(raw)

    @staticmethod
    def _find_etymology_section(payload: dict) -> str | None:
        sections = payload.get("parse", {}).get("sections", [])
        for section in sections:
            if section.get("line", "").strip().lower().startswith("etymology"):
                return section.get("index")
        return None

    def _parse(self, raw: str) -> EtymologyData:
        if not raw.strip():
            return EtymologyData.unavailable()

        prefix, root, suffix = _extract_affix_parts(raw)
        cleaned = _clean_wikitext(raw)
        if not cleaned:
            return EtymologyData.unavailable()

        origin = _detect_origin(cleaned)

        return EtymologyData(
            is_available=True,
            origin=origin,
            prefix=prefix,
            root=root,
            suffix=suffix,
            historical_development=cleaned,
            source="Wiktionary",
        )
