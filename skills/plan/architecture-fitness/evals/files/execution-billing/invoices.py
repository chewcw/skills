"""Dummy billing fixture for architecture-fitness execution evals.

The billing module owns invoice state in this table.
Execution cases point their checks at this file.
Case 6 and case 7 expect this file to exist.
"""


class InvoiceTable:
    def __init__(self):
        self.rows = []
