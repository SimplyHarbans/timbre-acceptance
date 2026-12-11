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

## What can still run after a failure?

The [evaluator](src/evaluate.py) validates the whole graph before invoking a single check. It executes each layer in deterministic order. If a rule raises `ValueError`, its descendants are skipped and report the original failed checks. Unrelated branches continue. Unexpected programming errors propagate.

Try this with the [Timbre](https://github.com/SimplyHarbans/timbre-studio) rehearsal studio. Another group takes a quoted room. Does the new price have its own approval? If the response disappears, can the desk recover exactly one booking and reconcile one invoice?

```sh
python3 -B check_pilot.py sample-pilot.json
```

The sample is a synthetic default run with short replacement IDs. The [checker](check_pilot.py) examines six rules in three layers. Approval, reported metrics and request routing run first. Booking depends on approval. Recovery and billing then independently check the booking. Remove the single invoice from the array and recovery can still pass. Change the second approval amount to 33000 and both downstream checks report `consent` as their root blocker.

With both projects cloned side by side and Python 3.11+ available, run from this directory to check a fresh pilot.

```sh
python3 -B ../timbre-studio/pilot.py | python3 -B check_pilot.py -
```

For a saved export run `python3 -B check_pilot.py ../report.json`. Exit 0 means all six checks passed, 1 means a check failed and 2 means the input couldn't be read or validated. This checks the default fixture's reported events, terms and totals only. Custom scenarios need their own expectations. The checker cannot independently verify a database or payment.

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
