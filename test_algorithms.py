from itertools import product
import unittest

from src.TwoSum import Solution, two_sum
from src.batches import batches, BlockedPlan


class PairTests(unittest.TestCase):
    def test_original_api_and_ties(self):
        self.assertEqual(Solution().twoSum([2, 2, 5], 7), [0, 2])
        self.assertEqual(two_sum([2], 4), [])

    def test_one_pass(self):
        def events():
            yield 3
            yield 5
            raise AssertionError("read beyond first pair")

        self.assertEqual(two_sum(events(), 8), [0, 1])

    def test_exhaustive_against_reference(self):
        count = 0
        for size in range(6):
            for nums in product(range(-2, 3), repeat=size):
                for target in range(-5, 6):
                    expected = next(([i, j] for j in range(size) for i in range(j)
                                     if nums[i] + nums[j] == target), [])
                    self.assertEqual(two_sum(nums, target), expected, (nums, target))
                    count += 1
        self.assertEqual(count, 42966)


class BatchTests(unittest.TestCase):
    def test_parallel_branches_and_duplicate_dependencies(self):
        jobs = {"ship": ["ui", "api"], "ui": ["core"], "api": ["core", "core"],
                "core": [], "docs": []}
        expected = [["core", "docs"], ["api", "ui"], ["ship"]]
        self.assertEqual(batches(jobs), expected)
        self.assertEqual(batches(dict(reversed(list(jobs.items())))), expected)

    def test_cycle_can_block_otherwise_acyclic_work(self):
        with self.assertRaises(BlockedPlan) as caught:
            batches({"a": ["b"], "b": ["a"], "c": ["a"], "independent": []})
        self.assertEqual(caught.exception.blocked, ("a", "b", "c"))

    def test_unknown_prerequisites(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            batches({"api": ["missing"]})

    def test_malformed_dependency_input(self):
        with self.assertRaises(TypeError):
            batches({"api": "core", "core": []})

    def test_empty_and_deep_plans(self):
        self.assertEqual(batches({}), [])
        pipeline = {str(i): [str(i - 1)] if i else [] for i in range(2000)}
        self.assertEqual(len(batches(pipeline)), 2000)


if __name__ == "__main__":
    unittest.main()
