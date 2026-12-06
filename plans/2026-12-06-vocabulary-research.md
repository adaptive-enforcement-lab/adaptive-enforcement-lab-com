# Vocabulary research: one controlled vocabulary for site, videos and lab terms

Item 130, 2026-12-06. Research only. Nothing was changed, committed or pushed.

## Bottom line

- **Gold standard:** W3C SKOS (2009 Recommendation) for how the vocabulary is written down, plus ISO 25964 for how a thesaurus is built, maintained and mapped to other vocabularies. ISO 25964-2 was designed to pair with SKOS: SKOS carries the mappings that 25964-2 defines.
  TBX (ISO 30042:2019) is the gold standard for translation-centred terminology, but the lab has no translation workflow, so it does not apply here.
- **Industry practice is two layers, not one.** Mature documentation teams (Google, Microsoft, GitLab) keep a *usage word list* (what to write, what to avoid), enforced by a linter where possible, and keep a separate *glossary* (what a term means).
  Kubernetes and NIST run glossaries as structured data with one record per term. SKOS-published vocabularies are mostly found in libraries, standards bodies and broadcasters, not on documentation sites.
- **Recommendation: option (a) with mappings inside it.** Keep one SKOS-shaped YAML source in the repo. Put two concept schemes in it: *site terms* and *talk/video terms*. Join them with SKOS mapping properties.
  A local MkDocs hook, with no new third-party package, generates the glossary page, the tooltip file, schema.org `DefinedTermSet` JSON-LD and the video term list. This keeps the site and the videos on one source while letting the videos keep their own words.
- **Today's glossary is shallow.** It is two hand-written files that repeat each other: 41 terms on the glossary page and 56 tooltip entries. No content page links to it, it is reachable only from the footer, and its definitions are duplicated in two places that can drift apart.

---

## 1. Today: how the glossary works here

### Files

| File | Role | Size |
|------|------|------|
| `docs/glossary/index.md` | Glossary page: 6 sections (H2), 41 terms (H3), one prose definition per term, and a `**Related**:` line linking to site pages | 311 lines |
| `docs/includes/abbreviations.md` | Tooltip source: `*[Term]: definition` lines | 56 entries (41 glossary terms + 15 bare acronyms: CI/CD, YAML, JSON, JWT, OCI, OpenSSF, GPG, GKE, IAM, RBAC, API, CVE, TLS, VPC, DAG) |
| `overrides/partials/copyright.html:17` | Footer link to `glossary/`, the only way in | 1 link |

History: added in #225 ("comprehensive DevSecOps glossary with tooltips"), moved from the main nav to the footer in #228. Since then it has only had maintenance commits (#249, #335, #377, #380).

### MkDocs machinery: how deep it goes

The setup is shallow. It uses two stock Python-Markdown extensions and no glossary plugin.

- `pymdownx.snippets` with `base_path: docs` and `auto_append: [includes/abbreviations.md]` appends the abbreviation file to **every page** at build time.
- `abbr` (Python-Markdown) turns every exact, case-sensitive, whole-word match of a defined term into `<abbr title="…">`.
- The Material `content.tooltips` feature is **not** enabled, so the tooltips are the browser's native `title` popups. These are slow, unstyled and do not show on touch devices.
- No `hooks:` entry, no glossary plugin (such as `mkdocs-ezglossary-plugin`), no `DefinedTerm` structured data, and no per-term anchors used anywhere.

### How terms get linked

- **Into the glossary:** effectively never. A search of `docs/` for `glossary` finds one match outside the glossary itself, and that is an external link to the NIST CSRC glossary (`patterns/security/secure-by-design/least-privilege.md:368`). No page links to a glossary term anchor.
- **Out of the glossary:** each term has a hand-written `**Related**:` line (42 lines) pointing to site pages.
- **Implicitly:** abbr tooltips fire wherever the exact string appears. This catches common words too. For example, `Caching` gets a tooltip on 17 pages and `Provenance` on every capitalised use. Lowercase or hyphenation variants are missed:
  `policy as code` (1 page) and `Policy as Code` (1 page) get no tooltip, while `policy-as-code` appears on 51 pages.

### Structural weaknesses

