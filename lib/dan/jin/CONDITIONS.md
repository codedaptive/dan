- Legacy nonzero exits never become success or a request for another batch — lib/dan/tests/test_jin.py::test_legacy_exits
- A pending prove batch retains findings and feedback and cannot pass as a completed proof — lib/dan/tests/test_jin.py::test_batch
- JSON mode precedes the command separator and follows all selectors — lib/dan/contracts/test_ccjin.py::test_ccjin_json_flag_place
- Only an accepted receipt’s current and earlier test lists may cross the lane boundary — zone/tests/test_codeteam_jin_receipts_passing.py::test_jin_receipts_passing
- Receipt proof refuses an implicit selection before launching any tool — lib/dan/contracts/test_ccjin.py::test_refuse_implicit_selection

- Queue and integration proofs use unfiltered JSON arguments — lib/dan/contracts/test_ccjin.py::test_start_prove
- proved_nothing says whether a proof answered nothing and skipped every test row — lib/dan/tests/test_jin.py::test_proved_nothing
