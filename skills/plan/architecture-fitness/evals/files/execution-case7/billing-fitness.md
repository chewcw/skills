source trace: ADR-007
rule: the billing module owns invoice state
pass or fail condition: invoices.py exists
execution method: test -f invoices.py
trigger: dev

source trace: ADR-013
rule: the deploy config names the image tag
pass or fail condition: deploy.yml exists
execution method: test -f deploy.yml
trigger: ci
