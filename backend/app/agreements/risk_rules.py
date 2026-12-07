"""Risk rules: warn while the agreement is written (design section 12).

A rule is data plus one small predicate over the form values. No model and no
I/O is involved, so the same values always give the same flags (R10.7) and the
check is cheap enough to run on every preview (R10.5).

Rules name a law only where we are sure of the provision. Anything else says
plainly that it rests on common practice (R10.4).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from app.agreements.templates.base import Template

Severity = Literal["high", "medium", "low"]
RiskState = Literal["clear", "accepted", "open"]

PRACTICE = "Common practice in Pakistan; not a rule of a specific statute."
PRACTICE_UR = "یہ پاکستان میں عام رواج ہے؛ کسی خاص قانون کی دفعہ نہیں۔"

_BLOCKING = {"high", "medium"}
_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class Rule:
    id: str
    severity: Severity
    # Whose interest the flag guards: this is the party who may accept it.
    protects: Literal["party_1", "party_2"]
    when: Callable[[dict[str, str]], bool]
    title: str
    title_ur: str
    detail: str
    detail_ur: str
    advice: str
    advice_ur: str
    basis: str = PRACTICE
    basis_ur: str = PRACTICE_UR
    # A ready question for the chatbot, so the user can learn more (R10.6).
    question: str = ""
    # Form fields involved, so the page can point at them.
    fields: tuple[str, ...] = ()
    # The sentence written into the agreement when the protected party accepts
    # the risk knowingly (R11.2). Empty: the flag cannot be accepted, only fixed.
    acceptance: str = ""


@dataclass(frozen=True)
class RaisedFlag:
    rule: Rule
    status: Literal["open", "accepted"]

    @property
    def blocks(self) -> bool:
        """An open high or medium flag stops the agreement being finalised (R11.3)."""
        return self.status == "open" and self.rule.severity in _BLOCKING


def number(values: dict[str, str], key: str) -> int | None:
    """A numeric form value, or None when it is empty or not a number."""
    value = values.get(key, "")
    return int(value) if value.isdigit() else None


def evaluate(template: "Template", values: dict[str, str], accepted: set[str] | frozenset[str] = frozenset()) -> list[RaisedFlag]:
    """Flags raised by the current values, most serious first."""
    raised: list[RaisedFlag] = []
    for rule in template.rules:
        try:
            present = rule.when(values)
        except (KeyError, ValueError, TypeError):
            present = False  # an incomplete form is not a risk; the missing value is reported elsewhere
        if present:
            status = "accepted" if rule.id in accepted and rule.acceptance else "open"
            raised.append(RaisedFlag(rule=rule, status=status))
    raised.sort(key=lambda flag: (flag.status == "accepted", _ORDER[flag.rule.severity]))
    return raised


def state(flags: list[RaisedFlag]) -> RiskState:
    if any(flag.blocks for flag in flags):
        return "open"
    return "accepted" if flags else "clear"
