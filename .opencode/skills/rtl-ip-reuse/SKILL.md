---
name: RTL IP Reuse
description: Inventory candidate IP, check license/version, define a wrapper contract, and plan integration verification. Use when S0 classifies a task as IP reuse.
---

# RTL IP Reuse

## When to use

The task is classified `ip_reuse`, or a build-vs-reuse decision is being made.

## Procedure

1. Inventory candidates:
   - name, vendor/source, version or commit;
   - license and redistribution constraints;
   - interface protocol, clock/reset, parameters;
   - known errata, test status, and support lifetime.
2. Reject any candidate whose license is incompatible or whose version cannot
   be pinned.
3. Evaluate build vs reuse on integration cost, verification burden, risk, and
   schedule. Record the decision.
4. Define the wrapper contract:
   - port mapping and width adaptation;
   - clock/reset domain conversion;
   - error and interrupt propagation;
   - parameter mapping and tie-offs.
5. Define the adaptation plan: what changes in the wrapper, what stays
   untouched upstream, and how the wrapper is verified.
6. Pin the upstream source and record a checksum. Vendor files are read-only;
   any patch is a separate documented diff.
7. Define integration tests: reset, basic transfer, error path, and a
   backpressure/stress case. The wrapper is not "done" because it compiles.
8. Update the S5 manifest evidence. v1 stops at a reviewed contract.

## Quality bar

- License and version are explicit, not "latest".
- CDC/RDC is designed, not assumed away.
- The wrapper is verified independently of the upstream's own tests.
- Upstream code is reproducible and never edited in place.
- Any IP limitation that affects the spec is raised before integration.

## Anti-patterns

- Copying vendor RTL into the repo without a version/checksum.
- Hiding an interface mismatch in a comment.
- Assuming the IP's reset behavior matches the SoC.
