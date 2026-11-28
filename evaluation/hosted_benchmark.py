"""Run the fixed, synthetic model benchmark on a verified free-tier provider."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from model_benchmark import INSTRUCTION, grade, summarize


MODELS = {
    "gpt-oss": ("openai/gpt-oss-120b", "GROQ_API_KEY", 512, "low", 10),
    "groq-qwen": ("qwen/qwen3.8-27b", "GROQ_API_KEY", 160, "none", 10),
    "gemini": ("gemini-3.1-flash-lite", "GEMINI_API_KEY", 384, "MINIMAL", 15),
}
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_for(candidate, key, prompt):
    model, _, output_limit, reasoning, _ = MODELS[candidate]
    headers = {"Content-Type": "application/json"}
    if candidate == "gemini":
        url = f"{GEMINI_URL}/{model}:generateContent"
        headers["x-goog-api-key"] = key
        body = {
            "systemInstruction": {"parts": [{"text": INSTRUCTION}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": output_limit,
                "thinkingConfig": {"thinkingLevel": reasoning},
            },
        }
    else:
        url = GROQ_URL
        headers["Authorization"] = f"Bearer {key}"
        body = {
            "model": model, "temperature": 0, "seed": 42,
            "max_completion_tokens": output_limit, "reasoning_effort": reasoning,
            "messages": [{"role": "system", "content": INSTRUCTION}, {"role": "user", "content": prompt}],
        }
    return Request(url, data=json.dumps(body).encode(), headers=headers)


def decode(candidate, body):
    if candidate == "gemini":
        result = body["candidates"][0]
        parts = result.get("content", {}).get("parts", [])
        usage = body.get("usageMetadata", {})
        return (
            "".join(part.get("text", "") for part in parts if not part.get("thought")),
            {
                "prompt_tokens": usage.get("promptTokenCount", 0),
                "completion_tokens": usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0),
                "total_tokens": usage.get("totalTokenCount", 0),
                "reasoning_tokens": usage.get("thoughtsTokenCount", 0),
            },
            result.get("finishReason"),
        )
    result = body["choices"][0]
    usage = body.get("usage") or {}
    details = usage.get("completion_tokens_details") or {}
    usage["reasoning_tokens"] = details.get("reasoning_tokens")
    return result["message"].get("content") or "", usage, result.get("finish_reason")


def run(candidate, key, fixture, output, resume=False):
    model, _, output_limit, reasoning, spacing = MODELS[candidate]
    opener = build_opener(NoRedirect)
    docs = fixture["documents"]
    context = "\n".join(f"[{identifier}] {text}" for identifier, text in docs.items())
    rows = []
    if resume:
        prior = json.loads(output.read_text(encoding="utf-8"))
        rows = prior["rows"]
        if (
            prior["complete"] or prior["model"] != model or prior["output_limit"] != output_limit
            or prior["reasoning"] != reasoning or not 0 <= len(rows) < len(fixture["questions"])
            or prior["failure"] != f"HTTP 503 on question {len(rows) + 1}"
            or [row["id"] for row in rows] != list(range(1, len(rows) + 1))
        ):
            raise ValueError("Only a matching run stopped by HTTP 503 can be resumed.")

    def save(complete, failure=None):
        result = {
            "model": model, "output_limit": output_limit, "reasoning": reasoning,
            "complete": complete, "failure": failure, "rows": rows,
        }
        if complete:
            result["summary"] = summarize(rows)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result

    for index, case in enumerate(fixture["questions"][len(rows):], len(rows) + 1):
        request = request_for(candidate, key, f"Documents:\n{context}\n\nQuestion: {case[1]}")
        start = perf_counter()
        try:
            with opener.open(request, timeout=75) as response:
                body = json.load(response)
            content, usage, finish_reason = decode(candidate, body)
        except HTTPError as exc:
            return save(False, f"HTTP {exc.code} on question {index}")
        except (URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError) as exc:
            return save(False, f"{type(exc).__name__} on question {index}")
        row = grade(content, case, docs)
        row.update(id=index, response=content, usage=usage, finish_reason=finish_reason,
                   elapsed_ms=round((perf_counter() - start) * 1000, 2))
        rows.append(row)
        if index < len(fixture["questions"]):
            sleep(max(0, spacing - (perf_counter() - start)))

    return save(True)


def compare(root):
    paths = {
        "qwen3-4b-offline": root / ".runtime/model-benchmark/qwen3-nonthinking.json",
        **{candidate: root / ".runtime/hosted-benchmark" / f"{candidate}.json" for candidate in MODELS},
    }
    rows = {}
    pending = []
    for candidate, path in paths.items():
        if not path.exists():
            pending.append(candidate)
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        if not result.get("complete", True) or len(result["rows"]) != 30:
            pending.append(candidate)
            continue
        rows[candidate] = result["summary"]
    if rows:
        fastest = min(row["p50_ms"] for row in rows.values() if not row["errors"])
        for row in rows.values():
            latency = fastest / row["p50_ms"] if not row["errors"] else 0
            row["score"] = round(100 * (
                .30 * row["answer"] + .30 * row["abstention"] + .25 * row["citation"]
                + .10 * row["structured"] + .05 * latency
            ), 2)
            row["qualifies"] = (
                not row["errors"] and row["answer"] >= .90
                and row["abstention"] >= .90 and row["citation"] >= .95
            )
    print(json.dumps({"complete": rows, "pending": pending}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", nargs="?", choices=MODELS)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--confirmed-free-tier", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Resume an incomplete HTTP 503 run.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    if args.compare:
        if args.candidate:
            parser.error("--compare does not take a candidate.")
        compare(root)
        return
    if not args.candidate:
        parser.error("Select a candidate or use --compare.")
    if not args.confirmed_free_tier:
        parser.error("Confirm the provider account or project is on the free tier with no billing enabled.")
    _, variable, _, _, _ = MODELS[args.candidate]
    key = os.environ.get(variable, "").strip()
    if not key:
        parser.error(f"{variable} is missing.")
    fixture = json.loads((root / "evaluation/model_questions.json").read_text(encoding="utf-8"))
    folder = root / ".runtime" / "hosted-benchmark"
    folder.mkdir(parents=True, exist_ok=True)
    result = run(args.candidate, key, fixture, folder / f"{args.candidate}.json", resume=args.resume)
    if not result["complete"]:
        raise SystemExit(result["failure"])
    print(json.dumps(result["summary"]))


if __name__ == "__main__":
    main()