1. **Two sources of truth.** Each definition is written twice, as a glossary paragraph and as a tooltip line. Nothing checks that the two agree.
2. **No identifiers.** A term is known only by its heading text. Renaming a heading breaks its anchor, and there is no stable ID to map against.
3. **No variant labels.** No synonyms, no hyphenation or spelling variants, and no "do not use" forms.
4. **No relations.** There are no broader, narrower or related links between terms, only page links.
5. **Site-only.** The video side has no term list at all. The published talk uses its own vocabulary: *the funnel*, *the limbo*, *temporary elevation*, *the bouncer*, *reconciliation loop*.
   Of these, the site mentions "temporary elevation" on 2 pages, "bouncer" on 2 and "reconciliation loop" on 3. The glossary contains none of them. The nearest glossary term is *Least Privilege*. "Just-in-time" appears on no page.
   The video pipeline (Whisper transcription, then hand-fixed captions) corrects names by hand and has no shared spelling list.

### How it would carry SKOS

The current files map onto SKOS easily, and nothing in MkDocs blocks it:

| Today | SKOS |
|-------|------|
| H2 section (Supply Chain Security, …) | `skos:Collection`, or a top concept via `skos:hasTopConcept` |
| H3 heading | `skos:prefLabel` |
| Acronym expansion, such as "SLSA (Supply chain Levels…)" | `skos:altLabel` (the expansion) or `skos:notation` |
| Glossary paragraph | `skos:definition` |
| Tooltip line | derived: first sentence of `skos:definition` (stop writing it twice) |
| `**Related**:` page links | `rdfs:seeAlso` / `foaf:page` to site URLs |
| (missing) | `skos:broader` / `skos:related`, `skos:hiddenLabel` for misspellings, `skos:exactMatch` to NIST / other external vocabularies |

**Concept URIs:** `https://adaptive-enforcement-lab.com/glossary/#<id>`, or a dedicated `/vocab/<id>` path, under the existing `site_url`.

**Mechanics:** a local `hooks:` Python module (MkDocs ≥1.4 built-in, so no new PyPI dependency) can read the YAML source in `on_config`/`on_files`
and write the glossary page, `includes/abbreviations.md` (one tooltip per `prefLabel` and `altLabel`, which also fixes the variant-miss problem), a JSON-LD `DefinedTermSet`, and a `vocabulary.ttl`/`.jsonld` download.
 This fits the repo's existing supply-chain caution: `requirements.txt` already holds back plugins over an unverified transitive dependency.

---

## 2. The industry: how mature organisations run a controlled vocabulary

### Standards

| Source | What it is | What it contributes |
|--------|-----------|---------------------|
| **W3C SKOS Reference** (Recommendation, 18 Aug 2009) and **SKOS Primer** | RDF data model for thesauri, taxonomies and glossaries | Concepts with URIs. Labels `prefLabel` (at most one per language), `altLabel` and `hiddenLabel` (for search and indexing; not shown to readers), which must not overlap. Notes `definition`, `scopeNote`, `editorialNote`, `changeNote`. Semantic relations `broader`/`narrower`/`related`. **Mapping** relations between schemes: `exactMatch` (transitive), `closeMatch`, `broadMatch`, `narrowMatch`, `relatedMatch`. `ConceptScheme` and `Collection` for grouping. |
| **ISO 25964-1:2011** (thesauri for information retrieval) | How to build, display and *manage* a thesaurus, plus an import/export data model | Editorial discipline: one preferred term per concept, equivalence/hierarchy/association rules, scope notes, change management. A second edition ("Thesauri for information retrieval, management and use") is at final draft. |
| **ISO 25964-2:2013** (interoperability with other vocabularies) | Rules for mapping between vocabularies. Reviewed and confirmed in 2023. | Equivalence, hierarchical and associative mappings. NISO and the ISO editor describe SKOS as the way to publish 25964-2 mappings on the web (`exactMatch`, `broadMatch`/`narrowMatch`, `relatedMatch`). 25964-2 also defines "compound equivalence", which SKOS cannot express. |
| **ISO 30042:2019 TBX** (TermBase eXchange) | Concept-oriented XML exchange format for terminology databases, from the localisation industry | The standard for translation and authoring termbases: term status (preferred/admitted/deprecated) and per-language terms. Overkill without translation. |
| **schema.org `DefinedTerm` / `DefinedTermSet`** | Web markup for "a word, name, acronym or phrase with a formal definition" | `name`, `description`, `termCode`, `inDefinedTermSet` / `hasDefinedTerm`. A `VideoObject` can point to terms through `about` / `mentions` (inherited from `CreativeWork`), and has `transcript` and `hasPart` → `Clip` for chapters. Google documents rich results for `VideoObject`/`Clip`, but **none for `DefinedTerm`** that I could find. Treat `DefinedTerm` as machine-readability (search engines, LLM crawlers), not as a rich-result feature. `termCode` is still marked "new" in schema.org. |
| **OASIS DITA 1.2/1.3 `glossentry`** | XML topic type for glossary entries in structured authoring | `glossterm` (preferred), `glossSurfaceForm` (first-use display form, for example "Anti-lock Braking System (ABS)"), `glossAlt` → `glossAcronym`/`glossAbbreviation`/`glossSynonym` with usage and status. `<abbreviated-form keyref=…>` renders the surface form on first mention and the short form afterwards. This is the most mature *authoring-side* glossary model: one entry drives both definition and first-use expansion. |

