
import json
from pathlib import Path

from agent import route_question


BASE_DIR = Path(__file__).resolve().parent

DATASET_FILE = BASE_DIR / "data" / "golden_dataset.json"


def load_dataset():
    """Load evaluation questions from JSON."""

    with open(DATASET_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def evaluate_routing():
    """Evaluate the routing accuracy of the agent."""

    dataset = load_dataset()

    total = len(dataset)
    correct = 0

    print("\nEnterprise IT Support Agent Evaluation")
    print("--------------------------------------")

    for item in dataset:

        question = item["question"]
        expected = item["expected_route"]

        state = {
            "query": question,
            "answer": "",
            "sources": []
        }

        predicted = route_question(state)

        passed = predicted == expected

        if passed:
            correct += 1

        status = "PASS" if passed else "FAIL"

        print(f"\nQuestion: {question}")
        print(f"Expected: {expected}")
        print(f"Predicted: {predicted}")
        print(f"Result: {status}")

    accuracy = (correct / total) * 100 if total else 0

    print("\n--------------------------------------")
    print(f"Total questions: {total}")
    print(f"Correct predictions: {correct}")
    print(f"Incorrect predictions: {total - correct}")
    print(f"Routing accuracy: {accuracy:.2f}%")

    return accuracy


if __name__ == "__main__":
    evaluate_routing()
