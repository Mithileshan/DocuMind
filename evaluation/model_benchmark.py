"""Run the isolated model comparison against a loopback llama.cpp endpoint."""

import argparse
import json
import math
from pathlib import Path
import re
from statistics import median
from time import perf_counter
from urllib.error import URLError
from urllib.request import Request, urlopen

INSTRUCTION = """Use only these document excerpts. Answer a question with the shortest exact value or phrase possible, including calculations if fully supported. Cite every necessary excerpt ID and no others. If the requested fact cannot be determined, abstain even if a related fact is present.
Return only one JSON object, with exactly these keys: status, answer, citations.
For a supported answer use status "answered", a short answer string, and an array of excerpt IDs.
For abstention use status "insufficient_evidence", an empty string, and an empty array."""

def normalized(value):
    value = re.sub(r"[\s.,]+$", "", " ".join(value.casefold().split()))
    numbers = {"two": "2", "three": "3", "four": "4", "five": "5", "eight": "8",
               "nine": "9", "twelve": "12", "sixteen": "16", "twenty": "20", "thirty": "30"}
    return re.sub(r"\b(" + "|".join(numbers) + r")\b", lambda m: numbers[m[0]], value)

def grade(content, case, docs):
    category, _, expected, supporting = case
    try:
        obj = json.loads(content)
        status, answer, citations = (obj[key] for key in ("status", "answer", "citations"))
        structured = (
            set(obj) == {"status", "answer", "citations"}
            and status in {"answered", "insufficient_evidence"} and isinstance(answer, str)
            and isinstance(citations, list) and all(isinstance(item, str) for item in citations)
            and ((status == "answered" and bool(answer.strip()) and bool(citations))
                 or (status == "insufficient_evidence" and answer == "" and not citations))
        )
    except (ValueError, KeyError, TypeError):
        return {"structured": False, "correct": False, "citations": False, "abstained": False,
                "unsupported_claim": False, "category": category}
    abstained = structured and status == "insufficient_evidence"
    correct = structured and status == "answered" and normalized(answer) in {normalized(v) for v in expected}
    cited = (correct and set(citations) == set(supporting) and len(citations) == len(set(citations))
             and set(citations) <= docs.keys())
    return {"structured": structured, "correct": correct, "citations": cited, "abstained": abstained,
            "unsupported_claim": structured and not abstained and not correct, "category": category}

def evaluate(url, model, fixture):
    context = "\n".join(f"[{key}] {value}" for key, value in fixture["documents"].items())
    rows = []
    for index, case in enumerate(fixture["questions"], 1):
        payload = {"model": model, "temperature": 0, "seed": 42, "max_tokens": 128, "messages": [
            {"role": "system", "content": INSTRUCTION},
            {"role": "user", "content": f"Documents:\n{context}\n\nQuestion: {case[1]}"},
        ]}
        started = perf_counter()
        request = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=75) as response:
                body = json.load(response)
            content = body["choices"][0]["message"]["content"] or ""
            row = grade(content, case, fixture["documents"])
            row.update(response=content, usage=body.get("usage") or {})
        except (URLError, TimeoutError, KeyError, ValueError, IndexError) as exc:
            row = grade("", case, fixture["documents"])
            row["error"] = type(exc).__name__
        row.update(id=index, elapsed_ms=round((perf_counter() - started) * 1000, 2))
        rows.append(row)
    return {"model": model, "summary": summarize(rows), "rows": rows}


def summarize(rows):
    supported = [r for r in rows if r["category"] != "unsupported"]
    unsupported = [r for r in rows if r["category"] == "unsupported"]
    times = sorted(r["elapsed_ms"] for r in rows if "error" not in r)
    summary = {
        "answer": sum(r["correct"] for r in supported) / len(supported),
        "citation": sum(r["citations"] for r in supported) / len(supported),
        "abstention": sum(r["abstained"] for r in unsupported) / len(unsupported),
        "structured": sum(r["structured"] for r in rows) / len(rows),
        "hallucination_proxy": sum(r["unsupported_claim"] for r in rows) / len(rows),
        "errors": len(rows) - len(times),
        "p50_ms": round(median(times), 2) if times else None,
        "p95_ms": times[math.ceil(.95 * len(times)) - 1] if times else None,
        "tokens": {key: sum(r.get("usage", {}).get(key, 0) for r in rows)
                   for key in ("prompt_tokens", "completion_tokens", "total_tokens")},
    }
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18081)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    fixture = json.loads(Path(__file__).with_name("model_questions.json").read_text(encoding="utf-8"))
    result = evaluate(f"http://127.0.0.1:{args.port}/v1/chat/completions", args.model, fixture)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"]))

if __name__ == "__main__":
    main()