### How documentation organisations do it in practice

- **Google developer documentation style guide: word list.** A usage list, not definitions. The list itself says that for technical definitions you should check the authoritative documentation. Entries carry status: "avoid", "use with caution" and platform-specific notes.
  Falls back to Merriam-Webster for spelling. Changes are tracked in a public "what's new" log.
- **Microsoft Writing Style Guide.** An A–Z word list plus *term collections* (accessibility, cloud computing, bits and bytes, and so on). It is also a usage list, with term changes logged publicly (for example, "timeout" became one word in April 2025).
- **GitLab documentation.** A "Recommended word list" maintained by the Technical Writing team. Many entries **name the Vale rule that enforces them** (InclusionCultural, LatinTerms, CurrentStatus, FutureTense).
  This is the clearest public example of "automation over documentation" for vocabulary: the list is enforced in CI, not just published.
- **Kubernetes.** The glossary is **structured content, one file per term**, under `content/en/docs/reference/glossary/` in the website repo.
  Front matter carries an id, title, link, short description, aliases (`aka`) and tags *(field names from memory; the directory layout and shortcodes were confirmed against kubernetes.io)*.
  Pages call `{{< glossary_tooltip term_id="…" >}}` for a linked tooltip and `{{< glossary_definition >}}` to reuse a definition.
  This is the closest documentation-site analogue to what the lab needs: an ID-keyed single source that generates both the glossary page and the inline tooltips.
- **NIST CSRC glossary.** An aggregated glossary drawn from NIST publications and CNSSI 4009. The same term can have **several definitions, each tied to its source publication**, and NIST asks users to cite the source document, not the glossary.
  Terms change as publications are issued or withdrawn. Lesson: provenance per definition. I found no download option, so this is unconfirmed.
- **Broadcast and media (BBC).** BBC publishes linked-data ontologies (Core Concepts, Programmes) and described its topics as a controlled vocabulary of concepts that programmes and pages are tagged against, with mappings to external vocabularies.
  This is the established pattern for "one vocabulary across text and video": **the video is tagged with concept IDs; it does not carry its own glossary.** The W3C case study is from 2010. I did not find a current official description.

### Video specifically

- Spoken language drifts from written language. A talk uses metaphors (*the bouncer*), shortenings and spoken forms that a written glossary would never use as preferred terms.
  ISO 25964 and SKOS handle this through equivalence (`altLabel`) when it is the same concept, and through association or mapping (`related`, `closeMatch`) when the metaphor is broader or narrower than the formal term.
- Transcription vocabularies are a *derived* output. OpenAI's Whisper guidance supports passing a spelling list of names and terms in the prompt, but calls it "not especially reliable". Their recommended pattern is prompt plus post-correction against the list.
  A user report says `initial_prompt` applies only to the first window. So the video pipeline needs a **term list for post-correction of captions**, generated from the vocabulary (all `prefLabel` + `altLabel` + `hiddenLabel` misspellings → `prefLabel` spelling).
- schema.org `VideoObject.about`/`mentions` pointing at `DefinedTerm` URIs is the standard way to state in markup that a video covers a concept. The site already emits `VideoObject` JSON-LD (`overrides/partials/video-ld.html`), so this is a small addition.

### What counts as the gold standard

- **Representation:** SKOS. It is the only open W3C standard that covers concepts, multiple labels, definitions, relations *and* cross-vocabulary mappings. ISO 25964-2 points to it for publishing mappings.
- **Editorial practice:** ISO 25964-1 (one concept → one preferred label, explicit equivalents, scope notes, change notes).
- **Authoring use in documentation:** DITA `glossentry` + `abbreviated-form` (first-use expansion), and the Kubernetes ID-keyed tooltip shortcodes.
- **Enforcement:** GitLab-style word list wired into Vale in CI.
- **Web publication:** schema.org `DefinedTermSet` + `VideoObject.about`.

No single organisation I found publicly does all five for a documentation site. The combination is the target.

---

## 3. Options for the lab

### (a) One SKOS source generates the site glossary and the video term list

