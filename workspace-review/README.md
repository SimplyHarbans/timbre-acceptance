# Review a completed studio workspace case

This independent Python command checks the shared full-case JSON format from the [authenticated Java Timbre workspace](https://github.com/SimplyHarbans/studio-schedule-approvals/tree/main/intake) and freshly created cases in the [browser guest workspace](https://simplyharbans.github.io/workspace/). It answers a practical handover question: **do the request, accepted offer, saved booking, finance records and decision history support closing this case?**

The checker owns a separate tariff and derives the expected amount from the selected room and rehearsal duration. Changing `approvedOre`, the invoice and the register to the same wrong number cannot establish a pass. It imports no Java or browser decision code, calls no service and changes no records.

## Run

Use Python 3.11 or later. No packages or network access are required. From the repository root:

```sh
python3 -B workspace-review/check_workspace.py workspace-review/fixtures/spring-closed-case.json
python3 -B workspace-review/check_workspace.py workspace-review/fixtures/guest-closed-normal.json
python3 -B workspace-review/check_workspace.py workspace-review/fixtures/guest-closed-interrupted.json
python3 -B workspace-review/check_workspace.py workspace-review/fixtures/synthetic-birch-90.json
python3 -B workspace-review/check_workspace.py /path/to/timbre-export.json
python3 -B -m unittest discover -s workspace-review -p 'test_*.py' -v
```

In either current workspace, complete a rehearsal through **Sign off & close**, choose **Export case**, and pass that file to the command with your downloaded path. The Java API returns this full `WorkspaceCase` object from `GET /api/workspace/cases/{id}/export`; the current guest adapter projects the same fields and event vocabulary. The format currently has no `schema` property. The smaller React/Angular handoff omits required evidence and is not sufficient input.

Compatibility was verified with newly created guest cases. Earlier stored guest histories are not migrated or erased, and an export with the older event vocabulary is reported as `INCOMPLETE`. A guest pass checks the browser-produced record's internal consistency. It does not establish server authentication or server persistence.

The existing `case-review/verify_case.py` continues to review the older guest desk's `timbre.case.v1` format. Existing checks and fixtures are unchanged.

The dedicated [workspace workflow](../.github/workflows/workspace.yml) runs the workspace test suite and the CLI against all three observed exports on Python 3.11. It requires no installed Python packages. The workflow definition alone does not establish that a hosted Actions run has passed.

## Decisions

| Exit | Verdict | Meaning |
| --- | --- | --- |
| 0 | `PASS` | The supplied closed case is internally consistent under this reviewer's rules. |
| 1 | `HOLD` | A supplied value or lifecycle transition contradicts the agreement or tariff. |
| 2 | `INCOMPLETE` | Required evidence or closure is absent, the format is unsupported, or the file cannot be read as unambiguous JSON. |

Output is JSON with a `reasons` list. A rejected review identifies the first issue to resolve before running again. A pass includes the independently derived `expectedOre`, room, duration, booking reference and event count. `inputSha256` identifies the exact bytes reviewed; it is not a signature.

### Independent rules

| Room | Capacity | Step-free | Hourly rate |
| --- | ---: | --- | ---: |
| Alder | 3 | No | NOK 120 |
| Birch | 6 | Yes | NOK 165 |
| Cedar | 8 | Yes | NOK 270 |

Supported durations are 60, 90, 120 and 180 minutes. Birch costs **NOK 247.50** for 90 minutes. The export stores that amount as `24750` in integer minor units. Starts use half-hour slots from 08:00, finishing by 23:00. The request's date, start and duration must agree with both the current quote and booking. Group size and access needs must fit the selected room.

The quote, recorded approval and booking must refer to the same quote ID. Room identity, booking operation/reference, invoice reference, all price fields and final billing decision are checked. The register and invoice must each equal the catalog-derived amount. The exported `rooms` list is ignored: its prices and availability decorations are not the reviewer's authority.

The typed history must begin with the reviewed-request event and progress through a current offer, fresh approval, one booking commitment, matched or corrected billing, and final closure. Replacing an offer or recording a room conflict requires a new approval. Event IDs must be unique, actors must consistently match the recording coordinator, and nanosecond timestamps must be ordered. The current quote, approval and booking timestamps must belong to their latest corresponding actions. The revision must account for the supported accepted actions. A lost-reply event is allowed immediately after booking and belongs to that same revision; a recovery GET creates no new event, so this checker does not claim to prove that a recovery occurred.

## Fixtures and scope

`fixtures/spring-closed-case.json` contains the **actual HTTP export** captured by the Java application's local killed-process proof on 14 December 2026. A fictional Cedar booking at 10:00 for two hours was committed, recovered after the process was killed, held when both finance records used NOK 330, corrected to the accepted NOK 540, and closed. Its paired `spring-restart-receipt.json` records the observed runtime checks and JAR/source hashes. The fixture is preserved byte for byte:

```text
Export SHA-256  03c46195b39eb06b7f904c371ae5ec0e8f1b8916f6a83ec9cc4237ee5c3ebb8c
JAR SHA-256     5bbf03b855c4403cd2633f85662726755706917aed01045ac081c68d287a8a54
```

`fixtures/synthetic-birch-90.json` is a **manually authored test fixture**, separately labelled in its title and history. It exercises a fractional-hour tariff and a manual 11:30 start; it is not presented as another observed runtime execution.

The two `guest-closed-*.json` files are **observed exports from actual executions of the current guest adapter** on 14 December 2026, preserved byte for byte. They are synthetic browser-workflow evidence, without a staff login, server database or process-restart claim:

| Fixture | Observed case | Events / revision | SHA-256 |
| --- | --- | --- | --- |
| `guest-closed-normal.json` | Alder, 90 minutes, NOK 180; matching billing and closure | 6 / 6 | `cfdd39783da9550f6631792639ce08f3a34331b1a6aa8373dede1085908e0e4a` |
| `guest-closed-interrupted.json` | Birch replaced by Cedar, 120 minutes, NOK 540; fresh approval, interrupted reply, billing hold, correction and closure | 11 / 10 | `7c0e8a4b721987bab474d7519b4c3eee2bdb65b551253ccdaa15d7402ab2aa19` |

The 21 tests include the three observed exports, the authored 90-minute case, both records agreeing on the wrong price, rewriting all claimed prices, mismatched duration/date/time/quote IDs, missing approval and closing evidence, insufficient capacity or access, duplicate history, a revision inconsistent with the actions, old approval timestamps, non-integer values, and duplicate JSON keys.

These are unsigned synthetic exports and receipts. A pass establishes consistency within the supplied evidence, not cryptographic authenticity, a staff member's identity, independent musician consent, payment, global room availability or completeness outside this file. The export represents review through `request_created`; it does not include the original reviewed checkbox or structured payloads for every historical event. The checker therefore does not infer earlier amounts from prose, confirm that a person actually reviewed a message, or validate an AI extraction. The Java transaction/concurrency tests and runtime receipt address separate execution properties.
