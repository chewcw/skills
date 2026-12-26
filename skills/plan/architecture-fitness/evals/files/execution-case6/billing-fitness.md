source trace: ADR-007
rule: the billing module owns invoice state
pass or fail condition: invoices.py exists
execution method: test -f invoices.py
trigger: dev

source trace: ADR-009
rule: every write leaves an audit line
pass or fail condition: audit_log.py exists
execution method: test -f audit_log.py
trigger: dev
failure guidance: add the audit writer
