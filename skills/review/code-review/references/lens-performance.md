<!-- Lens for `code-review`. Condensed English rendering of
     awesome-skills/code-review-skill `reference/performance-review-guide.md` (MIT),
     plus the Core Web Vitals thresholds carried by the addyosmani/agent-skills
     shared performance checklist (MIT).
     The upstream files are the fuller sources. This copy is the review-sized version.
     `SKILL.md` supersedes this file where the two disagree. -->

# Performance lens

Loads when the user names performance, when the implied baseline runs, and always when the
diff adds a query, a loop over unbounded data, a network call in a render path, or a
dependency that ships to the client.

Two rules before anything else:

1. **Only flag what the diff makes worse.** A slow query that already existed is not a
   finding against this change. Name it separately if it matters.
2. **Name the cost.** "This could be slow" is not a finding. "This adds one query per row,
   so a 200-row list goes from 1 query to 201" is.

## Which sections apply

| Section | Applies when the diff touches |
|---|---|
| Web client | components, templates, route bundles, `package.json` shipped to a browser |
| Memory | long-lived objects, listeners, timers, subscriptions, caches |
| Database | queries, ORM calls, migrations, serializers feeding a query |
| API surface | endpoints, list responses, middleware, gateway config |
| Algorithms | any loop or recursion over data whose size the caller controls |

Skip a section and say you skipped it. Silent skipping looks like coverage.

## Web client — Core Web Vitals

| Metric | Full name | Good | Needs work | Poor |
|---|---|---|---|---|
| LCP | Largest Contentful Paint | ≤ 2.5s | ≤ 4.0s | > 4.0s |
| INP | Interaction to Next Paint | ≤ 200ms | ≤ 500ms | > 500ms |
| CLS | Cumulative Layout Shift | ≤ 0.1 | ≤ 0.25 | > 0.25 |
| FCP | First Contentful Paint | ≤ 1.8s | ≤ 3.0s | > 3.0s |
| TBT | Total Blocking Time | ≤ 200ms | ≤ 600ms | > 600ms |

- **LCP.** The hero image is not lazy, carries `fetchpriority="high"`, is served in a
  modern format, and has explicit dimensions. A render-blocking import on the critical
  path is an LCP finding.
- **INP.** Long tasks on the interaction path: a heavy handler with no deferral, a
  synchronous parse of a large payload, a state update that re-renders an entire list.
- **CLS.** Images and iframes without `width` and `height`, injected banners, fonts
  swapped without `size-adjust`, content that moves after hydration.
- **Bundle.** A dependency added to a client bundle without a size check. A whole library
  imported for one function (`import _ from 'lodash'`). A route that is not code-split.

## Memory

The four leaks, in order of how often they appear:

1. A listener added with no removal on teardown.
2. A `setInterval` or timer with no clear.
3. A closure holding a large object alive through a long-lived reference.
4. A subscription or observer with no unsubscribe on unmount or dispose.

Also: an unbounded cache or map keyed by something that grows (user id, request id, URL).
Report it with the growth source named.

## Database

- **N+1.** A query inside a loop, a lazily-loaded relation touched per row, a serializer
  that fetches per item. This is the single most common finding in this section. Name the
  row count that makes it matter.
- **Missing index.** A new `WHERE`, `ORDER BY`, or join column with no index on a table
  that will grow. Check the migration in the same diff.
- **Query shape.** `SELECT *` where a projection exists, a filter applied in application
  code over a full fetch, a `COUNT` over a large table in a hot path, a sort the database
  could have done.
- **Migration risk.** A blocking `ALTER` on a large table, a backfill in the migration
  itself, a new non-null column with no default.

## API surface

- **Pagination.** Any list endpoint the diff adds or changes returns an unbounded result.
  Report it as Important: an unpaginated list is a production incident waiting for growth.
- **Caching.** A read-only response with no cache header, or a cache without an
  invalidation path.
- **Compression and transfer.** A large JSON response with no compression, an endpoint
  returning fields the client never uses.
- **Rate limiting and timeouts.** A new outbound call with no timeout. A public endpoint
  with no limit. An unbounded retry with no backoff and no cap.

## Algorithmic complexity

- Look for a loop nested over the same collection: O(n²) on data the caller controls is a
  finding, O(n²) on a fixed three-element list is not. Say which one the diff has.
- A `find` or `filter` inside a `map`: name the set or map that removes the inner scan.
- Recursion with no depth bound on user-supplied input.
- String concatenation in a loop over unbounded input.
- Any operation whose cost grows with a number the request can set.

## Reporting

One line each, in the ledger format the parent skill defines. Every performance finding
carries the cost and the trigger that makes it matter.

```
Important, api/orders/list.ts:52, N+1: one query per order while serializing; a 200-order
page becomes 201 queries, use the existing batch loader in `api/orders/batch.ts`
Minor, web/ProductCard.tsx:18, LCP: hero image ships without `fetchpriority="high"` and is
lazy-loaded, which delays the largest paint on this route
```

## Checklist

- [ ] Every section that applied was checked, and skipped sections were named
- [ ] No query or network call inside a loop over unbounded data
- [ ] No list endpoint left unpaginated
- [ ] No new `WHERE`/`ORDER BY`/join column without an index in the same diff
- [ ] No listener, timer, subscription, or unbounded cache without teardown
- [ ] No O(n²) over caller-controlled data
- [ ] No blocking or synchronous work added to a render or interaction path
- [ ] Every finding names the cost and the condition that triggers it
