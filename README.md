# Timbre acceptance · Python

[Portfolio in one minute](https://simplyharbans.github.io/#overview) · [Why an independent reviewer needs a different test](https://simplyharbans.github.io/blog/missing-wheel/)

## Can an invoice pass every comparison and still be wrong?

Yes. If the invoice, register and copied approval all say NOK 330, comparing them to one another proves very little. Here the reviewer owns a separate tariff. Two hours in Cedar cost NOK 540.

[Read the independent checker](workspace-review/check_workspace.py) · [Reproduce both verdicts](https://github.com/SimplyHarbans/simplyharbans.github.io/tree/main/workspace/evidence/acceptance) · [Export a fresh booking](https://simplyharbans.github.io/workspace/#/demo)

A pass means the supplied history is internally consistent with the reviewer’s rules. It cannot prove who gave consent or whether a payment settled.

[Follow the browser export](https://github.com/SimplyHarbans/simplyharbans.github.io/blob/main/workspace/evidence/guided-browser.cjs) · [Read about independent verification](https://simplyharbans.github.io/blog/delivery/)

## Check a fresh export independently

Use Python 3.11+ from the repository root. Complete the [guided booking](https://simplyharbans.github.io/workspace/#/demo), sign off and choose **Export case**. Use the file path in place of the [interrupted guest booking](workspace-review/fixtures/guest-closed-interrupted.json) below, or run the example unchanged to start offline.

```sh
python3 -B workspace-review/check_workspace.py workspace-review/fixtures/guest-closed-interrupted.json
```

The closed two-hour Cedar case should return `PASS`. In a copy, set `billing.approvedOre`, `billing.registerOre` and `billing.invoiceOre` to `33000`. Run the command on the copy. Expect `HOLD` and exit code 1 even though all three fields agree. An incomplete case or an unsupported format returns `INCOMPLETE` and exit code 2.

The [browser test](https://github.com/SimplyHarbans/simplyharbans.github.io/blob/main/workspace/evidence/guided-browser.cjs) produces the full workspace case. Use [workspace-review](workspace-review/) for that format. The signed-off desk and pilot examples below use different formats.

---

A four-piece band approved a replacement room at NOK 540. The calendar saved the booking and the studio desk stopped before the reply arrived. Can a coordinator trust the invoice, and how much of the original shift can an independent reviewer verify?

[Studio desk](https://github.com/SimplyHarbans/timbre-studio) · [Invoice review](https://github.com/SimplyHarbans/timbre-invoice-review) · [Original desk](https://simplyharbans.github.io/desk/)

## Verify a case from the original desk

Open [Timbre](https://simplyharbans.github.io/desk/), resolve a booking and choose **Download case JSON** after sign-off. The [standalone case reviewer](case-review/) reconstructs the expected price from the request and approvals. It holds a file even when two billing records agree on the wrong amount. The older batch and recovery formats below have separate checks.

## Choose the evidence you have

| Evidence | Run with Python 3.10+ | A pass establishes |
| --- | --- | --- |
| A complete default shift | `python3 -B check_pilot.py sample-pilot.json` | Six checks agree on consent, booking, recovery, billing, routing and metrics. |
| One recovered booking | `python3 -B check_recovered.py sample-recovered.json` | The Cedar booking meets the expected terms, the report identifies one registered invoice, and their references and amounts agree. |

Both commands read a path or standard input with `-`. Exit 0 indicates a pass within the selected scope. Exit 1 means a check failed or registration is still outstanding. Exit 2 indicates an invalid or unreadable input. The standard library is sufficient. Use synthetic data.

## Check a recovered confirmation

The [example](sample-recovered.json) comes from a [local restart drill](https://github.com/SimplyHarbans/timbre-studio/tree/a7f64f03f9e9138d6ba22830f7dc3e7fda74dd4f). Register the invoice on the restarted coordinator desk, choose **Save recovered handoff**, then compare two independent views of the same file. With the sibling repository alongside this one, the second command uses Node 24.

```sh
python3 -B check_recovered.py recovered-booking.json
node ../timbre-invoice-review/reconcile.ts recovered-booking.json
```

The [Python check](check_recovered.py) knows the expected customer, room, time, request, price and invoice reference for this exercise. The [TypeScript checker](https://github.com/SimplyHarbans/timbre-invoice-review/blob/main/reconcile.ts) joins the available records without assuming Cedar or a specific price. In a copy, set **both** `amount_minor` fields to `33000` (NOK 330.00). The rows still agree, yet the Python check catches the price of the original, unavailable room.

A proposed invoice leaves the booking check intact and blocks the agreement check. A conflicting or unavailable register also requires review. The recovered file carries no shift events. The result explicitly marks the whole shift as `not_assessed`. A recovered confirmation cannot establish the original approval, the interruption sequence, the fate of other enquiries or a payment. Both tools inspect supplied evidence. Neither calls the studio service.

## How the checks run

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

The [algorithm suite](test_algorithms.py) includes an exhaustive 42,966-case pair comparison, a generator that fails if over-read, input permutations, cycles and a 2,000-job chain. It uses only the standard library.

The [shift tests](test_pilot.py) and [recovered handoff tests](test_recovered.py) cover wrong recipients, price changes of NOK 0.01, conflicting claims, duplicate records, missing data and separation of the two evidence scopes.

Compare [Java](https://github.com/SimplyHarbans/room-conflict-checker) and [JavaScript](https://github.com/SimplyHarbans/room-availability-cache).

---

[Harbans Singh Grewal](https://github.com/SimplyHarbans) · [Software Delivery Intelligence](https://simplyharbans.github.io/ai-engineering/#walkthrough) · [Studio architecture](https://simplyharbans.github.io/timbre/) · [All components](https://simplyharbans.github.io/#projects) · [Engineering blog](https://simplyharbans.github.io/blog/) · [CV](https://simplyharbans.github.io/cv/)
