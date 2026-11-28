"""Qualify source spans against a question before generation."""
from dataclasses import dataclass
import re

from .index import Hit
from .retrieval import terms


NUMBER = r"(?:\d+(?:[.,]\d+)*|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?)"
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
WEEKDAYS = "Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"
DURATION = rf"\b{NUMBER}\s+(?:(?:business|calendar|working)\s+)?(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b"
QUANTITY = rf"\b(?:{NUMBER}\s+[a-z]{{2,20}}|(?:maximum|minimum|limit|cap|capacity|count|threshold)\s+(?:is\s+|of\s+|at\s+)?{NUMBER})\b"
ACTIONS = set("""
access allocate approve assign charge certify check collect contact deadline delete disclose enroll
expire grant handle issue manage notify publish refresh renew report request retention return review route
schedule sign store submit train transfer verify withdraw
""".split())
VALUES = {
    "email": r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b",
    "phone": r"(?<!\d)(?:\+?\d{1,3}[- .]?)?(?:\(\d{3}\)|\d{3})[- .]?\d{3}[- .]\d{4}\b|\b(?:extension|ext\.?)\s+(\d{2,6})\b",
    "party": r"\b(?:supervisor|manager|coordinator|director|administrator|officer|lead|owner)\b|(?-i:\b[A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+){1,4}\b)",
    "size": rf"\b{NUMBER}\s*(?:[kmgt]i?b|bytes?|kilobytes?|megabytes?|gigabytes?|terabytes?)\b",
    "weight": rf"\b{NUMBER}\s*(?:kg|g|lbs?|oz|kilograms?|grams?|pounds?|ounces?)\b",
    "frequency": rf"\b(?:hourly|daily|weekly|monthly|quarterly|annually|yearly|(?:once|twice|{NUMBER} times) per \w+|every (?:{NUMBER}\s+)?(?:day|week|month|year)s?)\b",
    "duration": DURATION,
    "quantity": QUANTITY,
    "date": rf"\b(?:(?:{MONTHS})\s+\d{{1,2}}|\d{{1,2}}\s+(?:{MONTHS})|\d{{4}}-\d{{2}}-\d{{2}}|{WEEKDAYS})\b",
    "time": r"\b(?:[0-2]?\d:[0-5]\d(?:\s*[ap]m)?|\d{1,2}\s*[ap]m|noon|midnight)\b",
    "fee": rf"(?:[$€£]\s*{NUMBER}|\b{NUMBER}\s+(?:dollars?|euros?|pounds?)\b|\b(?:no fee|free of charge)\b)",
    "code": r"\b(?:code|pin|passcode|identifier|combination)(?:\s+(?:value|number))?\s*(?:is\s+|[:=]\s*)([a-z]{1,8}[-_]\d+|\d{2,12})\b",
    "color": r"\b(?:black|white|gray|grey|red|orange|yellow|green|blue|purple|brown|pink|silver|gold)\b",
    "instructor": r"(?-i:\b(?:taught|led|facilitated) by ([A-Z][a-z]+(?: [A-Z][a-z]+){1,3})\b|\b(?:Instructor|Facilitator|Teacher):? ([A-Z][a-z]+(?: [A-Z][a-z]+){1,3})\b|\b([A-Z][a-z]+(?: [A-Z][a-z]+){1,3}) (?:teaches|leads|instructs)\b)",
    "binary": r"\b(?:allowed|prohibited|permitted|forbidden|must|may|cannot|required|can|eligible)\b",
}
ID = re.compile(r"\b[a-z]{1,12}[-_]\d{1,12}\b", re.I)
FACETS = (
    ("day", "night"), ("weekday", "weekend"), ("weekdays", "weekends"),
    ("full-time", "part-time"), ("domestic", "international"),
    ("standard", "expedited"), ("remote", "on-site"),
)
SCOPE = {item for pair in FACETS for item in pair} - {"day", "standard"}
GENERIC = set("actual another apply available become business calendar cutoff date fee get give long much need numeric please put receive related show time use value".split())
ALIASES = {
    "approve": {"approval", "authorized", "authorizes", "authorize", "approved"},
    "benefit": {"benefits"},
    "collect": {"pickup", "picked", "obtain"},
    "expire": {"expiration", "expiry"},
    "fee": {"charge", "cost", "price"},
    "grant": {"provide", "grants"},
    "permission": {"allow", "allowed", "permit", "permitted", "prohibit", "prohibited", "forbidden"},
    "refresh": {"update", "updated"},
    "renew": {"renewal", "renewed"},
    "route": {"send", "forward"},
    "communications": {"comms", "communication"},
    "deadline": {"close", "cutoff", "closing"},
    "delete": {"erase", "remove"},
    "employee": {"staff", "worker"},
    "enrollment": {"enroll", "signup", "registration", "register"},
    "instruction": {"instructor", "teach", "training", "workshop"},
    "laptop": {"notebook"},
    "loan": {"loaner", "borrow", "temporary"},
    "monitor": {"display", "screen"},
    "retention": {"retain", "keep"},
    "vacation": {"holiday", "leave"},
    "wireless": {"wi-fi", "wifi"},
}


