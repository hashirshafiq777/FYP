"""Risk review: find clauses in a contract that could hurt the person reading it.

One model call per window of text returns flags as JSON. Two things keep the
result honest:

* **Every flag must quote the document.** The quote is checked against the
  page text; a flag whose quote is not actually there is dropped. A model that
  invents a clause therefore produces nothing, not a false alarm.
* **Severity and category are closed lists.** Anything outside them is
  normalised or discarded, so the UI and the score never see free text.

The explanation is written in English and in Urdu in the same call, so the
page can show it in whichever language the user has chosen.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field

from app.ai import llm
from app.ai.llm import LLMUnavailable, Message

logger = logging.getLogger("app.ai.risk")

CATEGORIES = (
    "termination",
    "payment",
    "liability",
    "penalties",
    "hidden_charges",
    "renewal",
    "unilateral_changes",
    "dispute_resolution",
    "other",
)
SEVERITIES = ("high", "medium", "low")
_SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}
# Points per flag; the document's score is their sum, capped at 100.
_SEVERITY_POINTS = {"high": 30, "medium": 15, "low": 5}

# Text sent per model call, and how many calls one document may use. A document
# longer than WINDOW_CHARS * MAX_WINDOWS is reviewed up to that point and marked
# as truncated rather than silently treated as fully reviewed.
WINDOW_CHARS = 11000
MAX_WINDOWS = 4
MAX_FLAGS = 20
MAX_QUOTE_CHARS = 400
MAX_TEXT_CHARS = 500
# A quote must be at least this many words for the "is it really in the text" check
# to mean anything.
MIN_QUOTE_WORDS = 3

_PROMPT = """You review a legal document for an ordinary person in Pakistan who is NOT a lawyer \
and is the weaker party (the tenant, employee, customer, borrower or buyer). Find the clauses \
that could cost them money, rights or freedom, and explain each one simply.

Reply with ONE JSON object and nothing else:
{
  "summary_en": "<1-2 plain sentences: how risky is this document overall and why>",
  "summary_ur": "<the same in simple Urdu, in Urdu script>",
  "flags": [
    {
      "category": "<one of: CATEGORIES>",
      "severity": "<high | medium | low>",
      "page": <page number from the [p. N] marker the quote is under>,
      "quote": "<the risky words, copied EXACTLY from the document, 5 to 40 words>",
      "reason_en": "<one or two plain sentences: why this can hurt the reader>",
      "reason_ur": "<the same in simple Urdu, in Urdu script>",
      "suggestion_en": "<one short sentence: what to ask for or check before signing>",
      "suggestion_ur": "<the same in simple Urdu, in Urdu script>"
    }
  ]
}

Rules:
1. "quote" must be copied character for character from ONE page of the document. Never \
paraphrase, translate, shorten with "..." or join text from two places. A flag without an \
exact quote will be thrown away.
2. Flag only terms that are unusual, one-sided or costly for the reader. Do NOT flag ordinary \
fair terms (a normal rent amount, a standard 30-day notice that applies to both sides, names, \
dates, addresses).
3. Categories: termination (ending the contract, eviction, dismissal, lock-in), payment \
(amounts, increases, due dates, deposits and their refund), liability (who pays for damage, \
loss or legal claims; indemnity), penalties (fines, late fees, forfeiture, interest), \
hidden_charges (extra fees or costs that are easy to miss), renewal (automatic renewal or \
extension), unilateral_changes (one side may change terms, price or rules alone), \
dispute_resolution (where and how disputes are decided, waiver of the right to go to court), \
other.
4. Severity: high = can cause serious loss or leaves the reader without a remedy (losing the \
whole deposit, termination without notice, unlimited liability, the other side may change \
terms at will); medium = clearly one-sided or costly but limited; low = worth knowing, minor.
5. At most 12 flags, the most serious first. If nothing in this text deserves a flag, return \
"flags": [].
6. Judge only what is written. Do not invent clauses, laws, amounts or section numbers.

