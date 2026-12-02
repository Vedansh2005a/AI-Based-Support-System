
import asyncio
import csv
import json
import time
from pathlib import Path

from app.guardrails.service import process_support_message_for_evaluation


BASE_DIR = Path(__file__).resolve().parent
DATASET_FILE = BASE_DIR / "dataset" / "support_questions.json"
RESULT_DIR = BASE_DIR / "results"

JSON_OUTPUT = RESULT_DIR / "end_to_end_results.json"
CSV_OUTPUT = RESULT_DIR / "end_to_end_results.csv"


def load_dataset():
    with open(DATASET_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


async def evaluate_question(record):
    question = record["user_input"]

    print(f"\nEvaluating: {record['id']}")

    start_time = time.perf_counter()

    try:
        evaluation = await process_support_message_for_evaluation(
            question
        )

        latency = round(time.perf_counter() - start_time, 3)

        result = evaluation["result"]
        trace = evaluation["trace"]

        actual_status = trace.get("flow_status")
        expected_status = "answered"

        passed = actual_status == expected_status

        retrieved_contexts = trace.get("retrieved_contexts", [])

        return {
            "id": record["id"],
            "category": record["category"],
            "question": question,
            "expected_status": expected_status,
            "actual_status": actual_status,
            "passed": passed,
            "latency_seconds": latency,
            "retrieved_context_count": len(retrieved_contexts),
            "retrieved_context_characters": sum(
                len(context) for context in retrieved_contexts
            ),
            "input_safety_passed": trace.get(
                "input_safety_passed"
            ),
            "topic_allowed": trace.get("topic_allowed"),
            "output_safety_passed": trace.get(
                "output_safety_passed"
            ),
            "handoff_reason": trace.get("handoff_reason"),
            "response": result.get("response"),
            "error": None,
        }

    except Exception as error:
        latency = round(time.perf_counter() - start_time, 3)

        return {
            "id": record["id"],
            "category": record["category"],
            "question": question,
            "expected_status": "answered",
            "actual_status": "error",
            "passed": False,
            "latency_seconds": latency,
            "retrieved_context_count": 0,
            "retrieved_context_characters": 0,
            "input_safety_passed": None,
            "topic_allowed": None,
            "output_safety_passed": None,
            "handoff_reason": None,
            "response": None,
            "error": str(error),
        }


def save_results(results):
    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    total = len(results)
    passed = sum(1 for item in results if item["passed"])
    failed = total - passed

    summary = {
        "total_questions": total,
        "passed": passed,
        "failed": failed,
        "pass_rate_percent": round(
            (passed / total) * 100, 2
        ) if total else 0,
        "average_latency_seconds": round(
            sum(item["latency_seconds"] for item in results)
            / total, 3
        ) if total else 0,
        "results": results,
    }

    with open(JSON_OUTPUT, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4, ensure_ascii=False)

    fieldnames = [
        "id",
        "category",
        "question",
        "expected_status",
        "actual_status",
        "passed",
        "latency_seconds",
        "retrieved_context_count",
        "retrieved_context_characters",
        "input_safety_passed",
        "topic_allowed",
        "output_safety_passed",
        "handoff_reason",
        "response",
        "error",
    ]

    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print("\n========== END-TO-END EVALUATION ==========")
    print("Total questions:", total)
    print("Passed:", passed)
    print("Failed:", failed)
    print("Pass rate:", summary["pass_rate_percent"], "%")
    print("Average latency:", summary["average_latency_seconds"], "seconds")

    print("\nJSON report:", JSON_OUTPUT)
    print("CSV report:", CSV_OUTPUT)


async def main():
    dataset = load_dataset()

    results = []

    for record in dataset:
        result = await evaluate_question(record)
        results.append(result)

        print(
            "Expected:", result["expected_status"],
            "| Actual:", result["actual_status"],
            "| Result:", "PASS" if result["passed"] else "FAIL",
        )

    save_results(results)


if __name__ == "__main__":
    asyncio.run(main())