def stem(token: str) -> str:
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 5 and token.endswith("ed"):
        return token[:-2]
    if len(token) > 6 and token.endswith("ing"):
        return token[:-3]
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


SYNONYMS = {
    stem(word): stem(canonical)
    for canonical, aliases in ALIASES.items()
    for word in {canonical, *aliases}
}


def keywords(text: str) -> set[str]:
    text = re.sub(r"\b(?:sign up|pick up|turn in)\b", lambda match: {
        "sign up": "signup", "pick up": "pickup", "turn in": "return",
    }[match[0]], text.casefold())
    return {SYNONYMS.get(stem(token), stem(token)) for token in terms(text)} - GENERIC


def split_question(question: str) -> list[str]:
    parts = re.split(r"(?<=\?)\s+|\s+(?:and|also)\s+(?=(?:who|what|where|when|which|how)\b)", question, flags=re.I)
    if len(parts) > 1:
        return parts if len(parts) <= 4 else []
    for left, right in FACETS:
        pattern = rf"\b{left}\s+and\s+{right}\b|\b{right}\s+and\s+{left}\b"
        if re.search(pattern, question, re.I):
            return [re.sub(pattern, item, question, flags=re.I) for item in (left, right)]
    shared = re.fullmatch(
        r"((?:what|which)\s+(?:is|are)\s+)(.+?)\s+and\s+(.+?)\s+((?:of|for)\s+[^?]+)\??",
        question, re.I,
    )
    if shared:
        prefix, first, second, topic = shared.groups()
        fields = [field.strip() for field in first.split(",") if field.strip()] + [second]
        return [f"{prefix}{field} {topic}?" for field in fields] if len(fields) <= 4 else []
    return parts


@dataclass(frozen=True)
class Requirement:
    kind: str
    anchors: frozenset[str]
    scope: frozenset[str]
    pattern: str = ""
    action: str = ""
    focus: frozenset[str] = frozenset()
    actions: frozenset[str] = frozenset()


