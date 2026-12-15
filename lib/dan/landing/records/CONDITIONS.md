# Landing records

- G8 reads the current integration tip and retains an existing answer — tests/unit/test_land_folders_records.py::test_integration_proven_reads_tip_once
- Missing tools and malformed answers produce evidence rows — tests/unit/test_land_folders_records.py::test_proven_records_invalid_answer, tests/unit/test_land_folders_records.py::test_no_ccjin
- Publish evidence names the strongest applicable exemption or the gate actually passed — tests/unit/test_land_folders_records.py::test_publish_evidence
- A refused evidence write stops the gate and other Wuji errors propagate — tests/unit/test_land_folders_records.py::test_evidence_refusal
- Finishing a publish checks origin against the integration and receipts tips — tests/unit/test_land_folders_records.py::test_finish_checks_origin
- READY goes only to the configured integration builder — tests/unit/test_land_folders_records.py::test_ready_to_builder
- A code-wrong finding on a Jin team requires a receipt or explicit none — tests/unit/test_land_folders_records.py::test_finding_requires_receipt_only_on_jin_team
- Jin findings preserve the supplied receipt value — tests/unit/test_land_folders_records.py::test_jin_findings_retain_the_supplied_receipt
