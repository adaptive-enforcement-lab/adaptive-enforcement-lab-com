---
title: Unifying Static and Generator-Driven Deployment Templates
nav_title: Unified Deployment Templates
description: >-
  Extract shared deployment manifest logic into one Helm template helper with minimal override hooks so static loops and generators stay aligned without drift.
provenance: machine
authors:
  - mark
---

Unifying static and generator-driven deployment manifests behind a single shared Helm template helper eliminates silent field drift while keeping runtime controller differences explicit and minimal.

!!! note
    Maintaining separate manifest templates for a static loop and a generator guarantees divergence. Standard metadata labels, custom label passthrough, and missing-file fallbacks slip out of sync whenever fields change in only one copy.

## Extract One Shared Manifest Helper

Move the per-workload metadata and specification body into one shared named template helper, reducing each manifest template to a thin wrapper.
The static loop calls the helper with each real entry; the generator template wraps it inside the controller specification using a synthetic entry populated with runtime placeholder strings.

Keep resource API version and kind headers at each call site rather than inside the shared helper. Static analysis and chart integrity scanners typically inspect top-level templates without expanding named helpers, so burying headers inside a helper hides emitted resource types from automated checks.

When one loop emits multiple resource types across conditional branches, avoid trimming trailing whitespace on the last variable-assignment block before a YAML document separator.
Right-trimming eats the separator's leading newline and glues consecutive manifests into invalid multi-document YAML. Single-entry renders hide this bug.

## Isolate Runtime Differences Behind Override Hooks

Static rendering resolves every input at chart-render time, whereas a generator evaluates per-entry values during controller reconciliation.
Populate only controller-resolved fields with placeholder strings on the synthetic entry; leave shared settings unset so they inherit the exact file-level defaults used by static rendering.

Add optional override hooks to the shared helper only for irreducibly different fields, leaving them unset for static entries so static behavior never changes.

| Rendering challenge | Why placeholders fail | Shared-helper pattern |
| --- | --- | --- |
| Computed version labels | Floating constraints need runtime conditionals rather than render-time parsing | Optional pre-computed label hook bypassing render-time formatting |
| Single value-file fallback | Presence of custom value files varies per entry, and YAML line-folding splits long runtime expressions | Optional pre-built value-file hook overriding the static list |
| Multiple value files per entry | Per-field templating cannot resize an array, silently dropping every file after the first | Whole-document per-element JSON Merge Patch iterating over the real list |

Because JSON Merge Patch replaces an array wholesale whenever a patch touches it, any multi-file patch must reconstruct the full source array, including companion value-reference sources, or silently delete sibling sources from generated workloads.

## Read One Entry List and Enforce Mutual Exclusivity

Avoid creating a separate inventory format for generator mode. A plain Git file generator fans out only when a file's top-level content is a list, failing on nested arrays.
Pairing it with a list generator in a matrix expands the nested entry array into one element per entry, letting both rendering modes read the same configuration file directly.

Guard the static render loop whenever file-level generator mode is active. Without mutual exclusivity, a populated entry list renders both the generator resource and competing static manifests simultaneously, leaving the parent persistently out of sync.

Per-entry generator registration turns one entry in a parent registry file directly into a generator targeting a child file.
In this mode, derive the generator's repository, revision, and relative path from the entry's existing values source rather than duplicating source fields.

## Thread Caller-Scoped Parameters Explicitly

When extracting a second shared helper for the generator resource across file-level and per-entry callers, never let target-specific fields fall back to global chart values.

In file-level mode, global values describe the target file.
In per-entry mode, global values belong to the parent registering file, so implicit fallback silently assigns the parent's authorization project, payload chart, and chart repository to every generated child workload without raising a template error.

Pass project, chart identity, chart repository, and default chart version as explicit parameters into the generator helper.
Require project, chart identity, and chart repository on per-entry generator entries so missing values fail rendering loudly, while letting an omitted per-entry chart version fall through to the file-level default.
Share the same override-or-default version resolution across modes, and escape template delimiters in environment-wide inline values so the controller emits them verbatim.

## Guard Against Controller Templating and Reconciliation Hazards

Controllers that marshal a generator template block into one JSON document before running Go templates silently break on double-quoted string literals inside runtime expressions.
JSON escaping corrupts the template without surfacing status or controller errors, reporting generated parameters while creating zero workloads.
Use backtick-delimited raw strings inside controller-evaluated expressions, wrapped in double-quoted Helm strings when necessary.

Generator controllers also overwrite generated workload annotations and labels on every reconcile. Explicitly list post-sync automation keys as preserved fields, and strip any template-managed key at render time so live values never freeze template updates.

!!! warning
    Never reuse production pruning policies or live workload names on a disposable test generator. Matching live names adopts existing workloads immediately, and deleting a pruning test generator can cascade-prune shared live resources.
    To recover from unintended adoption, strip owner references before deleting the test generator, then run an explicit sync on the real parent to restore tracking annotations. Automated self-healing alone does not restore them.

## Verify Structural Parity Across All Paths

Validate static-mode refactors by parsing rendered manifests as structured data rather than raw text diffs, filtering benign scalar quoting changes while checking full production value sets plus a synthetic file exercising every optional field.

Cover the static loop, file-level generator, and per-entry generator paths with chart unit tests exercising multi-document ordering, missing mandatory parameters, multi-file patches, and preserved-field filtering.
Before cluster testing, extract the generator's rendered template block and execute it locally as one whole blob against sample parameters, catching JSON-escaping errors that per-field tests miss.
