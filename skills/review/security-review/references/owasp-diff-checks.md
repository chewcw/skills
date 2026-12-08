# OWASP categories, as diff-shaped tells

The category names are easy to recall and easy to nod at. What is hard is
recognising one in a diff. This file gives each category the concrete thing that
shows up in changed code, so a finding can cite a line instead of a topic.

Scope: the diff, plus the smallest call path needed to judge it. A category whose
tell is not present in the diff is not a finding, and does not need a paragraph.

## A01 Broken access control

The most common real finding, and the hardest to see, because the code looks
correct on its own line.

| Tell in the diff | What to check |
|---|---|
| A new route, handler, controller, or RPC method | The authz line for it, named. Middleware counts only if you can point at where it runs for this path |
| A new object lookup by an id from the request | Whether the id is scoped to the caller (tenant, owner), not just fetched |
| A role or permission check | Whether it is on the server, and whether it fails closed on an unknown role |
| An admin or internal endpoint | Whether "internal" is enforced by network position or by a check; only one of those is a control |
| A mass-assignment or a request body bound to a model | Which fields are settable, and whether `role`, `owner`, `tenant` are among them |

The specific failure to look for: **fetch by id without a scope predicate**. A
record that exists but belongs to someone else must be a 404 or a 403, never a 200.

## A02 Cryptographic failures

| Tell | What to check |
|---|---|
| A new crypto call | Whether it is the platform's audited API, not a hand-rolled one |
| A hash used for passwords | Whether it is a password KDF (Argon2, scrypt, bcrypt, PBKDF2), not SHA-256 |
| A random value used as a token or id | Whether it comes from a CSPRNG, and whether the length is enough |
| Data at rest or in transit | Whether the change removes a TLS or encryption step "temporarily" |
| A secret in a fixture, log, error, URL, or test snapshot | Always a finding. Cite `file:line`, never the value |

## A03 Injection

Every sink below takes untrusted input. The finding is real when the diff adds a
sink and the input reaches it without parameterisation or encoding.

| Sink | Safe form |
|---|---|
| SQL | a bound parameter, not string concatenation; an ORM counts only for the literal query it builds |
| Shell | an argv array, not a command string; a library call instead of a shell at all |
| HTML or template | context-appropriate escaping, and a raw or safe filter only with a named source |
| File path | a resolved path proven to stay inside an allowed root, after normalisation |
| URL fetch | an allowlist of hosts or schemes; an open fetch by user URL is SSRF |
| Deserialiser | a schema-validated structure, not a native object format from input |
| Log line | no unescaped input, or a log-injection and forged-entry risk |

The specific failure: **the sanitiser is present but not on this path**. A helper
that exists and is called elsewhere does not make a new route safe.

## A04 Insecure design

Not a line to fix, a shape to name. Findings here are `Important` at least, and
they belong in the review as a question when you cannot prove the intent.

| Tell | What to ask |
|---|---|
| A new state-changing endpoint with no rate limit or quota | What stops a caller from repeating it |
| A flow that trusts a client-supplied step ("step=3", "verified=true") | Where the server recomputes it |
| A recovery or invite flow | What a token's entropy, single use, and expiry are |
| An entitlement enforced only in the UI | Where it is enforced again |
| A bulk or export endpoint | Whether the result is scoped to the caller |

## A05 Security misconfiguration

| Tell | What to check |
|---|---|
| A new default, a widened CORS origin, a debug flag | Whether the wide value is the default or an opt-in |
| A new environment variable | Whether a missing value fails open or closed |
| A container, IaC, or CI change | Whether it now runs with more privilege than before |
| A stack trace, a verbose error, a health endpoint | What it discloses to an unauthenticated caller |
| A directory listing, a static mount, a wildcard route | What is reachable that was not before |

## A06 Vulnerable and outdated components

Look it up, never recall it. See the main file's step 3: GitHub Advisory, OSV, or
the package manager's own audit command, against the version in the lockfile.

Also check: a near-name package (typosquat), a dependency added for one function,
and a runtime dependency that now parses untrusted input.

## A07 Identification and authentication failures

| Tell | What to check |
|---|---|
| A session or token change | Expiry, rotation, revocation, and whether it is bound to the user |
| A login, reset, or verify path | Whether the failure message or the timing differs between "no such user" and "wrong password" |
| A new credential store | Whether it holds a hash, and which KDF |
| A "remember me" or a long-lived token | Who can revoke it, and how |

## A08 Software and data integrity failures

| Tell | What to check |
|---|---|
| A deserialiser on input | Signing or a schema, not just a parser |
| An update, migration, or webhook | Whether the payload's origin is verified |
| A CI or build-script change | What can now execute during the build |
| A lockfile removal or an unpinned upgrade | What the float now admits |

## A09 Logging and monitoring failures

| Tell | What to check |
|---|---|
| A removed or downgraded log line on an auth or money path | Why it is safe to lose |
| A log line carrying a secret, a token, a password, or full request body | Always a finding |
| A new sensitive operation with no audit trail | Whether anyone would notice it happening |
| An error path that swallows the failure | Whether a failed authz looks like a success |

## A10 Server-side request forgery

| Tell | What to check |
|---|---|
| A fetch, webhook, or import driven by a user-supplied URL | Allowlist of host and scheme, and whether internal addresses are blocked after resolution and redirects |
| A URL parsed then re-assembled | Whether the check is on the same value that is fetched |

## Using this file

Pick the categories the diff's `Boundaries` and `Entrypoints` line can reach, and
read only those tables. A change with no network edge has nothing in A10. A change
with no dependency movement has nothing in A06.

For each hit, the finding cites the CWE for that category, not the A-number. The
A-number orders the report; the CWE is what a later reader and a scanner can act
on.

| Category | Typical CWEs |
|---|---|
| A01 | CWE-284, CWE-639, CWE-862, CWE-863 |
| A02 | CWE-327, CWE-328, CWE-330, CWE-798 |
| A03 | CWE-79, CWE-89, CWE-78, CWE-22, CWE-918, CWE-502 |
| A04 | CWE-840, CWE-799, CWE-602 |
| A05 | CWE-16, CWE-942, CWE-209, CWE-1188 |
| A06 | CWE-1104, CWE-1035, CWE-829 |
| A07 | CWE-287, CWE-384, CWE-613, CWE-522 |
| A08 | CWE-345, CWE-502, CWE-494 |
| A09 | CWE-532, CWE-778, CWE-117 |
| A10 | CWE-918 |
