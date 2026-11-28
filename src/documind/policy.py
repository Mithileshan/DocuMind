"""Conservatively resolve versioned conflicts using explicit source headers."""

from datetime import date, datetime
import re

from .index import Hit


HEADER = re.compile(
    r"(?:^|[.;|]\s+)(Policy ID|Policy|Version|Effective(?: Date)?|Applicability|Applies to):"
    r"\s*([^;|]+?)(?=\.\s|\s*[;|]|$)",
    re.I,
)
DATE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|[A-Za-z]+ \d{1,2}, \d{4})\b")


def policy_key(text: str):
    names = {"policy": "policy id", "effective date": "effective", "applies to": "applicability"}
    fields = {}
    for name, value in HEADER.findall(text):
        key = names.get(name.casefold(), name.casefold())
        if key in fields:
            return None
        fields[key] = value.strip().rstrip(".")
    required = {"policy id", "version", "effective", "applicability"}
    if not required <= fields.keys() or not re.fullmatch(r"\d+(?:\.\d+)*", fields["version"]):
        return None
    try:
        effective = date.fromisoformat(fields["effective"])
    except ValueError:
        return None
    version = tuple(int(number) for number in fields["version"].split("."))
    return fields["policy id"].casefold(), fields["applicability"].casefold(), effective, version


def current_policy(question: str, candidates: list[Hit]) -> int | None:
    """Return the candidate index only for a same-scope, consistently versioned lineage."""
    keys = [policy_key(hit.chunk.text) for hit in candidates]
    if any(key is None for key in keys) or len({key[:2] for key in keys}) != 1:
        return None

    dates = DATE.findall(question)
    if len(dates) > 1:
        return None
    try:
        cutoff = date.today() if not dates else (
            date.fromisoformat(dates[0]) if dates[0][0].isdigit()
            else datetime.strptime(dates[0], "%B %d, %Y").date()
        )
    except ValueError:
        return None

    ordered = sorted(range(len(keys)), key=lambda i: keys[i][2])
    for previous, following in zip(ordered, ordered[1:]):
        if keys[previous][2] >= keys[following][2] or keys[previous][3] >= keys[following][3]:
            return None
    effective = [i for i in ordered if keys[i][2] <= cutoff]
    if not effective:
        return None
    version = re.search(r"\bversion\s+(\d+(?:\.\d+)*)\b", question, flags=re.I)
    if version:
        requested = tuple(int(number) for number in version[1].split("."))
        matches = [i for i in effective if keys[i][3] == requested]
        return matches[0] if matches and (not dates or matches[0] == effective[-1]) else None
    return effective[-1]

def applicability(text: str) -> set[str]:
    scopes = [
        value for name, value in HEADER.findall(text)
        if name.casefold() in {"applicability", "applies to"}
    ]
    if not scopes:
        scopes = re.findall(r"\bapplies to\s+([^.;|]+)", text, flags=re.I)
    if len(scopes) != 1:
        return set()
    return set(re.findall(r"[a-z0-9-]+", scopes[0].casefold()))


def scoped_policy(question: str, candidates: list[Hit]) -> int | None:
    scopes = [applicability(hit.chunk.text) for hit in candidates]
    if not all(scopes):
        return None
    question_terms = set(re.findall(r"[a-z0-9-]+", question.casefold()))
    matching = []
    for i, scope in enumerate(scopes):
        others = set().union(*(other for j, other in enumerate(scopes) if j != i))
        distinguishing = scope - others
        if distinguishing and distinguishing <= question_terms:
            matching.append(i)
    return matching[0] if len(matching) == 1 else None


VALUE = re.compile(r"\b(?:[a-z]+-\d+[a-z0-9-]*|\d+(?:[.:,-]\d+)*)\b", re.I)


def implicit_numeric_conflicts(question: str, selected: list) -> list:
    """Catch parallel assertions whose incompatible values were labeled as ordinary quotes."""
    from itertools import combinations

    question_terms = set(re.findall(r"[a-z0-9-]+", question.casefold()))
    conflicts = []
    for left, right in combinations(selected, 2):
        a, b = (item[1]["excerpt"].casefold() for item in (left, right))
        values_a, values_b = VALUE.findall(a), VALUE.findall(b)
        if len(values_a) != 1 or len(values_b) != 1 or values_a == values_b:
            continue
        words_a, words_b = (VALUE.sub(" placeholdvalue ", text).split() for text in (a, b))
        if len(words_a) != len(words_b) or len(words_a) < 5:
            continue
        differences = [(x, y) for x, y in zip(words_a, words_b) if x != y]
        if len(differences) > 1 or any(set(pair) & question_terms for pair in differences):
            continue
        conflicts.append([left, right])
    return conflicts
