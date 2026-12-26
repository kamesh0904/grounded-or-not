"""Compare short English support answers with policy passages."""
from dataclasses import dataclass
import re

from model import Scores, infer
from statements import CONDITION, NUMBER, Statement, split

ENGINE = "Policy rules + DeBERTa NLI"
BOUND = re.compile(r"\b(up to|at least|at most|over|under|more than|less than|minimum|maximum)\b")
# Silence about another option is not a denial. For model-based conflicts
# require a restriction, obligation or exclusion in one of the two texts.
RESTRICTION = re.compile(
    r"\b(not|never|no|without|only|must|requires?|required|necessary|mandatory|optional|"
    r"prohibited|forbidden|unavailable|exclud(?:e[ds]?|ing)|banned|limited to|before|after|"
    r"closed|closes?|ends?|expires?|denied|refused|at most|at least|exactly)\b"
)
MISSING_CONDITION = "The policy includes a condition that the answer may have dropped."

# Heuristics for short policies, not calibrated probabilities of correctness.
# Limit CPU work and demand stronger evidence for pairs with little word overlap.
MAX_CANDIDATES = 4
MIN_OVERLAP = 0.20
MIN_LOW_OVERLAP_SCORE = 0.98
MIN_SUPPORT = 0.90
MIN_PARAPHRASE = 0.75
MIN_CONFLICT = 0.88
MIN_REVERSE_CONFLICT = 0.80
MIN_ALIGNED_SUPPORT = 0.96

# Context should change the outcome only when the candidate is essential.
CONTEXT_RADIUS = 3
MIN_REVERSE_SUPPORT = 0.95
MIN_CONTEXT_SUPPORT = 0.97
LOW_SCORE = 0.10


@dataclass
class Match:
    verdict: str
    fact: Statement
    score: float
    reason: str


def rule_conflict(claim, fact):
    """Catch a single flipped negation or a changed value in identical wording."""
    def positive(s):
        return re.sub(r"\b(is|are|do|does|can|will|may|must) not ", r"\1 ", s)

    if positive(claim.key) == fact.key or positive(fact.key) == claim.key:
        return "The claim reverses a policy statement."
    one_value = len(claim.numbers) == len(fact.numbers) == 1
    if one_value and claim.numbers != fact.numbers and not BOUND.search(claim.key):
        lhs, rhs = (re.sub(r"\d+(?:\.\d+)?", "#", s) for s in (claim.key, fact.key))
        # A changed count can also change the final noun from singular to plural.
        if lhs == rhs or ("1" in claim.numbers + fact.numbers and (lhs + "s" == rhs or rhs + "s" == lhs)):
            return "The stated value differs from the policy."


def risk(claim, fact):
    """Preserve details that a language model can overlook."""
    if claim.numbers != fact.numbers:
        return "The amounts or limits don't match."
    if ("business days" in claim.key) != ("business days" in fact.key):
        return "Check the difference between business days and days."
    eligibility = (r"\b(annual|premium|new|returning|paid|registered|active|eligible|verified|pro) "
                   r"(members?|customers?|users?|accounts?|clients?)\b")
    if claim.words < fact.words and re.search(eligibility, fact.key):
        return "The answer may omit an eligibility restriction."
    if "may" in fact.key.split() and "will" in claim.key.split():
        return "The answer makes a stronger promise than the policy."
    if sorted(claim.key.split()) == sorted(fact.key.split()):
        return "The same words in a different order may reverse the meaning."
    # An offer through one channel doesn't rule out offering a second channel.
    channels = {"phone", "email", "chat", "sms", "online", "mail"}
    offered, claimed = fact.words & channels, claim.words & channels
    if "only" not in fact.key.split() and offered and claimed and offered != claimed:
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
    """Look for shared roots like ship / shipping, allowing one for exclusive terms."""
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
    return (infer(fact.key, aligned).entailment >= MIN_ALIGNED_SUPPORT
            and infer(aligned, fact.key).entailment >= MIN_SUPPORT)


def overlap(claim: Statement, fact: Statement) -> float:
    """Jaccard similarity ranks passages. Shared words alone cannot prove a claim."""
    return len(claim.words & fact.words) / max(1, len(claim.words | fact.words))


