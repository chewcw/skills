# Task 4
Deliverable: retry wrapper retries 3 times on Timeout.
Acceptance: test names retry behavior and passes.
Global Constraints: no new deps, stdlib only.
Test evidence: pytest tests/test_api.py -k retry, 3 passed.
