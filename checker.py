"""Compare short English support answers with policy passages."""
from dataclasses import dataclass
import re

from model import infer

ENGINE = "Policy rules + DeBERTa NLI"
BOUND = re.compile(r"\b(up to|at least|at most|over|under|more than|less than|minimum|maximum)\b")
CONDITION = re.compile(r"\b(if|unless|when|only|provided|except|until|subject to|limited to)\b", re.I)
# Silence about another option is not a denial. For model-based conflicts
# require a restriction, obligation or exclusion in one of the two texts.
RESTRICTION = re.compile(
    r"\b(not|never|no|cannot|without|only|must|required?|necessary|mandatory|prohibited|"
    r"forbidden|unavailable|excluded?|banned|limited to|before|after)\b"
)
NUMBER = re.compile(r"[$€£₹]?\d+(?:\.\d+)?%?")
STOP = set("a an the to in of for or on at by and is are be it this you your we can may must do not no".split())


def normalize(text):
    s = text.lower().replace("’", "'").replace("–", "-").strip(" .!")
    s = re.sub(r"\b(can't|cannot)\b", "can not", s).replace("won't", "will not")
    s = re.sub(r"\b(is|are|do|does|must)n't\b", r"\1 not", s)
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"\b(\d+)\.(\d*?)0+\b", lambda m: m[1] + ("." + m[2] if m[2] else ""), s)
    s = re.sub(r"(\d+)\s*-\s*(\d+)", r"\1 to \2", s)
    s = re.sub(r"\b(at no (cost|charge)|free of charge)\b", "free", s)
    s = re.sub(r"\bnon-?refundable\b", "not refundable", s)
    s = re.sub(r"^(you|customers) (can|may) return items within\b", "returns are accepted within", s)
    s = re.sub(r"\bpermitted\b", "allowed", s).replace("working days", "business days")
    return " ".join(s.replace(",", " ").split())


@dataclass
class Statement:
    text: str
    start: int
    end: int
    required: bool
    meaning: str

    def __post_init__(self):
        self.key = normalize(self.meaning)
        self.words = set(re.findall(r"\w+", self.key)) - STOP
        self.numbers = NUMBER.findall(self.key)


def clauses(sentence):
    """Yield original spans and any shared subject implied by a conjunction."""
    verb = r"\S+\s+(is|are|can|will|must|may|takes?|lasts?|costs?|ships?|requires?|includes?|does|do|has|have)\b"
    start, prefix = 0, ""
    if not CONDITION.search(sentence):
        for join in re.finditer(r",?\s+(?:and|but|however,?)\s+", sentence, re.I):
            left = prefix + sentence[start:join.start()]
            right = re.split(r"\s+(?:and|but)\s+", sentence[join.end():], maxsplit=1, flags=re.I)[0]
            shared = re.match(r"(you|customers|members) (can|may) (?!not\b)", left, re.I)
            if re.search(verb, left, re.I) and re.search(verb, right, re.I):
                next_prefix = ""
            elif shared and re.match(r"(get|receive|request|return|cancel|exchange|track|keep|use)\s", right, re.I):
                next_prefix = shared[0]
            else:
                continue
            yield start, join.start(), prefix
            start, prefix = join.end(), next_prefix
    yield start, len(sentence), prefix


def split(text, policy=False):
    items = []
    for line in re.finditer(r"[^\r\n]+", text):
        marker = re.match(r"\s*\[required\]\s*", line[0], re.I) if policy else None
        pos = line.start() + (marker.end() if marker else 0)
        for part in re.split(r"(?<=[.!?])\s+|;", text[pos:line.end()]):
            # Find from the last boundary so repeated sentences get distinct offsets.
            pos = text.index(part, pos) + len(part)
            clean = re.sub(r"^\s*(?:[-*•]|\d+[.)])(?:\s+|$)", "", part).strip()
            if not clean:
                continue
            offset = pos - len(part) + part.index(clean)
            for a, b, prefix in clauses(clean):
                excerpt = clean[a:b]
                items.append(Statement(excerpt, offset + a, offset + b, bool(marker), prefix + excerpt))

    # A literal match is unsafe when the very next sentence limits the offer.
    if policy:
        grouped = []
        for item in items:
            if grouped and re.match(r"(this (?:applies|offer|is|service)|only for|except for)\b", item.key) and CONDITION.search(item.key):
                prev = grouped.pop()
                quote = text[prev.start:item.end]
                item = Statement(quote, prev.start, item.end, item.required or prev.required, quote)
            grouped.append(item)
        return grouped
    return items


