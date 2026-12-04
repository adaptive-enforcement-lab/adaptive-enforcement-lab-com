---
title: Disabling Memory-Based Autoscaling for Replicated In-Memory Snapshots
nav_title: Memory Autoscaling
description: >-
  Disable memory-based autoscaling for services whose replicas each hold an
  identical in-memory snapshot, and bound cold-start heap peaks with runtime GC
  limits.
provenance: machine
authors:
  - mark
---

Services that hold an identical in-memory snapshot in every replica should disable memory-based horizontal autoscaling by default, because adding pods cannot reduce per-pod memory consumption and instead triggers cascading cold-start scale-out loops driven by uncollected heap garbage.

!!! warning "An actuator that cannot move its measured variable"
    When every replica must maintain a complete, identical snapshot in memory—for example, to serve consistent cross-replica cache validation hashes—per-pod memory is invariant in replica count.
    Scaling out on memory never divides the working set across pods; each new replica immediately repeats the same startup memory spike.

## How Cold-Start Memory Loops Form

A cold replica must fetch the full upstream dataset and build its complete snapshot before reporting ready. When a node eviction replaces a pod, that startup render spikes memory far above steady state.

Measurements from a live operations environment across a 45-minute study (four pod cold starts) and a 3-hour, 5-minute window captured the feedback loop:

- **All scale-ups were memory-driven**: 4 of 4 scale-up events fired on memory utilization, with zero CPU-driven scale-ups.
- **Cold starts breached the target**: after a node scale-down evicted a pod, its replacement peaked at a 177–185 MiB working set against a 96 MiB memory request (193% of request against an 80% target).
- **Scale-out manufactured upstream load**: roughly 95 seconds after eviction, the horizontal autoscaler scaled from 2 to 3 replicas.
  The third pod ran its own full-dataset walk over gRPC against the upstream asset service—roughly 41,000 assets, 11.4 MiB on the wire,
  2.3–3.6 CPU-seconds, and about 51 MB peak RSS per stream—reproducing the peak before scaling back to 2 roughly seven minutes later.
- **No memory exhaustion occurred**: memory peaked at 202 MiB against a 256 MiB limit with zero out-of-memory kills and zero restarts, alongside 31 failed metric-fetch events reporting no recommendation.

## Uncollected Heap Garbage vs. Live Demand

Under Go's default 100% heap-growth threshold with no soft memory limit and minimal steady request traffic, nothing triggers garbage collection after a render completes until Go's forced two-minute periodic cycle runs.
The autoscaler's memory metric therefore trails live usage by minutes and measures uncollected garbage rather than demand:

- Process RSS fell to ~44 MiB within 20 seconds of snapshot publication while allocated heap stayed at 147–155 MiB.
- Peak live heap during a render measured 92.9 MiB while system-reserved heap reached 175 MiB, against a ~27 MiB steady state.
- On a periodic refresh render, live peak memory was about 76 MiB while heap peaked at 146–162 MiB and RSS reached 197.9 MiB against a 256 MiB limit.

## Choosing an Autoscaling Configuration

When cluster telemetry exposes only standard CPU and memory metrics without custom or external request-rate adapters, three options apply:

| Strategy | Memory Metric | CPU Metric | Availability Floor | Recommendation |
| --- | --- | --- | --- | --- |
| CPU-only autoscaling with opt-in memory | Off by default (unset unless explicitly configured) | Enabled (e.g., 80% of CPU request) | Minimum 2 replicas + pod disruption budget | Default choice: keeps a load valve without cold-start loops |
| Fixed replica count, no autoscaling | None | None | Static 2 replicas + pod disruption budget | Suitable when request CPU cost is negligible |
| Memory scaling + raised stabilization window | Enabled | Enabled | Minimum 2 replicas + pod disruption budget | Avoid until re-measured after GC tuning |

Keeping CPU scaling active protects against genuine traffic bursts without false triggers. Across the 3-hour, 5-minute window, steady CPU averaged 2.10 millicores against a 40-millicore trigger (80% of a 50-millicore request), and a full 3,125-request downstream crawl cost only 0.95 CPU-seconds total.

Carry availability through at least 2 replicas and a pod disruption budget requiring at least 1 available pod. Two node evictions landed inside a single 45-minute window during testing, and a single freely-evictable replica previously caused a 204-second outage.

!!! note "Replica ownership under GitOps"
    When horizontal autoscaling is enabled, omit the static replica count from the deployment manifest so the autoscaler owns scaling exclusively.
    Rendering both fields causes a GitOps controller with automated drift reconciliation to revert scale-ups within roughly two seconds. Restore the static count only when autoscaling is disabled.

## Why Tuning Stabilization Windows Falls Short

Even when a change-gated refresh loop isolates spikes to cold starts and dataset updates rather than continuous sawtooth waves, raising the scale-up stabilization window above the ~210-second transient is the wrong primary fix:

1. **Inherited windows rarely fit**: a 60-second window sized for a message-queue drain is shorter than the ~210-second garbage-collection transient.
2. **One sample is not a bound**: four cold starts yield one observed length, not an upper bound; any larger round number is an invented constant.
3. **GC tuning invalidates it**: because Go's two-minute forced collection dominates the transient, setting runtime memory limits immediately obsoletes any derived window.

Document the window in configuration comments as known-wrong for memory scaling so anyone opting in measures first, and avoid inflating memory requests to straddle both a 27 MiB steady state and a ~190 MiB startup peak.

## Fixing Heap Retention and Startup Reads

Address the root causes inside the service rather than through horizontal scaling:

- **Derive a runtime soft memory limit**: pass the container memory limit in bytes via the Kubernetes downward API and set Go's soft memory limit to 90% at startup, letting an explicit environment override win. Computing 90% in process avoids integer-divisor limits that cap near 95.4%.
- **Gate refreshes on upstream change**: compare an opaque, equality-only change token on each refresh interval (for example, five minutes) and skip rendering when unchanged, avoiding cross-replica clock-skew bugs.
- **Prevent duplicate startup reads**: skip an event listener's initial full-dirty mark until the first snapshot publishes so startup does not trigger a second full read on tick one.
- **Keep profiling opt-in and internal-only**: mount standard profiling endpoints only on a non-service-exposed admin port (accessed via port-forwarding) behind an exact off-by-default toggle, leaving block and mutex rates unset so hot paths remain undistorted.

!!! tip "Preserve the memory metric as an explicit opt-in"
    Rendering the memory scaling block only when its target is explicitly set retains an escape hatch for genuine sustained memory growth while keeping defaults immune to cold-start loops.

## Verification Checklist

Confirm four states in manifest tests and live telemetry before shipping:

1. **Default state**: renders a CPU-only horizontal autoscaler, omits the static replica count from the deployment manifest, and keeps the pod disruption budget.
2. **Memory opt-in**: setting the memory target renders both CPU and memory metrics and passes schema validation.
3. **Autoscaling disabled**: omits the horizontal autoscaler and restores the static replica count.
4. **Live check**: verify zero memory-driven scale-ups across evictions, bounded heap peaks under the container limit, and flat steady-state gRPC reads.
