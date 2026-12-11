"""Run independent checks even if another branch fails."""
from collections.abc import Callable

from src.batches import batches


def evaluate(needs: dict[str, list[str]], checks: dict[str, Callable[[], None]]) -> dict:
    """A check raises ValueError for a failed rule. Unexpected errors propagate."""
    if set(needs) != set(checks) or not all(map(callable, checks.values())):
        raise ValueError("Supply exactly one callable per check.")
    if not needs or any(not isinstance(parents, list) for parents in needs.values()):
        raise ValueError("Expected a nonempty graph with a list of parents for each check.")
    # Validate the entire graph before running even independent callbacks.
    plan = batches(needs)
    results = {}
    failures = {}
    for layer in plan:
        for job in layer:
            roots = set().union(*(failures[parent] for parent in needs[job]))
            if roots:
                results[job] = {"status": "blocked", "by": sorted(roots)}
            else:
                try:
                    checks[job]()
                except ValueError as error:
                    roots.add(job)
                    results[job] = {"status": "failed", "reason": str(error)}
                else:
                    results[job] = {"status": "passed"}
            failures[job] = roots
    return {"passed": not any(failures.values()), "batches": plan, "checks": results}
