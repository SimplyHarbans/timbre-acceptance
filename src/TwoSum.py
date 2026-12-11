"""Find the earliest pair of positions that reaches an integer target."""
from collections.abc import Iterable


def two_sum(nums: Iterable[int], target: int) -> list[int]:
    """Prefer the earliest second index, then the earliest first index."""
    seen: dict[int, int] = {}
    for index, value in enumerate(nums):
        other = target - value
        if other in seen:
            return [seen[other], index]
        seen.setdefault(value, index)
    return []


class Solution:
    """Keep the original exercise interface available."""

    def twoSum(self, nums: list[int], target: int) -> list[int]:
        return two_sum(nums, target)