def rule_conflict(a, b):
    def positive(s):
        return re.sub(r"\b(is|are|do|does|can|will|may|must) not ", r"\1 ", s)

    if positive(a.key) == b.key or positive(b.key) == a.key:
        return "The claim reverses a policy statement."
    if (len(a.numbers) == len(b.numbers) == 1 and not BOUND.search(a.key)
            and re.sub(r"\d+(?:\.\d+)?", "#", a.key) == re.sub(r"\d+(?:\.\d+)?", "#", b.key)):
        return "The stated value differs from the policy."


def risk(claim, fact):
    """Preserve details that a language model can overlook."""
    if claim.numbers != fact.numbers:
        return "The amounts or limits don't match."
    if ("business days" in claim.key) != ("business days" in fact.key):
        return "Check the difference between business days and days."
    if CONDITION.search(fact.key) and not CONDITION.search(claim.key):
        return "The policy includes a condition that the answer may have dropped."
    if "may" in fact.key.split() and "will" in claim.key.split():
        return "The answer makes a stronger promise than the policy."
    if sorted(claim.key.split()) == sorted(fact.key.split()):
        return "The same words in a different order may reverse the meaning."
    # An offer through one channel doesn't rule out offering a second channel.
    channels = {"phone", "email", "chat", "sms", "online", "mail"}
    if fact.words & channels and claim.words & channels and fact.words & channels != claim.words & channels:
        return "The policy describes a different channel."


def decide(claim, facts):
    for fact in facts:
        if claim.key == fact.key:
            return "supported", fact, "rules", "Matches the policy wording."
    for fact in facts:
        reason = rule_conflict(claim, fact)
        if reason:
            return "contradicted", fact, "rules", reason

    # Overlap ranks candidates. It cannot establish support by itself.
    def overlap(fact):
        return len(claim.words & fact.words) / max(1, len(claim.words | fact.words))

    candidates = sorted(facts, key=overlap, reverse=True)[:4]
    nearest = candidates[0] if overlap(candidates[0]) else None
    warning = risk(claim, nearest) if nearest else None
    matches = []
    for fact in candidates:
        if risk(claim, fact) or len(fact.meaning) + len(claim.meaning) > 1200:
            continue
        contradiction, entailment, _ = infer(fact.meaning, claim.meaning)
        if entailment >= 0.90 and (overlap(fact) or entailment >= 0.98):
            matches.append((entailment, "supported", fact, "The model finds the same meaning in this passage."))
        # A different topic or extra detail is insufficient evidence of a conflict.
        elif (contradiction >= 0.95 and overlap(fact) >= 0.20
              and (RESTRICTION.search(fact.key) or RESTRICTION.search(claim.key))):
            matches.append((contradiction, "contradicted", fact, "The model finds a conflict with this passage."))
    if len({m[1] for m in matches}) == 1:
        _, verdict, fact, reason = max(matches, key=lambda m: m[0])
        return verdict, fact, "model", reason
    if matches:
        warning = "The passages disagree. Review the policy manually."
    return "unsupported", nearest, "review", warning or "No clear evidence found in the reference."


def check(reference: str, answer: str):
    """Return one verdict per claim and any unmet [required] statements."""
    if not all(isinstance(s, str) and s.strip() for s in (reference, answer)):
        raise ValueError("Enter both a policy and an answer.")
    if len(reference) > 50_000 or len(answer) > 5_000:
        raise ValueError("Use at most 50,000 policy characters and 5,000 answer characters.")
    facts, claims = split(reference, policy=True), split(answer)
    if not facts or not claims:
        raise ValueError("Each input needs at least one statement.")
    if len(claims) > 50 or len(facts) > 1000:
        raise ValueError("Choose a shorter section with at most 1,000 policy statements and 50 claims.")

    results, covered = [], set()
    for claim in claims:
        verdict, fact, method, reason = decide(claim, facts)
        if verdict == "supported":
            covered.add(fact.key)
        evidence = fact if verdict != "unsupported" else None
        # Browser string positions count UTF-16 code units, including emoji.
        def position(index):
            return len(reference[:index].encode("utf-16-le")) // 2

        results.append(dict(
            claim=claim.text, verdict=verdict, method=method, reason=reason,
            evidence=evidence.text if evidence else None,
            closest=fact.text if fact and not evidence else None,
            start=position(evidence.start) if evidence else None,
            end=position(evidence.end) if evidence else None,
        ))
    missing = [f.text for f in facts if f.required and f.key not in covered]
    return dict(results=results, missing=missing, engine=ENGINE)