DOCUMENT TEXT:
<<<
TEXT
>>>"""


@dataclass
class Flag:
    category: str
    severity: str
    page: int
    quote: str
    reason_en: str
    reason_ur: str = ""
    suggestion_en: str = ""
    suggestion_ur: str = ""


@dataclass
class Review:
    flags: list[Flag] = field(default_factory=list)
    summary_en: str = ""
    summary_ur: str = ""
    # True when the document was longer than what was reviewed.
    truncated: bool = False

    @property
    def level(self) -> str:
        """Highest severity present; "none" when nothing was flagged."""
        if not self.flags:
            return "none"
        return min((flag.severity for flag in self.flags), key=_SEVERITY_RANK.__getitem__)

    @property
    def score(self) -> int:
        """0-100. A sum of per-flag points, so more and worse flags score higher."""
        return min(100, sum(_SEVERITY_POINTS[flag.severity] for flag in self.flags))

    def flag_dicts(self) -> list[dict]:
        return [asdict(flag) for flag in self.flags]


# ------------------------------------------------------------- quote checking


def _normalise(text: str) -> str:
    """Lower-case, straighten quotes, collapse whitespace - for comparing, never for display."""
    text = text.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.lower().split())


def _quote_parts(quote: str) -> list[str]:
    """A model sometimes elides the middle with "..."; each remaining part must still match."""
    parts = [part.strip(" \"'.,;:") for part in re.split(r"\.{3,}|…", _normalise(quote))]
    return [part for part in parts if len(part.split()) >= MIN_QUOTE_WORDS]


def locate_quote(quote: str, pages: list[tuple[int, str]], hint: int | None = None) -> int | None:
    """The page the quote really is on, or None when it is not in the document.

    The page the model named is tried first; if the words are on another page
    the flag is kept and its page corrected.
    """
    parts = _quote_parts(quote)
    if not parts:
        return None
    ordered = sorted(pages, key=lambda item: item[0] != hint)
    for number, text in ordered:
        haystack = _normalise(text)
        if all(part in haystack for part in parts):
            return number
    return None


# -------------------------------------------------------------------- parsing


def _clean(value: object, limit: int = MAX_TEXT_CHARS) -> str:
    if value is None or isinstance(value, (list, dict)):
        return ""
    return " ".join(str(value).split())[:limit]


def _slug(value: object) -> str:
    return re.sub(r"[^a-z]+", "_", str(value or "").strip().lower()).strip("_")


def parse(reply: str, pages: list[tuple[int, str]]) -> Review | None:
    """Turn the model's reply into verified flags. None when it is not usable JSON."""
    match = re.search(r"\{.*\}", reply, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None

    review = Review(summary_en=_clean(data.get("summary_en")), summary_ur=_clean(data.get("summary_ur")))
    raw_flags = data.get("flags")
    for item in raw_flags if isinstance(raw_flags, list) else []:
        if not isinstance(item, dict):
            continue
        severity = _slug(item.get("severity"))
        if severity not in SEVERITIES:
            continue
        category = _slug(item.get("category"))
        if category not in CATEGORIES:
            category = "other"
        quote = _clean(item.get("quote"), MAX_QUOTE_CHARS)
        reason = _clean(item.get("reason_en"))
        if not quote or not reason:
            continue
        try:
            hint = int(item.get("page"))
        except (TypeError, ValueError):
            hint = None
        page = locate_quote(quote, pages, hint)
        if page is None:
            # Not in the document: an invented or reworded clause. Drop it.
            logger.info("risk flag dropped: quote not found in the document")
            continue
        review.flags.append(
            Flag(
                category=category,
                severity=severity,
                page=page,
                quote=quote,
                reason_en=reason,
                reason_ur=_clean(item.get("reason_ur")),
                suggestion_en=_clean(item.get("suggestion_en")),
                suggestion_ur=_clean(item.get("suggestion_ur")),
            )
        )
    return review


# --------------------------------------------------------------------- review


def _windows(pages: list[tuple[int, str]]) -> tuple[list[list[tuple[int, str]]], bool]:
    """Group pages into windows of about WINDOW_CHARS. Returns (windows, truncated)."""
    windows: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    size = 0
    truncated = False
    for number, text in pages:
        # One very long page (a .docx is a single "page") is cut into pieces that keep its number.
        pieces = [text[start : start + WINDOW_CHARS] for start in range(0, len(text), WINDOW_CHARS)] or [""]
        for piece in pieces:
            if current and size + len(piece) > WINDOW_CHARS:
                windows.append(current)
                current, size = [], 0
            if len(windows) >= MAX_WINDOWS:
                truncated = True
                break
            current.append((number, piece))
            size += len(piece)
        if truncated:
            break
    if current and len(windows) < MAX_WINDOWS:
        windows.append(current)
    elif current:
        truncated = True
    return windows, truncated


def _dedupe(flags: list[Flag]) -> list[Flag]:
    seen: set[tuple[int, str]] = set()
    unique: list[Flag] = []
    for flag in flags:
        key = (flag.page, _normalise(flag.quote)[:80])
        if key in seen:
            continue
        seen.add(key)
        unique.append(flag)
    return unique


async def review(pages: list[tuple[int, str]]) -> Review | None:
    """Review a document given as (page number, text) pairs.

    Returns None when no window could be reviewed at all (model unavailable or
    unusable replies), so the caller can tell "nothing risky" from "not checked".
    """
    pages = [(number, text) for number, text in pages if text.strip()]
    if not pages:
        return None
    windows, truncated = _windows(pages)

    combined = Review(truncated=truncated)
    reviewed = 0
    for window in windows:
        text = "\n\n".join(f"[p. {number}]\n{piece}" for number, piece in window)
        prompt = _PROMPT.replace("CATEGORIES", " | ".join(CATEGORIES)).replace("\nTEXT\n", f"\n{text}\n")
        try:
            reply, _ = await llm.generate(
                [Message(role="user", content=prompt)], temperature=0.0, max_tokens=4096
            )
        except LLMUnavailable as exc:
            logger.warning("risk review window skipped: %s", exc)
            continue
        # Quotes are checked against the whole document, so a page number is
        # corrected even when the model points at the wrong page of its window.
        parsed = parse(reply, pages)
        if parsed is None:
            logger.info("risk review reply was not JSON")
            continue
        reviewed += 1
        combined.flags.extend(parsed.flags)
        if not combined.summary_en:
            combined.summary_en, combined.summary_ur = parsed.summary_en, parsed.summary_ur

    if reviewed == 0:
        return None
    if reviewed < len(windows):
        combined.truncated = True  # part of the document was not reviewed
    combined.flags = _dedupe(combined.flags)
    combined.flags.sort(key=lambda flag: (_SEVERITY_RANK[flag.severity], flag.page))
    combined.flags = combined.flags[:MAX_FLAGS]
    return combined
