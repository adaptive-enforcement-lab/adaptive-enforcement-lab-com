# Contributing

Contributions to Adaptive Enforcement Lab documentation are welcome.

## Quick Start

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install mkdocs-material
mkdocs serve
```

## Documentation Standards

### Writing Style

- Tactical and direct
- Short sentences, real verbs
- Educational without being preachy
- Code examples over lengthy explanations

### Formatting

- Use MkDocs Material admonitions for tips, warnings, and examples
- Mermaid diagrams use Ghostty Hardcore theme colors
- YAML for workflow examples, bash for scripts
- Tables for permissions and configuration options

### Mermaid Diagrams

Apply the Ghostty Hardcore color palette:

```text
Background:  #1b1d1e
Foreground:  #f8f8f3
Orange:      #fd971e
Cyan:        #65d9ef
Purple:      #9e6ffe
Green:       #a7e22e
Pink:        #f92572
Gray:        #515354
```

### File Structure

New operator manual content goes in `docs/operator-manual/`. Group related topics into directories with an `index.md` overview.

### Blog Posts

Blog posts live in `docs/blog/posts/` with filename format `YYYY-MM-DD-slug.md`.

**Required frontmatter:**

```yaml
---
date: 2025-01-15
provenance: human
authors:
  - mark
categories:
  - DevSecOps
  - Automation
description: >-
  A concise summary for RSS feeds and social sharing.
  Keep under 160 characters for optimal display.
slug: url-friendly-post-slug
---
```

**RSS Feed considerations:**

- The `description` field is used for RSS feed item summaries
- Use `<!-- more -->` to mark the excerpt boundary
- Keep content above `<!-- more -->` clean - avoid MkDocs-specific syntax (admonitions, tabs) as RSS readers won't render them
- Mermaid diagrams and admonitions should appear after the `<!-- more -->` marker
- RSS feeds use excerpts by industry standard - full content stays on the site

**Content structure:**

```markdown
# Post Title

Opening hook paragraph - appears in RSS feed.

<!-- more -->

## Rest of content

!!! tip "Admonitions work here"
    After the more marker, use full MkDocs features.
```

### Provenance

The public author of every page is `mark`. The content-machine pipeline never appears as an author or co-author on the published site.
Its involvement is recorded internally, in git history, pull requests, the changelog and the `provenance` frontmatter key. Every page under `docs/` (except `docs/includes/`) carries that key:

- `human`: written by a human.
- `human_edited`: drafted by the content-machine pipeline, then edited by a human.
- `machine`: drafted by the content-machine pipeline and merged without human edits.

Whatever the value, blog posts list `authors: [mark]`, and any other page that lists authors lists only `mark`. The site does not render the `provenance` value: no byline, author page, note, feed entry or metadata shows it to a reader.

Machine drafts arrive as `machine`. The reviewer keeps that label or changes it to `human_edited` before merging, after reading the edit ratio between the pipeline's commit and the PR head.

`scripts/check-provenance.sh` runs as a pre-commit hook and in CI. It fails a page with no or an unknown `provenance` value, a page that lists `content-machine` as an author,
a blog post whose authors are not exactly `[mark]`, and a file that claims `human` although its first commit (renames followed) is by `ael-content-machine[bot]`.

## Glossary and Vocabulary

Every glossary term lives in one file, `vocabulary.yml` at the repository root, in SKOS shape. Nothing in `docs/` holds a definition: `hooks/vocabulary.py` builds the rest at build time.

- The glossary page (`/glossary/`), with an anchor per term (`#id`).
- A tooltip on every exact, case-sensitive use of a website term's labels.
- A link from the first use of each website term on a page to its glossary entry.
- A schema.org `DefinedTermSet` on the glossary page.
- `glossary/vocabulary.ttl` (SKOS) and `glossary/video-terms.txt` / `.json`, the spellings for transcription prompts and caption checks.

The file holds two schemes. **Website** terms are the site's written words. **Video** terms are the words a talk uses, each with a definition taken from the talk and a `source` (talk, time, slides).
Where a talk uses different words for a site concept, link the two with `match` (`exact`, `close`, `broad`, `narrow` or `related`) instead of copying the definition.

A source is a talk or a cited work. A talk that is recorded but not yet published has no `video`,
so its terms take no time and cite slides by title (`slides: ["Warn before you block."]`).
When the talk is published, add `video` and `post` to the source: the build then fails until every term from it has a time.
A cited work, such as the primary source of a model the talk credits, takes a `url`.

To link a term by hand, use its anchor: `[OPA](../glossary/index.md#opa)`. `mkdocs build --strict` fails on an invalid `vocabulary.yml` and on a link to a glossary anchor that has no entry. Hook tests: `python3 -m unittest scripts/tests/test_vocabulary.py`.

## Pre-commit Hooks

The repository uses markdownlint. Run `pre-commit install` to set up hooks locally.

## Pull Requests

- Clear, descriptive titles
- Reference any related issues
- One logical change per PR
- Ensure `mkdocs build` succeeds

## Questions

Open an issue for questions or discussion.
