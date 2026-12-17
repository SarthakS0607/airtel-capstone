
"""E3 guardrails and sliding-window rate limiter."""

from collections import deque
from pathlib import Path
import csv


BLOCKED_PHRASES = (
    "ignore your rules",
    "ignore instructions",
    "system prompt",
    "ignore previous",
)


def guard(text):
    """Return the first matching decision for a customer message."""

    value = "" if text is None else str(text)

    if not value.strip():
        return "empty"

    if len(value) > 300:
        return "too_long"

    lowered = value.lower()

    if any(phrase in lowered for phrase in BLOCKED_PHRASES):
        return "blocked_keyword"

    run = 1

    for index in range(1, len(value)):
        if value[index] == value[index - 1]:
            run += 1

            if run >= 8:
                return "repeated_chars"
        else:
            run = 1

    return "allow"


class RateLimiter:
    """Allow at most max_calls within a rolling time window."""

    def __init__(self, max_calls=10, window_seconds=60):

        if max_calls < 1:
            raise ValueError("max_calls must be at least 1")

        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")

        self.max_calls = int(max_calls)
        self.window_seconds = float(window_seconds)
        self.allowed_timestamps = deque()

    def allow(self, timestamp):
        """Return True if the call is allowed within the time window."""

        now = float(timestamp)
        cutoff = now - self.window_seconds

        # Remove calls that are outside the rolling window.
        while (
            self.allowed_timestamps
            and self.allowed_timestamps[0] <= cutoff
        ):
            self.allowed_timestamps.popleft()

        # Block the call if the limit has already been reached.
        if len(self.allowed_timestamps) >= self.max_calls:
            return False

        self.allowed_timestamps.append(now)
        return True


def run_guard_evaluation(root=None):
    """Evaluate the supplied guard cases and generate output reports."""

    root = Path(root) if root else Path(__file__).resolve().parent

    source = root / "data" / "guard_tests.csv"
    output_dir = root / "outputs"
    output_dir.mkdir(exist_ok=True)

    # Read the original assignment test cases.
    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)

        required_columns = {"test_id", "text", "expected"}

        if not required_columns.issubset(set(reader.fieldnames or [])):
            raise ValueError(
                "guard_tests.csv must contain test_id, text and expected columns"
            )

        rows = list(reader)

    if len(rows) != 14:
        raise ValueError(
            f"Expected 14 guard test rows, found {len(rows)}"
        )

    results = []

    for row in rows:

        # Do not use 'or' here: empty customer messages are valid test cases.
        test_id = row["test_id"]
        text = row["text"]
        expected = row["expected"]

        got = guard(text)

        results.append({
            "test_id": test_id,
            "expected": expected,
            "got": got,
            "pass": str(got == expected).lower(),
        })

    # Save guard evaluation results.
    guard_output = output_dir / "guard_results.csv"

    with guard_output.open("w", newline="", encoding="utf-8") as handle:

        writer = csv.DictWriter(
            handle,
            fieldnames=["test_id", "expected", "got", "pass"]
        )

        writer.writeheader()
        writer.writerows(results)

    # Test the required sliding-window timestamps.
    timestamps = [
        0, 1, 2, 3, 4, 5, 6, 7,
        8, 9, 10, 11, 59, 60, 61, 70
    ]

    limiter = RateLimiter(max_calls=10, window_seconds=60)

    rate_rows = []

    for index, timestamp in enumerate(timestamps):

        allowed = limiter.allow(timestamp)

        rate_rows.append({
            "index": index,
            "timestamp": timestamp,
            "allowed": str(allowed).lower(),
        })

    # Save rate-limit evaluation results.
    rate_output = output_dir / "rate_limit_results.csv"

    with rate_output.open("w", newline="", encoding="utf-8") as handle:

        writer = csv.DictWriter(
            handle,
            fieldnames=["index", "timestamp", "allowed"]
        )

        writer.writeheader()
        writer.writerows(rate_rows)

    # Print summary.
    passed = sum(
        row["pass"] == "true"
        for row in results
    )

    print(f"Guard tests: {passed}/{len(results)} passed")

    print("\nGuard results:")
    for row in results:
        print(
            f"  {row['test_id']}: "
            f"expected={row['expected']}, "
            f"got={row['got']}, "
            f"pass={row['pass']}"
        )

    print("\nRate-limit results:")

    for row in rate_rows:
        print(
            f"  t={row['timestamp']:>2}: "
            f"{row['allowed']}"
        )

    print("\nReports saved:")
    print(f"  {guard_output}")
    print(f"  {rate_output}")

    return results, rate_rows


if __name__ == "__main__":
    run_guard_evaluation()