def supports(claim, fact, similarity, scores: Scores):
    if scores.entailment >= MIN_SUPPORT:
        return similarity > 0 or scores.entailment >= MIN_LOW_OVERLAP_SCORE
    # Reverse inference can corroborate a borderline paraphrase, never prove it alone.
    return (scores.entailment >= MIN_PARAPHRASE and similarity >= MIN_OVERLAP
            and infer(claim.meaning, fact.meaning).entailment >= MIN_SUPPORT)


def contradicts(claim, fact, similarity, scores: Scores):
    if scores.contradiction < MIN_CONFLICT or not scoped_conflict(claim, fact):
        return False
    if similarity < MIN_OVERLAP:
        if scores.contradiction < MIN_LOW_OVERLAP_SCORE or not related(claim, fact):
            return False
    return infer(claim.meaning, fact.meaning).contradiction >= MIN_REVERSE_CONFLICT


def evaluate_candidates(claim, candidates):
    """Collect model decisions and passages worth a second look in context."""
    matches, contextual = [], []
    for fact in candidates:
        if len(fact.meaning) + len(claim.meaning) > 1200:
            continue
        similarity = overlap(claim, fact)
        concern = risk(claim, fact)
        # "Only members" can contradict "anyone" even if the condition is missing.
        exclusive = concern == MISSING_CONDITION and "only" in fact.key.split()
        if concern and not exclusive:
            if similarity >= MIN_OVERLAP and changed_value(claim, fact):
                matches.append(Match("contradicted", fact, 1.0, "The same policy term has a different value."))
            continue

        scores = infer(fact.meaning, claim.meaning)
        if not concern and supports(claim, fact, similarity, scores):
            matches.append(Match("supported", fact, scores.entailment,
                                 "The model finds the same meaning in this passage."))
        elif contradicts(claim, fact, similarity, scores):
            matches.append(Match("contradicted", fact, scores.contradiction,
                                 "The model finds a conflict with this passage."))
        elif not concern and similarity >= MIN_OVERLAP and scores.contradiction < LOW_SCORE:
            contextual.append(fact)
    return matches, contextual


def contextual_match(claim, fact, facts):
    """Recheck a possible paraphrase when nearby sentences supply context."""
    index = facts.index(fact)
    window = facts[max(0, index - CONTEXT_RADIUS):index + CONTEXT_RADIUS + 1]
    context = " ".join(item.meaning for item in window)
    if len(window) == 1 or len(context) > 900:
        return False
    if infer(claim.meaning, fact.meaning).entailment < MIN_REVERSE_SUPPORT:
        return False
    # Remove the candidate and check that the rest cannot explain the claim alone.
    rest = " ".join(item.meaning for item in window if item is not fact)
    return (infer(context, claim.meaning).entailment >= MIN_CONTEXT_SUPPORT
            and infer(rest, claim.meaning).entailment < LOW_SCORE)


def decide(claim: Statement, facts: list[Statement]):
    """Prefer explicit wording and rule conflicts before consulting the model."""
    for fact in facts:
        if claim.key == fact.key:
            return "supported", fact, "rules", "Matches the policy wording."
    for fact in facts:
        reason = rule_conflict(claim, fact)
        if reason:
            return "contradicted", fact, "rules", reason

    ranked = sorted(facts, key=lambda fact: overlap(claim, fact), reverse=True)
    candidates = ranked[:MAX_CANDIDATES]
    matches, contextual = evaluate_candidates(claim, candidates)
    nearest = candidates[0] if overlap(claim, candidates[0]) else None
    if matches:
        if len({match.verdict for match in matches}) > 1:
            return "unsupported", nearest, "review", "The passages disagree. Review the policy manually."
        best = max(matches, key=lambda match: match.score)
        return best.verdict, best.fact, "model", best.reason

    for fact in contextual:
        if contextual_match(claim, fact, facts):
            return "supported", fact, "context", "This passage supports the claim with the surrounding text."
    warning = risk(claim, nearest) if nearest else None
    return "unsupported", nearest, "review", warning or "No clear evidence found in the reference."


def browser_position(reference, index):
    """Browser string positions count UTF-16 code units, including emoji."""
    return len(reference[:index].encode("utf-16-le")) // 2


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
        results.append(dict(
            claim=claim.text, verdict=verdict, method=method, reason=reason,
            evidence=evidence.text if evidence else None,
            closest=fact.text if fact and not evidence else None,
            start=browser_position(reference, evidence.start) if evidence else None,
            end=browser_position(reference, evidence.end) if evidence else None,
        ))
    missing = [f.text for f in facts if f.required and f.key not in covered]
    return dict(results=results, missing=missing, engine=ENGINE)
