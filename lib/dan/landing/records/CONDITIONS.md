# Landing records

- G6, G8 and moved-squash approval call `ports.promotion.evaluate` in shadow beside today's decision, which remains authoritative. Disagreements and `PolicyFault`s append a row to `<team root>/results/policy-shadow.jsonl` with transition, revision, scope, today, evaluate, reasons and UTC time; a failed write emits a NOTE and does not stop the step
- G8 reads the current integration tip and retains an existing answer
- Missing tools and malformed answers produce evidence rows
- Publish evidence names the strongest applicable exemption or the gate actually passed — tests/unit/test_land_folders_records.py::test_publish_evidence
- A refused evidence write stops the gate and other Wuji errors propagate — tests/unit/test_land_folders_records.py::test_evidence_refusal
- Finishing a publish checks origin against the integration and receipts tips — tests/unit/test_land_folders_records.py::test_finish_checks_origin
- READY goes only to the configured integration builder — tests/unit/test_land_folders_records.py::test_ready_to_builder
- A code-wrong finding on a Jin team requires a receipt or explicit none
- Jin findings preserve the supplied receipt value — tests/unit/test_land_folders_records.py::test_jin_findings_retain_the_supplied_receipt
