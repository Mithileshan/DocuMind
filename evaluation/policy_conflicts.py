"""Run the independently labeled conflict cases against DocuMind."""

import json
from pathlib import Path

from documind.index import LocalMiniLM
from documind.service import DocuMindService, Settings
from .retrieval import build_index


def main():
    work = Path(".runtime/policy-conflicts")
    work.mkdir(parents=True, exist_ok=True)
    fixture = json.loads(Path(__file__).with_name("policy_conflict_cases.json").read_bytes())
    settings = Settings.from_environment()
    index, _ = build_index(fixture, LocalMiniLM(settings.model_cache), work, 100, 20)
    service = DocuMindService(settings, index=index)
    rows = []
    for case in fixture["queries"]:
        result = service.query(case["question"], 3)
        expected = case["expected"]
        sources = {item["filename"] for item in result["citations"]}
        if expected.get("conflicting_sources"):
            facts = " ".join(item["excerpt"] for item in result["citations"]).casefold()
            passed = (
                result["status"] == "clarification_required"
                and sources == set(expected["conflicting_sources"])
                and all(atom.casefold() in facts for atom in expected["conflicting_facts"])
                and result["answer"].endswith("?")
            )
        else:
            passed = (
                result["status"] == expected["status"]
                and bool(sources) and sources <= set(expected["supporting_sources"])
                and all(atom.casefold() in result["answer"].casefold() for atom in expected["facts"])
            )
        rows.append({"case": case["id"], "passed": passed, "result": result})
        (work / "results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
        print(case["id"], "PASS" if passed else "FAIL", flush=True)


if __name__ == "__main__":
    main()