def classify(question: str) -> Requirement:
    text = question.casefold().replace("’", "'").replace("what's", "what is")
    anchors = frozenset(keywords(text))
    scope = set(terms(text)) & SCOPE
    if re.search(r"\bday (?:shift|access|warehouse|staff|permit)\b", text):
        scope.add("day")
    scope = frozenset(stem(word) for word in scope)
    field = re.match(
        r"(?:what|which)\s+(?:(?:is|are)\s+(?:the\s+)?)?(.+?)\s+(?:of|for|does|do|can)\s+",
        text,
    )
    focus = frozenset(keywords(field[1])) if field else frozenset()
    actions = anchors & ACTIONS
    if actions - {"access", "check", "issue", "request"}:
        actions -= {"access", "check", "issue", "request"}
    actions = frozenset(actions)

    def rule(kind: str, pattern: str = "", action: str = "") -> Requirement:
        return Requirement(kind, anchors, scope, pattern, action, focus, actions)

    count = re.match(r"how many\s+(.+?)(?:\s+(?:do|does|did|are|is|can|may|must|should|before|after|will|of|can)\b|\?|$)", text)
    if count:
        unit_words = re.findall(r"[a-z-]+", count[1])
        if unit_words:
            unit = re.escape(stem(unit_words[-1]))
            return rule("count", rf"\b{NUMBER}\s+(?:[\w-]+\s+){{0,2}}{unit}(?:s|es)?\b")
    if re.match(r"how (?:long|much time)\b", text):
        return rule("duration", DURATION)
    if re.search(r"\b(?:date|deadline|cutoff)\b", text):
        kind = "date"
    elif re.search(r"\b(?:what time|time of day|opening hours|operating hours)\b", text) or (
        text.startswith("when ") and re.search(r"\b(?:open|available|staffed|close)\b", text)
    ):
        action = re.search(r"\b(?:refresh|update|begin|start|end|open|close|depart|arrive)\w*\b", text)
        return rule("time", VALUES["time"], next(iter(keywords(action[0])), "") if action else "")
    elif re.search(r"\b(?:email address|e-mail address|email inbox)\b", text):
        kind = "email"
    elif re.search(r"\b(?:phone number|telephone number|extension|dial)\b", text):
        kind = "phone"
    elif re.search(r"\b(?:retention period|processing window|lead time|turnaround time|duration)\b", text):
        kind = "duration"
    elif re.search(r"\b(?:file size|storage size|storage quota)\b", text):
        kind = "size"
    elif re.search(r"\b(?:weight capacity|weight limit|maximum weight)\b", text):
        kind = "weight"
    elif re.search(r"\b(?:how often|frequency)\b", text):
        kind = "frequency"
    elif re.search(r"\b(?:fee|price|cost|charge)\b", text) and not text.startswith("where"):
        kind = "fee"
    elif re.match(r"(?:what is|which is)\b", text) and re.search(r"\b(?:code|pin|passcode|combination|identifier)\b", text):
        kind = "code"
    elif re.search(r"\bcolou?rs?\b", text):
        kind = "color"
    elif re.search(r"\b(?:who teaches|instructor|facilitator|trainer)\b", text):
        kind = "instructor"
    elif re.match(r"who\b|(?:what|which)\s+(?:person|team|group|department|manager|role|office|organization)\b", text):
        kind = "party"
    elif re.match(r"(?:what|which)\b", text) and re.search(r"\b(?:capacity|maximum|minimum|limit|threshold|quantity|number of)\b", text):
        kind = "quantity"
    elif re.match(r"(?:is|are|can|may|do|does|must)\b", text):
        kind = "binary"
    else:
        kind = "open"
    return rule(kind, VALUES.get(kind, ""))


@dataclass(frozen=True)
class Evidence:
    hit: Hit
    span: str
    values: tuple[str, ...]
    requirement: Requirement

    def supports(self, quote: str) -> bool:
        if quote not in self.span:
            return False
        if self.requirement.kind == "binary" and len(keywords(quote)) < 2:
            return False
        if self.values:
            return any(value.casefold() in quote.casefold() for value in self.values)
        return bool(keywords(quote) - self.requirement.anchors)


def candidate_spans(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    spans = []
    for i, sentence in enumerate(sentences):
        if i and re.match(r"(?:it|they|this|these|those)\b", sentence, re.I):
            spans.append(f"{sentences[i - 1]} {sentence}")
        spans.append(sentence)
    return spans


def qualify(question: str, hits: list[Hit]) -> list[Evidence]:
    rule = classify(question)
    identifiers = set(ID.findall(question.casefold()))
    ranked = []
    seen = set()
    for hit in hits:
        for span in candidate_spans(hit.chunk.text):
            if span in seen:
                continue
            span_terms = keywords(span)
            scope_terms = {stem(token) for token in terms(span)}
            if (
                not rule.scope <= scope_terms
                or (rule.action and rule.action not in span_terms)
                or (rule.actions and not rule.actions & span_terms)
                or (rule.kind in {"open", "binary"} and rule.focus and not rule.focus & span_terms)
                or not identifiers <= set(ID.findall(span.casefold()))
            ):
                continue
            matched = len(rule.anchors & span_terms)
            needed = min(len(rule.anchors), 2)
            if not matched or matched < needed:
                continue
            values = ()
            if rule.pattern:
                values = tuple(
                    next((value for value in match.groups() if value), match[0])
                    for match in re.finditer(rule.pattern, span, re.I)
                )
                if not values:
                    continue
            if rule.kind == "binary" and matched < 0.75 * len(rule.anchors):
                continue
            if rule.kind == "open" and not span_terms - rule.anchors:
                continue
            seen.add(span)
            ranked.append((matched, Evidence(hit, span, values, rule)))
    ranked.sort(key=lambda item: (-item[0], item[1].hit.rank))
    if ranked and rule.kind not in {"open", "binary", "instructor"}:
        strongest = ranked[0][0]
        alternatives = {frozenset(v.casefold() for v in item.values) for match, item in ranked if match == strongest}
        if len(alternatives) > 1:
            return []
    return [item for _, item in ranked[:8]]
