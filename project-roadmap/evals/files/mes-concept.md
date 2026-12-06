# MES concept note (draft, from the plant manager's email)

We run three plants. Production data today is on paper travellers and a shared
spreadsheet per line. Quality defects get found a week late.

What we want:
- See machine status live, from anywhere
- Know where every batch is
- Cut the weekly production meeting to a report
- OEE numbers that we trust
- Eventually: feed quality results back to the line

Constraints: we have SAP for orders and materials. Machines speak OPC-UA (new
lines) and Modbus (old lines, 1998 vintage). Two IT people in-house, no cloud
contract yet. The operations director wants a demo in the spring.
