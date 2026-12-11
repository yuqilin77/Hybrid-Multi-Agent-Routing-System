"""Measure how accurately the router parses intents and dates.

Run from the project root:  python -m evaluations.run_evaluation
Requires GEMINI_API_KEY to be set.
"""

import calendar
import json
import os
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents import orchestrator
from tools.calendar_store import parse_time
from tools.weather import resolve_day

HERE = os.path.dirname(__file__)
DATASET = os.path.join(HERE, "benchmark_dataset.json")
DATE_DATASET = os.path.join(HERE, "date_dataset.json")
RESULTS = os.path.join(HERE, "results.json")

# Short gap between calls. llm.generate() already retries rate limits,
# so no longer pacing is needed.
DELAY = 1


def run_action_eval():
    with open(DATASET) as f:
        cases = json.load(f)

    exact = 0  # predicted action sequence matches expected exactly
    records = []
    for c in cases:
        tasks = orchestrator.route(c["prompt"])
        # None means the router call failed; it must not count as "no task".
        predicted = None if tasks is None else [t["action"] for t in tasks]
        ok = predicted == c["expected"]
        exact += ok
        records.append({"prompt": c["prompt"], "expected": c["expected"],
                        "predicted": predicted, "pass": ok})
        print(f"[{'PASS' if ok else 'FAIL'}] {c['prompt']}")
        if not ok:
            print(f"        expected={c['expected']}  predicted={predicted}")
        time.sleep(DELAY)

    total = len(cases)
    print(f"\nExact-match accuracy: {exact}/{total} = {exact / total:.0%}")
    return {"accuracy": exact / total, "passed": exact, "total": total, "cases": records}


def expected_day(case, today):
    if "days_ahead" in case:
        return today + timedelta(days=case["days_ahead"])
    if "weekday" in case:
        target = list(calendar.day_name).index(case["weekday"])
        return today + timedelta(days=(target - today.weekday()) % 7)
    month, day = map(int, case["month_day"].split("-"))
    d = date(today.year, month, day)
    return d if d >= today else d.replace(year=today.year + 1)


def run_date_eval():
    with open(DATE_DATASET) as f:
        cases = json.load(f)

    today = date.today()
    passed = 0
    records = []
    for c in cases:
        action = c.get("action", "weather")
        tasks = orchestrator.route(c["prompt"], today=today)
        task = next((t for t in tasks or [] if t["action"] == action), None)
        want = expected_day(c, today)

        if action == "weather":
            raw = task.get("date") if task else None
            # Score the day the weather tool would actually look up.
            got = resolve_day(raw, today) if task else None
        else:
            raw = task.get("time") if task else None
            got = parse_time(str(raw)) if raw else None
            want = datetime.fromisoformat(f"{want} {c['time']}")
        ok = got == want
        passed += ok
        records.append({"prompt": c["prompt"], "expected": str(want),
                        "predicted": raw, "pass": ok})
        print(f"[{'PASS' if ok else 'FAIL'}] {c['prompt']} -> {got}")
        if not ok:
            print(f"        expected={want}  router gave {raw!r}")
        time.sleep(DELAY)

    total = len(cases)
    print(f"\nDate/time accuracy: {passed}/{total} = {passed / total:.0%}")
    return {"today": str(today), "accuracy": passed / total, "passed": passed,
            "total": total, "cases": records}


def main():
    results = {"actions": run_action_eval()}
    print()
    results["dates"] = run_date_eval()

    with open(RESULTS, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved results to {RESULTS}")


if __name__ == "__main__":
    main()
