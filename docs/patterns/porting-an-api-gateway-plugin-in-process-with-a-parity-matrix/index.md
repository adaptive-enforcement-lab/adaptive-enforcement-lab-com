---
title: Porting an API Gateway Plugin In-Process with a Parity Matrix
nav_title: Parity Matrix Port
description: >-
  Use an executable behavioral parity matrix to migrate an API gateway plugin from an out-of-process RPC server to an in-process runtime while forcing explicit operator sign-off on timeout divergences.
provenance: machine
authors:
  - mark
---

Migrating an API gateway plugin from an out-of-process RPC server to an in-process runtime removes external process overhead, separate language runtimes, and tracing-related admin endpoint failures,
provided an executable behavioral parity matrix governs every response path and forces explicit operator decisions where failure semantics diverge.

!!! warning "Out-of-process RPC timeouts can fail open silently"
    When an upstream dependency stalls past the RPC timeout window, an out-of-process plugin server can abort and let the gateway forward requests upstream unauthenticated.
    An in-process plugin typically fails closed with an HTTP 500 error instead. That security-relevant change requires explicit operator approval rather than silent masking.

## Build an executable behavioral parity matrix

Define the plugin contract in a readable behavioral specification backed by an executable suite of HTTP cases covering valid tokens, malformed inputs, upstream failures, and network stalls.
In a production port of an authentication plugin from a JavaScript RPC server to an in-process Lua runtime, 106 scenarios drove verification across four layers:

| Verification layer | Scope | What it catches |
| --- | --- | --- |
| Unit specs and linter | Isolated plugin modules at 100% line coverage (170+ specs) | Branch regressions, unhandled exceptions, static lint issues |
| Direct integration tests | Live in-process gateway container (105 passing cases) | Runtime wiring, HTTP client constraints, serialization bugs |
| Dual-baseline parity harness | Legacy plugin on target gateway and shipped legacy image on prior gateway (106 cases) | Any status, header, or payload drift against production behavior |
| Ephemeral cluster suite | Local Kubernetes cluster with production Helm values and ingress controller (95 cases) | Chart rendering, custom resource binding, and routing sync |

Run the parity harness against two reference baselines in parallel. Comparing the in-process plugin against the legacy RPC plugin on the *target* gateway release isolates plugin runtime changes from gateway upgrades.
Comparing it against the *previously shipped* production image on the older gateway release, while masking version-specific gateway headers such as server banners, proxy chains, and request identifiers,
confirms end-to-end compatibility for existing clients.
Anchor those reference gateways to the published legacy container image rather than in-tree source code so you can later delete the legacy stack without losing parity verification.
Pair the matrix with existing read-only API test collections across all three gateways to confirm identical outcomes.

## Govern fail-open versus fail-closed divergences

Configure the parity harness for zero tolerance by default: every status, header, or body difference fails the build. Moving in-process still changes how extreme timeouts unwind, so treat divergences as governance decisions rather than test noise.

When an upstream verification service stalled for 60 seconds without answering, the out-of-process RPC bridge timed out and failed open, forwarding the caller's original credential header upstream with no verified user identity attached.
The in-process runtime failed closed with HTTP 500. Escalate that finding for a recorded operator decision.
Once operators formally accept the fail-closed response, encode that single scenario as the sole permitted divergence in the parity harness and make the harness reject any other case marked as divergent.

## Normalize low-level runtime exceptions

In-process HTTP clients expose transport failures differently from out-of-process asynchronous libraries. During TLS verification failures, an underlying runtime layer can throw an unhandled exception instead of returning a regular error value.
If uncaught, that exception escapes the plugin and hits the gateway's generic fallback error handler instead of returning the plugin's documented upstream-failure body.

Wrap outbound HTTP calls in a protected invocation so thrown runtime failures follow the same error path as standard transport errors. Lock the path down with a unit test under a strict 100% line-coverage gate.
When an in-process integration client cannot reproduce a wire-level edge case, such as sending a lowercase HTTP method, mark that single integration spec pending and rely on the external parity harness to cover it.

## Keep parity tooling out of compliance scope

Avoid implementing mock upstream services and parity runners as nested modules in compiled languages that automated repository audits classify as shipped software.
A nested Go module inside a plugin repository can trigger linting, workflow, and repository configuration audit failures unrelated to the shipped container image.

Writing both the mock service and the parity runner with standard-library Python scripts removes third-party dependencies, eliminates compliance false positives, and executes the same 106-case parity matrix across local runs and CI.

## Validate asynchronous ingress controller sync

Container-only testing misses Helm chart rendering, cluster resource definitions, and controller convergence.
Deploy the candidate image into a local ephemeral Kubernetes cluster using production chart values plus candidate overrides and the ingress controller, then run the matrix through the rendered cluster-scoped plugin resource.

Three CI synchronization pitfalls require explicit guards:

- **Custom resource ordering**: Apply cluster-scoped plugin fixtures only after the Helm chart finishes installing its custom resource definitions.
- **File-backed log scanning**: Avoid piping streaming controller logs into an early-exit pattern matcher under strict shell pipeline error handling, which can exit with a broken-pipe error even after matching the sync message. Write logs to a file before scanning.
- **Two-stage readiness**: Waiting for a protected route to return HTTP 401 proves the plugin is active, not that upstream endpoints have synced. Running the suite immediately yielded upstream 503 errors on 7 of 95 cases until CI also waited for upstream target synchronization.

## Plan the breaking cutover and cleanup

Dropping the out-of-process plugin server is a breaking major-version change.
Because cluster-scoped plugin resources typically make the plugin name immutable, ship the in-process implementation under the original plugin name rather than maintaining a long-lived alias layer.
Measure required environment overrides locally before rollout:

!!! tip "Verify environment overrides before promotion"
    Leaving the legacy plugin server name configured caused the upgraded gateway to restart the missing external process 64 times in roughly 80 seconds and broke its admin root endpoint with HTTP 500 under production tracing settings.
    Setting the plugin server list to an empty string restored HTTP 200 with zero error log lines; setting ancillary plugin-server keys to empty values instead caused startup failure.

Also set the Helm chart's effective gateway version override whenever the custom container image's major tag differs from the underlying gateway version; otherwise, chart templates misread the tag as an older gateway series and emit stale readiness probe paths and version labels.

After promoting the major release, delete the retired out-of-process stack, its test suite, APM agent files, and outdated runbooks referencing legacy configuration fields or obsolete error payloads.
Switch CI builds to run native linting and the 100% coverage gate, and ensure change-detection jobs diff against the default branch base and treat file deletions as changes so cleanup pull requests never silently skip validation.
