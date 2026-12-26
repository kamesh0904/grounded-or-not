"""Split policy and answer text, keeping the original spans for the web UI."""
from dataclasses import dataclass
import re

CONDITION = re.compile(r"\b(if|unless|when|only|provided|except|until|subject to|limited to)\b", re.I)
NUMBER = re.compile(r"[$€£₹]?\d+(?:\.\d+)?%?")
STOP = set("a an the to in of for or on at by and is are be it this you your we can may must do not no".split())
CARDINALS = ("zero one two three four five six seven eight nine ten eleven twelve "
             "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
QUANTITIES = {word: str(i) for i, word in enumerate(CARDINALS)}
UNITS = {"year": (12, "months"), "week": (7, "days"), "hour": (60, "minutes")}


def quantities(s):
    """Convert simple, whole durations. Never equate a month with 30 days."""
    def duration(m):
        factor, unit = UNITS[m[2]]
        return f"{int(m[1]) * factor} {unit}"

    s = re.sub(r"\b[a-z]+\b", lambda m: QUANTITIES.get(m[0], m[0]), s)
    # Treat "two-week" as "2 week" before converting to days.
    s = re.sub(r"(?<=\d)-(?=(?:minute|hour|day|week|month|year)\b)", " ", s)
    s = re.sub(r"(?<![\d.])\b(\d{1,6}) (year|week|hour)s?\b", duration, s)
    s = re.sub(r"\b(\d+) (day|minute|month)s?\b", r"\1 \2s", s)
    return re.sub(r"\b(\d+(?:\.\d+)?) (?:us )?dollars?\b", r"$\1", s)


def normalize(text):
    s = text.lower().replace("’", "'").replace("–", "-").strip(" .!")
    s = re.sub(r"\b(can't|cannot)\b", "can not", s).replace("won't", "will not")
    s = re.sub(r"\b(is|are|do|does|must)n't\b", r"\1 not", s)
    # Keep decimal points, but make 1,500.00 and 1500 comparable.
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
    """text is the original quote. meaning can include an implied subject."""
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
    # Splitting "if X, you can do A and B" could lose the condition on B.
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


def split(text: str, policy: bool = False) -> list[Statement]:
    """A [required] marker applies to all statements on that policy line."""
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
            qualifier = re.match(r"(this (?:applies|offer|is|service)|only for|except for)\b", item.key)
            if grouped and qualifier and CONDITION.search(item.key):
                prev = grouped.pop()
                quote = text[prev.start:item.end]
                item = Statement(quote, prev.start, item.end, item.required or prev.required, quote)
            grouped.append(item)
        return grouped
    return items