One YAML file (or one file per scheme) in SKOS shape. Concepts have stable IDs. Video and talk words are `altLabel`s, or their own concepts in a second `ConceptScheme` within the same source, mapped with `closeMatch`/`related`/`broadMatch`. A local hook generates:

1. `docs/glossary/index.md` (or renders it on the fly)
2. `includes/abbreviations.md` (tooltips for every label variant)
3. JSON-LD `DefinedTermSet` on the glossary page, and `about`/`mentions` on video posts
4. `vocabulary.ttl` / `.jsonld` download (real SKOS, so it can be validated and exchanged)
5. `video-terms.txt` / JSON for Whisper prompts and caption post-correction
6. Optionally, a Vale `substitution` rule from `hiddenLabel`/deprecated forms → `prefLabel`

- **Build cost:** about 1.5–2 days. Schema and validator, migrating 56 entries (41 defined + 15 acronyms), the hook, tests in `scripts/tests`, and a first pass of video terms from the published talk.
- **Upkeep:** one edit per term, in one place. Drift between glossary and tooltips disappears by construction. Adding a video adds labels and mappings, not a second list.
- **Agent use:** best of the three. One machine-readable file with IDs. An agent can check "is this term defined, and what is its preferred label?" before writing, can lint captions, and can map a talk's words to site concepts. The SKOS export is a format LLMs already know.
- **Risk:** a hand-rolled hook to maintain. YAML-to-SKOS conversion must be right, so it needs a validator test that checks for no duplicate `prefLabel` and no overlap between pref, alt and hidden labels.

### (b) Site glossary and video vocabulary kept separate, linked by mappings

Two lists. The site glossary stays roughly as is, ideally with IDs added. The video vocabulary is a separate list owned by the video workflow. A mapping file (SKOS `exactMatch`/`closeMatch` pairs) joins them, following the ISO 25964-2 model.

- **Build cost:** about 0.5–1 day for the video list and mapping file. The site glossary needs IDs first, or the mappings point at heading text.
- **Upkeep:** highest. Three artefacts (glossary, video list, mappings), plus today's glossary/tooltip duplication unless that is also fixed. Mappings rot silently when either side renames a term.
  ISO 25964-2 exists precisely because cross-vocabulary mapping is a maintenance burden; it is the right answer for vocabularies with **different owners**, and the lab has one owner.
- **Agent use:** weaker. An agent has to consult three files and trust that the mappings are current.
- **When it is right:** if the video vocabulary must evolve on a different cadence or be shared outside the lab (for example, a talk series co-owned with others).

### (c) Other options

