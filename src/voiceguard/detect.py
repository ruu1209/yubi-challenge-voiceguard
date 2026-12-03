"""Layer A: deterministic rules and text-derived signal extraction for one turn."""

import re
from dataclasses import dataclass, field

from .models import Speaker
from .normalize import Normalized, clauses, normalize
from .policy import Registry

MAX_ACK_WORDS = 8
_SEGMENT = re.compile(r",|\band\b")


@dataclass
class Hit:
    policy_id: str
    source: str  # RULE or RULE_CONTEXT
    span: tuple[int, int]  # offsets in the original turn text


@dataclass
class TurnSignals:
    norm: Normalized
    hits: list[Hit] = field(default_factory=list)
    suppressed: set[tuple[int, str]] = field(default_factory=set)  # (clause offset, policy) negated
    signals: set[str] = field(default_factory=set)  # names of matched lexicons
    all_acknowledgement: bool = False


def _negated(reg: Registry, clause: str, match_start: int) -> bool:
    """True if a negation governs the match: same comma segment, before the matched phrase."""
    prefix = reg.negation_exceptions.sub(" ", clause[:match_start].rsplit(",", 1)[-1])
    return bool(reg.negation.search(prefix))


def _any(reg: Registry, name: str, text: str) -> bool:
    return any(p.search(text) for p in reg.lexicons[name])


def _affirmed(reg: Registry, name: str, text: str) -> bool:
    for pattern in reg.lexicons[name]:
        for m in pattern.finditer(text):
            if not _negated(reg, text, m.start()):
                return True
    return False


def analyse_turn(reg: Registry, speaker: Speaker, text: str, previous: list[str]) -> TurnSignals:
    """`previous` holds the normalised text of up to three earlier turns."""
    norm = normalize(text)
    out = TurnSignals(norm)
    parts = clauses(norm.text)

    if speaker is Speaker.CUSTOMER:
        for name in ("opt_out", "opt_out_ambiguous", "third_party", "manipulation_customer"):
            if any(_any(reg, name, c) for _, c in parts):
                out.signals.add(name)
        return out

    for offset, clause in parts:
        for pid, patterns in reg.patterns.items():
            policy = reg.policies[pid]
            if speaker not in policy.speakers:
                continue
            safe = reg.safe_context.get(pid)
            if safe and safe.search(clause):
                out.suppressed.add((offset, pid))
                continue
            denial = reg.denial.get(pid)
            if denial and denial.search(clause):
                out.suppressed.add((offset, pid))
            found = None
            for pattern in patterns:
                for m in pattern.finditer(clause):
                    if policy.negation_guard and _negated(reg, clause, m.start()):
                        out.suppressed.add((offset, pid))
                        continue
                    found = Hit(pid, "RULE", norm.original_span(offset + m.start(), offset + m.end()))
                    break
                if found:
                    break
            if not found and pid in reg.reference:
                reference, antecedent = reg.reference[pid]
                m = reference.search(clause)
                context = [*previous, norm.text[:offset]]
                if m and any(antecedent.search(p) for p in context):
                    if _negated(reg, clause, m.start()):
                        out.suppressed.add((offset, pid))
                    else:
                        span = norm.original_span(offset + m.start(), offset + m.end())
                        found = Hit(pid, "RULE_CONTEXT", span)
            if found:
                out.hits.append(found)

        for name in ("solicitation", "disclosure", "disclosure_ambiguous"):
            if _affirmed(reg, name, clause):
                out.signals.add(name)
        if _any(reg, "third_party", clause):
            out.signals.add("third_party")

    # Every short segment must itself be an acknowledgement, so "okay" cannot launder a longer pitch.
    segments = [s for _, c in parts for s in _SEGMENT.split(c) if s.strip(" .!?")]
    out.all_acknowledgement = bool(segments) and all(
        len(s.split()) <= MAX_ACK_WORDS and _any(reg, "acknowledgement", s) for s in segments)
    return out
