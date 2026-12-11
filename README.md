# Python algorithms · from pair lookup to dependency planning

A stream can stop as soon as it finds a matching pair. A deployment planner has to check the entire graph before handing anyone a plan. These two small examples explore what information each algorithm needs to retain.

## Which jobs can run together?

```python
from src.batches import batches

jobs = {
    "core": [],
    "ui": ["core"],
    "api": ["core"],
    "release": ["ui", "api"],
}
print(batches(jobs))
# [['core'], ['api', 'ui'], ['release']]
```

The [planner](src/batches.py) counts unresolved prerequisites. Finishing one batch unlocks the next. Sorting each batch makes its output stable across input order. Repeated edges count once. Missing jobs fail early. A cycle raises `BlockedPlan` with every blocked job, including downstream work. No partial plan escapes.

For V jobs and E dependencies, the algorithm uses O(V + E) space and O(E + V log V) time including sorting. Its iterative traversal also works on long chains.

## Which pair arrived first?

```python
from src.TwoSum import two_sum

print(two_sum(iter([2, 2, 5]), 7))  # [0, 2]
```

The [streaming search](src/TwoSum.py) uses a dictionary for an expected O(n) scan, keeps the oldest matching index and returns an empty list when no solution exists. The original `Solution().twoSum` entry point remains available.

## Verify with Python 3.10 or later

```sh
python3 -m unittest -v
```

The [test suite](test_algorithms.py) includes an exhaustive 42,966-case pair comparison, a generator that fails if over-read, input permutations, cycles and a 2,000-job chain. It uses only the standard library.

Compare [Java](https://github.com/SimplyHarbans/DataStructures_DesignPatterns_Java) and [JavaScript](https://github.com/SimplyHarbans/DataStructures_DesignPatterns_JS).
