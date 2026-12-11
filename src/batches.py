"""Group work into parallel batches with explicit dependencies."""
from collections.abc import Iterable, Mapping


class BlockedPlan(ValueError):
    """All unresolved jobs, including downstream jobs blocked by a cycle."""

    def __init__(self, blocked: list[str]):
        self.blocked = tuple(blocked)
        super().__init__("Unresolved dependencies for " + ", ".join(blocked))


def batches(needs: Mapping[str, Iterable[str]]) -> list[list[str]]:
    """Return a deterministic topological layering. Validate the whole plan first."""
    remaining: dict[str, int] = {}
    children: dict[str, list[str]] = {job: [] for job in needs}
    for job, parents in needs.items():
        if isinstance(parents, str):
            raise TypeError(f"Expected a collection of names for {job}")
        unique = set(parents)
        unknown = unique.difference(children)
        if unknown:
            raise ValueError(f"Unknown prerequisites for {job}: {sorted(unknown)}")
        remaining[job] = len(unique)
        for parent in unique:
            children[parent].append(job)

    ready = [job for job, count in remaining.items() if count == 0]
    plan = []
    while ready:
        plan.append(sorted(ready))
        following = []
        for job in ready:
            for child in children[job]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    following.append(child)
        ready = following

    blocked = sorted(job for job, count in remaining.items() if count)
    if blocked:
        raise BlockedPlan(blocked)
    return plan