- **(c1) Status quo plus Vale.** Keep the two files and add a Vale word list. Cost: half a day. It fixes usage consistency, not definitions or video terms. Duplication remains.
- **(c2) Third-party glossary plugin (`mkdocs-ezglossary-plugin`).** Definitions as definition lists with `section:term` syntax and `<section:term>` links, which gives real linking and reference summaries. Cost: about 1 day.
  Adds an external dependency (against the repo's current supply-chain stance), has no SKOS, no variants, no export and no video side. Only better than today on linking.
- **(c3) Kubernetes-style, one Markdown file per term** with front matter (id, labels, definition, related), rendered by a hook. Same capability as (a) for the site, and friendlier diffs. SKOS export is still possible from the front matter.
  This is a valid *storage* variant of (a), worth choosing if the term count grows past about 150 or if per-term pages are wanted for SEO.

### Comparison

| | (a) One SKOS source | (b) Separate + mappings | (c1) Vale only | (c2) ezglossary | (c3) File per term |
|---|---|---|---|---|---|
| Initial cost | 1.5–2 d | 0.5–1 d (+ IDs) | 0.5 d | 1 d | 2 d |
| Sources to keep in sync | 1 | 3 | 2 (as today) + list | 1–2 | 1 (many files) |
| Glossary/tooltip drift | eliminated | remains unless fixed | remains | reduced | eliminated |
| Video term list | generated | hand-kept | none | none | generated |
| Standards-conformant export | SKOS + schema.org | partial (mappings only) | no | no | SKOS + schema.org |
| New third-party dependency | none | none | Vale (CI binary) | yes | none |
| Agent use | high | medium | low | low–medium | high |

### Recommendation

**Option (a), with the video vocabulary as its own `ConceptScheme` inside the same source.** This answers the "how tightly intertwined" question: **one source, two schemes, explicit mappings.**

- Video words that mean the same thing as a site term become `altLabel`s of that concept.
- Metaphors that frame a concept differently (*the bouncer* for an admission/enforcement gate, *the funnel* for privilege narrowing) become their own concepts in the talk scheme, with `skos:closeMatch` / `skos:related` to the site concept.
  They keep their identity in the video world and stay linked to the site.
- The website glossary renders the site scheme and lists "also called in talks: …" from the mappings. The video term list renders both.

This gives the decoupling that (b) offers without (b)'s three-way upkeep. Add the Vale substitution rule (c1) as a generated output later. Use per-term files (c3) only if the term count grows.

### Decisions needed from the owner

1. **Approve option (a)?** Alternative: (b) if the video vocabulary will be co-owned outside the lab.
2. **Concept URI form:** `…/glossary/#id` (no new pages) or `…/vocab/id` (dereferenceable per-term URIs, which needs per-term pages, that is, c3 storage). Recommended: `#id` now. Switching later costs redirects.
3. **Glossary placement:** keep it in the footer only, or put it back in navigation once content pages link to it. Linking from content (auto-link on first mention, DITA-style) is the larger usability gain.

### Not verified

- Kubernetes glossary front-matter field names (directory and shortcodes verified; fields from memory).
- Whether NIST CSRC offers a bulk glossary download.
- Current state of the BBC controlled vocabulary (only the 2010 W3C case study and the ontology pages were found).
- Effort estimates are judgement, not measured.

---

## Sources

- W3C, *SKOS Simple Knowledge Organization System Reference*, Recommendation 18 Aug 2009: <https://www.w3.org/TR/skos-reference/>; namespace document <https://www.w3.org/2004/02/skos/core>; Primer <https://www.w3.org/TR/skos-primer/>
- NISO, ISO 25964 overview and SKOS correspondence: <https://www.niso.org/schemas/iso25964>, <https://www.niso.org/standards-committees/iso-25964>
- ISO 25964-2:2013 record: <https://www.iso.org/standard/53658.html>; ISO 25964-1 second edition (FDIS): <https://www.iso.org/standard/86713.html>
- S. Dextre Clarke, ISKO UK 2011 slides (ISO 25964 ↔ SKOS mapping table): <https://zenodo.org/records/8287211/files/2011-07-05-slides-ISKOUK-Conference-SDextreClarke.pdf>
- ISO 30042:2019 TBX: <https://www.iso.org/standard/62510.html>
- schema.org: <https://schema.org/DefinedTerm>, <https://schema.org/DefinedTermSet>, <https://schema.org/inDefinedTermSet>, <https://schema.org/transcript>
- Google Search Central, video structured data (`VideoObject`, `Clip`): <https://developers.google.com/search/docs/data-types/video>
- OASIS DITA 1.2:
  `glossentry` <https://docs.oasis-open.org/dita/v1.2/os/spec/langref/glossentry.html>, `glossSurfaceForm` <https://docs.oasis-open.org/dita/v1.2/os/spec/langref/glossSurfaceForm.html>, `glossAlt` <https://docs.oasis-open.org/dita/v1.2/os/spec/langref/glossAlt.html>, `abbreviated-form` <https://docs.oasis-open.org/dita/v1.2/os/spec/langref/abbreviated-form.html>;
  DITA 1.3 glossentry elements <https://docs.oasis-open.org/dita/dita/v1.3/os/part2-tech-content/langRef/containers/glossentry-elements.html>
- Google developer documentation style guide, word list: <https://developers.google.com/style/wordlist>; what's new <https://developers.google.com/style/whats-new>
- Microsoft Writing Style Guide: <https://learn.microsoft.com/style-guide/welcome/>; what's new <https://learn.microsoft.com/en-us/style-guide/welcome/whats-new>
- GitLab, Recommended word list: <https://docs.gitlab.com/development/documentation/styleguide/word_list/>; Vale substitution issue <https://gitlab.com/gitlab-org/gitlab/-/issues/202335>
- Kubernetes, custom Hugo shortcodes (`glossary_tooltip`, `glossary_definition`): <https://kubernetes.io/docs/contribute/style/hugo-shortcodes/>; glossary <https://kubernetes.io/docs/reference/glossary/>
- NIST CSRC glossary: <https://csrc.nist.gov/glossary>
- BBC ontologies: <https://iptc.org/thirdparty/bbc-ontologies/>; W3C case study <https://www.w3.org/2001/sw/sweo/public/UseCases/BBC>
- OpenAI cookbook, Whisper prompting and misspelling correction: <https://developers.openai.com/cookbook/examples/whisper_prompting_guide>, <https://developers.openai.com/cookbook/examples/whisper_correct_misspelling>; initial_prompt window limit (user report) <https://github.com/openai/whisper/pull/2070>
- mkdocs-ezglossary-plugin: <https://github.com/realtimeprojects/mkdocs-ezglossary>
