<!-- Lens for `code-review`. Condensed English rendering of two cross-cutting guides in
     awesome-skills/code-review-skill (MIT), the cross-cutting error-handling and
     async-concurrency guides, merged because one review pass covers both.
     The upstream files are the fuller sources; this copy is the review-sized version.
     `SKILL.md` supersedes this file where the two disagree. -->

# Error handling and concurrency lens

Loads when the user names error handling, failure modes, or concurrency, when the implied
baseline runs, and always when the diff adds a `try`, a `catch`, an `await`, a background
task, a queue consumer, a lock, or a retry.

The two halves share one question: **what happens when this does not go as planned?** The
error half asks it about a call that fails; the concurrency half asks it about two calls
that overlap.

## Five principles

1. **Never swallow.** Every error is propagated, logged with context, or converted into a
   more meaningful error. Silent ignore is a finding at every severity.
2. **Add context.** An error crossing a layer boundary says which operation failed and on
   what input. `Error('failed')` from four layers down tells the reader nothing.
3. **Use specific types.** A domain error the caller can act on, not a bare `Error` with a
   string, and not a status code smuggled through a message.
4. **Fail fast.** Validate at the boundary and stop. A bad state carried three layers deep
   produces a failure far from its cause.
5. **Handle once.** A layer either handles the error or propagates it, never both. Logging
   then rethrowing at every level produces four log lines for one failure.

## Anti-patterns

- **Empty catch.** Critical unless the comment explains why the error is genuinely
  irrelevant, and even then it usually wants a log line.
- **Over-broad catch.** Catching a base type or a bare `catch (e)` swallows errors nobody
  intended to catch, including the ones that mean the process should stop. Name what is
  expected; let the rest escape.
- **Lost original.** Wrapping without chaining (`throw new Error(e.message)`) discards the
  stack. Keep the cause.
- **Exceptions as flow control.** A thrown error for a normal branch, per item in a loop,
  or for validation the caller already knows about.
- **Ignored return.** A call that returns an error, a boolean, or a result object whose
  return the diff drops on the floor.

## Hierarchy and boundaries

- One error type per layer, so a caller knows what it is catching without reading the
  implementation.
- Domain errors do not leak the transport. An HTTP status or SQL state in a service-layer
  error type is a leaky boundary.
- The boundary maps outward: domain error to status, domain error to retry decision, domain
  error to user message. That mapping lives in one place, not at every call site.
- A catch that returns a fallback value is a decision. Say what is degraded. A silent
  fallback that hides an unclear invariant is a presumptive blocker.

## Logging

- Level matches consequence: `error` for something a human must act on, `warn` for a
  degraded path taken, `info` for a state change worth tracing, `debug` for the rest.
- No secrets, tokens, passwords, full request bodies, or personal data at any level. This
  one is Critical when present.
- Log once, at the layer that decided. A log in every layer is noise that hides the signal.
- Structured fields, not interpolated sentences.

## Concurrency traps

- **Race.** Two paths read a value, both decide, both write. Report the read-decide-write
  window and name the lock, transaction, or atomic update that removes it.
- **Deadlock.** Two locks taken in different orders on different paths. Report both orders
  and the file:line for each.
- **Starvation.** One task holding a resource indefinitely, a lock with no fairness, a
  priority queue where low-priority work never drains.
- **Task or goroutine leak.** A spawned task with no join, no cancellation, and no bound. A
  channel with no reader. A `spawn` whose handle the diff drops.
- **Blocking inside async.** A synchronous I/O call, a CPU-bound loop, a lock, or a
  blocking sleep inside an async context. This stalls the whole executor, not one request.

## Structured concurrency

- The parent owns the children. Every spawned task is awaited, cancelled, or explicitly
  detached with a reason.
- Cancellation propagates. A cancelled parent must stop children and release resources;
  a leaked `finally` or a swallowed cancellation signal is a finding.
- Cleanup runs on every path, including cancellation and timeout. A `finally` that only
  runs on success is not cleanup.
- Backpressure exists wherever a producer can outpace a consumer: a bounded queue, a
  semaphore, or a dropped-work policy. An unbounded queue is a memory leak with a delay.
- Concurrency is bounded. A fan-out over user-controlled input with no limit is a finding:
  name the cap.
- Retries are bounded, backed off, and safe to repeat. An unbounded retry on a
  non-idempotent write duplicates the write.

## Reporting

One line each, in the ledger format the parent skill defines. Name the failure the current
code would produce, not the pattern it violates in the abstract.

```
Critical, api/charge.ts:88, empty catch: the payment error is swallowed and the loop
continues, so a declined card is reported as a successful order
Important, worker/sync.ts:41, unbounded fan-out: one task per row with no cap; a 10k-row
backlog spawns 10k concurrent requests, add a semaphore sized to the pool
```

## Checklist

- [ ] No empty or over-broad catch reached the diff
- [ ] Every error is propagated, logged with context, or mapped — one of the three
- [ ] Wrapped errors keep their cause
- [ ] No transport detail in a domain error type
- [ ] One layer handles; the rest propagate
- [ ] No secret, token, or personal data in a log line
- [ ] No read-decide-write window across an await, lock, or transaction
- [ ] Every spawned task is joined, cancelled, or bounded
- [ ] No blocking call inside an async context
- [ ] Any producer that can outpace its consumer has backpressure
- [ ] Every retry is bounded, backed off, and idempotent
