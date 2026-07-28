"""Print the baseline call-volume calculations used by this design submission.

This is a transparent planning aid, not a production dialer or voice-agent service.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CapacityAssumptions:
    monthly_attempts: int = 100_000_000
    answer_rate: float = 0.35
    average_connected_seconds: int = 180
    calling_hours_per_day: int = 10
    days_per_month: int = 30
    stress_connected_calls: int = 150_000


def calculate(assumptions: CapacityAssumptions) -> dict[str, float]:
    """Return rounded planning figures described in docs/01-requirements-capacity.md."""
    calling_seconds = (
        assumptions.calling_hours_per_day * 60 * 60 * assumptions.days_per_month
    )
    connected_calls = assumptions.monthly_attempts * assumptions.answer_rate
    average_connected_starts_per_second = connected_calls / calling_seconds
    average_connected_concurrency = (
        average_connected_starts_per_second * assumptions.average_connected_seconds
    )
    stress_connected_starts_per_second = (
        assumptions.stress_connected_calls / assumptions.average_connected_seconds
    )
    stress_attempts_per_second = (
        stress_connected_starts_per_second / assumptions.answer_rate
    )
    return {
        "connected_calls_per_month": connected_calls,
        "average_connected_starts_per_second": average_connected_starts_per_second,
        "average_connected_concurrency": average_connected_concurrency,
        "stress_connected_starts_per_second": stress_connected_starts_per_second,
        "stress_attempts_per_second": stress_attempts_per_second,
    }


if __name__ == "__main__":
    for name, value in calculate(CapacityAssumptions()).items():
        print(f"{name}: {value:,.1f}")
