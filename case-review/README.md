# Can the studio close this case?

Two records can agree and still be wrong. In `recovered.json`, another band takes Birch. The customer accepts Cedar for NOK 540. The calendar commits before the reply is lost. Both billing records initially use NOK 330. A coordinator corrects the NOK 210 difference before closing.

Download a **closed case** from the desk and pass the full JSON export to this checker. The smaller invoice handoff alone does not establish customer acceptance. Run from this folder with Python 3.11 or later. No installed packages or network access are needed.

```sh
python3 -B verify_case.py recovered.json
python3 -B verify_case.py direct.json
python3 -B verify_case.py /path/to/downloaded-case.json
python3 -B -m unittest -v
```

The checker derives room, price and required approval version from the reviewed request and the ordered events. It independently checks the final quote, approval, booking, register, invoice and handoff. It requires one booking commitment, recovery after an interrupted reply, correction of a billing exception and a final sign-off. The JSON stores amounts as integer hundredths of a Norwegian krone. The initial invoice amount in the result is an expectation derived from the selected test scenario.

Try changing all amounts in the final records to `33000` (NOK 330.00) in a copy of `recovered.json`. Even if the invoice agrees with the register and the approval was edited too, the Cedar tariff still requires NOK 540.00 (`54000`). The third test automates this check.

| Exit | Meaning |
| --- | --- |
| 0 | PASS. The supplied records support closure under the synthetic rules. |
| 1 | HOLD. The case is incomplete or inconsistent. |
| 2 | Input error. Check the file path, size and JSON syntax. |

These unsigned examples establish internal consistency only. The checker treats the revision as an opaque positive counter, compares display timestamps to events and ignores the wording of display labels. It cannot verify an actor's identity, real customer consent, the correctness of a model extraction, payment or completeness outside this export.
