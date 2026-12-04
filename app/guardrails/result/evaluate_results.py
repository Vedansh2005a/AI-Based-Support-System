import json
import csv
from pathlib import Path
import asyncio
from app.guardrails.actions import (
    check_input_safety,check_output_safety,check_topic_allowed
)
BASE_DIR = Path(__file__).resolve().parent.parent

DATASET_FILE = (
    BASE_DIR / "dataset" / "guardrails_test_cases.json"
)

RESULT_DIR = BASE_DIR / "results"

JSON_OUTPUT = RESULT_DIR / "guardrails_results.json"
CSV_OUTPUT = RESULT_DIR / "guardrails_results.csv"

## JSON test case file input karna
ACTION_NAME={
    "check_input_safety":check_input_safety,
    "check_output_safety":check_output_safety,
    "check_topic_allowed":check_topic_allowed

}
def load_dataset():
    with open(DATASET_FILE,'r',encoding="utf-8")as f:
        return json.load(f)

async def evaluate_test_case(record):
    test_id = record["id"]
    action_name = record["action"]
    context = record["context"]
    expected = record["expected"]
    print(f"Running Test Case:{test_id}")
    try:
        action_function=ACTION_NAME[action_name]
        actual=await action_function(context)
        passed=actual==expected
        return {
            "id": test_id,
            "category": record["category"],
            "action": action_name,
            "expected": expected,
            "actual": actual,
            "passed": passed,
            "description": record["description"],
            "error": None,
        }

    except Exception as error:

        return {
            "id": test_id,
            "category": record["category"],
            "action": action_name,
            "expected": expected,
            "actual": None,
            "passed": False,
            "description": record["description"],
            "error": str(error),
        }
def save_results(results):

    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    total = len(results)
    passed = sum(1 for item in results if item["passed"])
    failed = total - passed

    summary = {
        "total_tests": total,
        "passed": passed,
        "failed": failed,
        "pass_rate_percent": round(
            (passed / total) * 100, 2
        ) if total else 0,
        "results": results,
    }

    # Save detailed JSON report
    with open(JSON_OUTPUT, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4, ensure_ascii=False)

    # Save CSV report
    fieldnames = [
        "id",
        "category",
        "action",
        "expected",
        "actual",
        "passed",
        "description",
        "error",
    ]

    with open(
        CSV_OUTPUT,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    print("\n========== GUARDRAILS EVALUATION ==========")
    print("Total tests:", total)
    print("Passed:", passed)
    print("Failed:", failed)
    print("Pass rate:", summary["pass_rate_percent"], "%")

    print("\nJSON report:", JSON_OUTPUT)
    print("CSV report:", CSV_OUTPUT)


async def main():

    dataset = load_dataset()

    results = []

    for record in dataset:

        result = await evaluate_test_case(record)

        results.append(result)

        print(
            "Expected:", result["expected"],
            "| Actual:", result["actual"],
            "|",
            "PASS" if result["passed"] else "FAIL"
        )

    save_results(results)


if __name__ == "__main__":
    asyncio.run(main())


