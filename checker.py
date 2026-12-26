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
    r"\b(not|never|no|without|only|must|requires?|required|necessary|mandatory|optional|"
    r"prohibited|forbidden|unavailable|exclud(?:e[ds]?|ing)|banned|limited to|before|after|"
    r"closed|closes?|ends?|expires?|denied|refused|at most|at least|exactly)\b"
)
NUMBER = re.compile(r"[$€£₹]?\d+(?:\.\d+)?%?")
STOP = set("a an the to in of for or on at by and is are be it this you your we can may must do not no".split())
CARDINALS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
QUANTITIES = {word: str(i) for i, word in enumerate(CARDINALS)}
UNITS = {"year": (12, "months"), "week": (7, "days"), "hour": (60, "minutes")}
MISSING_CONDITION = "The policy includes a condition that the answer may have dropped."


def quantities(s):
    """Convert simple, whole durations. Never equate a month with 30 days."""
    def duration(m):
        factor, unit = UNITS[m[2]]
        return f"{int(m[1]) * factor} {unit}"

    s = re.sub(r"\b[a-z]+\b", lambda m: QUANTITIES.get(m[0], m[0]), s)
    s = re.sub(r"(?<=\d)-(?=(?:minute|hour|day|week|month|year)\b)", " ", s)
    s = re.sub(r"(?<![\d.])\b(\d{1,6}) (year|week|hour)s?\b", duration, s)
    s = re.sub(r"\b(\d+) (day|minute|month)s?\b", r"\1 \2s", s)
    return re.sub(r"\b(\d+(?:\.\d+)?) (?:us )?dollars?\b", r"$\1", s)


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
    return quantities(" ".join(s.replace(",", " ").split()))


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
    if len(a.numbers) == len(b.numbers) == 1 and a.numbers != b.numbers and not BOUND.search(a.key):
        lhs, rhs = (re.sub(r"\d+(?:\.\d+)?", "#", s) for s in (a.key, b.key))
        # A changed count can also change the final noun from singular to plural.
        if lhs == rhs or ("1" in a.numbers + b.numbers and (lhs + "s" == rhs or rhs + "s" == lhs)):
            return "The stated value differs from the policy."


def risk(claim, fact):
    """Preserve details that a language model can overlook."""
    if claim.numbers != fact.numbers:
        return "The amounts or limits don't match."
    if ("business days" in claim.key) != ("business days" in fact.key):
        return "Check the difference between business days and days."
    if re.search(r"\b(annual|premium|new|returning|paid|registered|active|eligible|verified|pro) (members?|customers?|users?|accounts?|clients?)\b", fact.key):
        if claim.words < fact.words:
            return "The answer may omit an eligibility restriction."
    if "may" in fact.key.split() and "will" in claim.key.split():
        return "The answer makes a stronger promise than the policy."
    if sorted(claim.key.split()) == sorted(fact.key.split()):
        return "The same words in a different order may reverse the meaning."
    # An offer through one channel doesn't rule out offering a second channel.
    channels = {"phone", "email", "chat", "sms", "online", "mail"}
    if ("only" not in fact.key.split() and fact.words & channels and claim.words & channels
            and fact.words & channels != claim.words & channels):
        return "The policy describes a different channel."
    if CONDITION.search(fact.key) and not CONDITION.search(claim.key):
        return MISSING_CONDITION


def scoped_conflict(claim, fact):
    """Do the restrictions address this claim, or a different operation?"""
    if not (RESTRICTION.search(fact.key) or RESTRICTION.search(claim.key)):
        return False
    # In "may view files but cannot delete them", the ban concerns deletion.
    banned = re.search(r"\bbut (?:can|may|must|will) not (\w+)", fact.key)
    return not banned or banned[1] in claim.words


def related(claim, fact):
    """Low lexical overlap requires two shared roots, e.g. ship / shipping."""
    def stems(s):
        words = (re.sub(r"(ing|ed|ly|s)$", "", w) for w in s.words if len(w) > 3)
        return {re.sub(r"(.)\1$", r"\1", w) for w in words}
    shared = stems(claim) & stems(fact)
    return len(shared) >= 2 or (bool(shared) and "only" in fact.key.split())


def changed_value(claim, fact):
    """Check a paraphrased price or duration by substituting the policy value."""
    if len(claim.numbers) != 1 or len(fact.numbers) != 1 or claim.numbers == fact.numbers:
        return False
    if any(BOUND.search(s) or CONDITION.search(s) for s in (claim.key, fact.key)):
        return False

    def unit(s):
        number = NUMBER.search(s)
        symbol = re.sub(r"[\d.]", "", number[0])
        duration = re.match(r" (business days?|days|minutes|months)\b", s[number.end():])
        return symbol or (duration[1] if duration else None)

    if not unit(fact.key) or unit(claim.key) != unit(fact.key):
        return False
    aligned = NUMBER.sub(fact.numbers[0], claim.key)
    return infer(fact.key, aligned)[1] >= 0.96 and infer(aligned, fact.key)[1] >= 0.90


def contextual_match(claim, fact, facts):
    """Recheck a possible paraphrase when nearby sentences supply context."""
    index = facts.index(fact)
    window = facts[max(0, index - 3):index + 4]
    context = " ".join(item.meaning for item in window)
    if len(window) == 1 or len(context) > 900:
        return False
    if infer(claim.meaning, fact.meaning)[1] < 0.95:
        return False
    # Require forward support in context, and verify the highlighted passage
    # actually matters by removing it and checking the remaining text.
    rest = " ".join(item.meaning for item in window if item is not fact)
    return infer(context, claim.meaning)[1] >= 0.97 and infer(rest, claim.meaning)[1] < 0.10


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
    contextual = []
    for fact in candidates:
        if len(fact.meaning) + len(claim.meaning) > 1200:
            continue
        concern = risk(claim, fact)
        exclusive = concern == MISSING_CONDITION and "only" in fact.key.split()
        if concern and not exclusive:
            if overlap(fact) >= 0.20 and changed_value(claim, fact):
                matches.append((1., "contradicted", fact, "The same policy term has a different value."))
            continue
        contradiction, entailment, _ = infer(fact.meaning, claim.meaning)
        # Reverse inference alone cannot establish support. Use it to check
        # borderline paraphrases and reject one-directional conflicts.
        similarity = overlap(fact)
        direct = entailment >= 0.90 and (similarity > 0 or entailment >= 0.98)
        paraphrase = (0.75 <= entailment < 0.90 and similarity >= 0.20
                      and infer(claim.meaning, fact.meaning)[1] >= 0.90)
        if not concern and (direct or paraphrase):
            matches.append((entailment, "supported", fact, "The model finds the same meaning in this passage."))
        elif (contradiction >= 0.88 and scoped_conflict(claim, fact)
              and (similarity >= 0.20 or (contradiction >= 0.98 and related(claim, fact)))
              and infer(claim.meaning, fact.meaning)[0] >= 0.80):
            matches.append((contradiction, "contradicted", fact, "The model finds a conflict with this passage."))
        elif not concern and similarity >= 0.20 and contradiction < 0.10:
            contextual.append(fact)
    if len({m[1] for m in matches}) == 1:
        _, verdict, fact, reason = max(matches, key=lambda m: m[0])
        return verdict, fact, "model", reason
    if matches:
        warning = "The passages disagree. Review the policy manually."
    else:
        for fact in contextual:
            if contextual_match(claim, fact, facts):
                return "supported", fact, "context", "This passage supports the claim with the surrounding text."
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
