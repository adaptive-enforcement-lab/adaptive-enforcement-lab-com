"""Controlled vocabulary: one SKOS-shaped source, every glossary output.

Reads vocabulary.yml at the repository root and, at build time:

- validates it, and stops the build on any error;
- generates the glossary page (glossary/index.md, never written to docs/);
- appends the website labels as abbreviations to every page, so the abbr
  extension renders them as tooltips;
- links the first use of each website term on a page to its glossary entry;
- adds a schema.org DefinedTermSet (JSON-LD) to the glossary page;
- publishes a SKOS export (glossary/vocabulary.ttl) and the video and caption
  term list (glossary/video-terms.txt, glossary/video-terms.json);
- warns, which fails `mkdocs build --strict`, on a link to a glossary anchor
  that has no entry.
"""

from __future__ import annotations

import html
import json
import logging
import os
import re
from dataclasses import dataclass, field

import yaml
from mkdocs.exceptions import PluginError
from mkdocs.structure.files import File, Files
from mkdocs.utils import get_relative_url

log = logging.getLogger("mkdocs.hooks.vocabulary")

SOURCE = "vocabulary.yml"
GLOSSARY = "glossary/index.md"
TURTLE = "glossary/vocabulary.ttl"
TERMS_TXT = "glossary/video-terms.txt"
TERMS_JSON = "glossary/video-terms.json"
GENERATED = (TURTLE, TERMS_TXT, TERMS_JSON)

WEBSITE, VIDEO = "website", "video"
ABBREVIATIONS = "abbreviations"
MATCH = {
    "exact": "exactMatch",
    "close": "closeMatch",
    "broad": "broadMatch",
    "narrow": "narrowMatch",
    "related": "relatedMatch",
}
INVERSE = {"exact": "exact", "close": "close", "broad": "narrow", "narrow": "broad", "related": "related"}
MATCH_WORDS = {"exact": "same concept", "close": "close match", "broad": "broader", "narrow": "narrower",
               "related": "related"}
CONCEPT_KEYS = {"id", "scheme", "collection", "pref", "expansion", "alt", "hidden", "definition", "tooltip",
                "see", "broader", "related", "match", "source"}
SOURCE_KEYS = {"id", "title", "video", "post", "slides", "url"}
ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


# ---------------------------------------------------------------------------
# Model and validation


@dataclass
class Concept:
    id: str
    scheme: str
    pref: str
    collection: str | None = None
    expansion: str | None = None
    alt: list[str] = field(default_factory=list)
    hidden: list[str] = field(default_factory=list)
    definition: str = ""
    tooltip: str | None = None
    see: list[dict] = field(default_factory=list)
    broader: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)
    match: dict[str, list[str]] = field(default_factory=dict)
    source: dict | None = None
    # Derived after loading
    narrower: list[str] = field(default_factory=list)
    matched_by: dict[str, list[str]] = field(default_factory=dict)

    @property
    def labels(self) -> list[str]:
        """Labels shown as tooltips and linked on first use (website terms only)."""
        return [self.pref, *self.alt]

    @property
    def heading(self) -> str:
        name = self.pref[:1].upper() + self.pref[1:]
        return f"{name} ({self.expansion})" if self.expansion else name

    @property
    def short(self) -> str:
        """Hover text: the tooltip, or the definition's first sentence, after the expansion."""
        text = self.tooltip
        if text is None and self.definition:
            first = re.match(r"(.+?[.!?])(?:\s|$)", self.definition.strip(), re.S)
            text = (first.group(1) if first else self.definition).strip().rstrip(".")
        text = " ".join((text or "").split())
        if self.expansion:
            return f"{self.expansion} - {text}" if text else self.expansion
        return text


@dataclass
class Vocabulary:
    schemes: dict[str, dict]
    collections: dict[str, dict]
    sources: dict[str, dict]
    concepts: dict[str, Concept]

    def in_scheme(self, scheme: str) -> list[Concept]:
        return [c for c in self.concepts.values() if c.scheme == scheme]

    @property
    def website_labels(self) -> dict[str, str]:
        return {label: c.id for c in self.in_scheme(WEBSITE) for label in c.labels}

    @property
    def anchors(self) -> set[str]:
        return set(self.concepts) | set(self.collections) | set(self.schemes)


def _list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def load(path: str, docs_dir: str | None = None) -> Vocabulary:
    """Load and validate the vocabulary. Raises ValueError listing every problem."""
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    errors: list[str] = []
    schemes = {s["id"]: s for s in (raw.get("schemes") or [])}
    collections = {c["id"]: c for c in (raw.get("collections") or [])}
    sources = {s["id"]: s for s in (raw.get("sources") or [])}
    concepts: dict[str, Concept] = {}

    for sid, src in sources.items():
        unknown = set(src) - SOURCE_KEYS
        if unknown:
            errors.append(f"source {sid}: unknown keys {sorted(unknown)}")
        if not src.get("title"):
            errors.append(f"source {sid}: title is required")

    for entry in (raw.get("concepts") or []):
        cid = entry.get("id", "?")
        unknown = set(entry) - CONCEPT_KEYS
        if unknown:
            errors.append(f"{cid}: unknown keys {sorted(unknown)}")
        if not ID.match(str(cid)):
            errors.append(f"{cid}: id must be lowercase kebab-case")
        if cid in concepts or cid in collections or cid in schemes:
            errors.append(f"{cid}: duplicate id")
        match = entry.get("match") or {}
        bad = set(match) - set(MATCH)
        if bad:
            errors.append(f"{cid}: unknown match types {sorted(bad)}")
        concepts[cid] = Concept(
            id=cid,
            scheme=entry.get("scheme", WEBSITE),
            pref=str(entry.get("pref", "")).strip(),
            collection=entry.get("collection"),
            expansion=entry.get("expansion"),
            alt=_list(entry.get("alt")),
            hidden=_list(entry.get("hidden")),
            definition=(entry.get("definition") or "").strip(),
            tooltip=entry.get("tooltip"),
            see=_list(entry.get("see")),
            broader=_list(entry.get("broader")),
            related=_list(entry.get("related")),
            match={k: _list(v) for k, v in match.items()},
            source=entry.get("source"),
        )

    prefs: dict[tuple[str, str], str] = {}
    inline: dict[str, str] = {}
    for c in concepts.values():
        if c.scheme not in schemes:
            errors.append(f"{c.id}: unknown scheme {c.scheme!r}")
        if not c.pref:
            errors.append(f"{c.id}: pref is required")
        if not c.definition and not c.expansion:
            errors.append(f"{c.id}: needs a definition (or an expansion, for an abbreviation)")
        if c.scheme == WEBSITE and c.collection not in collections:
            errors.append(f"{c.id}: website terms need a known collection, got {c.collection!r}")
        if c.scheme == VIDEO:
            if c.collection:
                errors.append(f"{c.id}: video terms take no collection")
            src = c.source or {}
            ref = sources.get(src.get("ref"))
            if ref is None:
                errors.append(f"{c.id}: video terms need source.ref (a known source)")
            elif ref.get("video") and not isinstance(src.get("at"), int):
                errors.append(f"{c.id}: source {src['ref']} has a video, so source.at (seconds) is required")
            elif "at" in src and not isinstance(src["at"], int):
                errors.append(f"{c.id}: source.at must be whole seconds")
        elif c.source:
            errors.append(f"{c.id}: only video terms take a source")
        labels = [c.pref, *c.alt, *c.hidden] + ([c.expansion] if c.expansion else [])
        if len(labels) != len(set(labels)):
            errors.append(f"{c.id}: pref, expansion, alt and hidden labels must not repeat")
        for label in labels:
            if not label or "\n" in label or "]" in label:
                errors.append(f"{c.id}: invalid label {label!r}")
        key = (c.scheme, c.pref.casefold())
        if key in prefs:
            errors.append(f"{c.id}: pref {c.pref!r} already used by {prefs[key]} in scheme {c.scheme}")
        prefs[key] = c.id
        if c.scheme == WEBSITE:
            for label in c.labels:
                if label in inline:
                    errors.append(f"{c.id}: label {label!r} already belongs to {inline[label]}")
                inline[label] = c.id
        if c.tooltip is not None and "\n" in c.tooltip:
            errors.append(f"{c.id}: tooltip must be one line")
        for target in c.broader + c.related:
            t = concepts.get(target)
            if t is None or t.scheme != c.scheme or t.id == c.id:
                errors.append(f"{c.id}: broader/related {target!r} must be another term in the same scheme")
        for kind, targets in c.match.items():
            for target in targets:
                t = concepts.get(target)
                if t is None or t.scheme == c.scheme:
                    errors.append(f"{c.id}: match {kind} {target!r} must be a term in the other scheme")
        for ref in c.see:
            page = ref.get("page", "")
            if not ref.get("title") or not page:
                errors.append(f"{c.id}: see entries need title and page")
            elif docs_dir and not os.path.isfile(os.path.join(docs_dir, page)):
                errors.append(f"{c.id}: see page {page!r} does not exist")

    if errors:
        raise ValueError("\n".join(errors))

    for c in concepts.values():
        for target in c.broader:
            concepts[target].narrower.append(c.id)
        for kind, targets in c.match.items():
            for target in targets:
                concepts[target].matched_by.setdefault(INVERSE[kind], []).append(c.id)
    return Vocabulary(schemes, collections, sources, concepts)


# ---------------------------------------------------------------------------
# Renderers


def _video_url(vocab: Vocabulary, c: Concept) -> str | None:
    src = vocab.sources[c.source["ref"]]
    if src.get("video") and isinstance(c.source.get("at"), int):
        return f"{src['video']}?t={c.source['at']}"
    return None


def _source_url(vocab: Vocabulary, c: Concept) -> str | None:
    """The source as a link: the video at the term's time, or the cited work."""
    return _video_url(vocab, c) or vocab.sources[c.source["ref"]].get("url")


def _slide_text(slides) -> str:
    """Slide numbers ("15-19") as given; slide titles, for a deck that is not published, in quotes."""
    if isinstance(slides, list):
        word = "slide" if len(slides) == 1 else "slides"
        return f"{word} " + ", ".join(f"\u201c{s}\u201d" for s in slides)
    word = "slide" if str(slides).isdigit() else "slides"
    return f"{word} {slides}"


def _source_text(vocab: Vocabulary, c: Concept) -> str:
    """Plain-text form of the source, for the SKOS export when there is no URL."""
    src = vocab.sources[c.source["ref"]]
    slides = c.source.get("slides")
    return src["title"] + (f", {_slide_text(slides)}" if slides else "")


def _timestamp(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


def _refs(vocab: Vocabulary, ids: list[str]) -> str:
    return ", ".join(f"[{vocab.concepts[i].pref}](#{i})" for i in ids)


def _relations(vocab: Vocabulary, c: Concept) -> list[str]:
    lines = []
    if c.alt:
        lines.append("**Also called**: " + ", ".join(c.alt))
    if c.broader:
        lines.append("**Part of**: " + _refs(vocab, c.broader))
    if c.narrower:
        lines.append("**Includes**: " + _refs(vocab, c.narrower))
    if c.related:
        lines.append("**See also**: " + _refs(vocab, c.related))
    label = "In the videos" if c.scheme == WEBSITE else "On the website"
    links = []
    for kind, targets in list(c.match.items()) + list(c.matched_by.items()):
        links += [f"[{vocab.concepts[t].pref}](#{t}) ({MATCH_WORDS[kind]})" for t in targets]
    if links:
        lines.append(f"**{label}**: " + ", ".join(links))
    return lines


def render_glossary(vocab: Vocabulary, repo_url: str) -> str:
    out = [
        "---",
        "title: Glossary",
        "description: >-",
        "  Terms used across Adaptive Enforcement Lab, from supply chain security to policy-as-code,",
        "  and the words the lab's talks use for them.",
        "provenance: human",
        "---",
        "",
        "# Glossary",
        "",
        '!!! abstract "One vocabulary"',
        "",
        f"    Every term here comes from one source file, [`vocabulary.yml`]({repo_url}/blob/main/{SOURCE}).",
        "    The same file drives the tooltips, the link on a term's first use on each page,",
        "    and the term list for the videos. Where a talk uses different words from the site,",
        "    the two entries link to each other.",
        "",
        "**Downloads**: [SKOS vocabulary (Turtle)](vocabulary.ttl) |"
        " [Video term list (text)](video-terms.txt) | [Video term list (JSON)](video-terms.json)",
        "",
        f'<span id="{WEBSITE}"></span>',
        "",
    ]
    for col in vocab.collections.values():
        members = [c for c in vocab.in_scheme(WEBSITE) if c.collection == col["id"]]
        if not members:
            continue
        out += [f"## {col['title']} {{#{col['id']}}}", ""]
        if col["id"] == ABBREVIATIONS:
            out += ["| Abbreviation | Stands for |", "|---|---|"]
            for c in members:
                extra = "".join(f"; {line}" for line in _relations(vocab, c))
                out.append(f'| <span id="{c.id}"></span>{c.pref} | {c.expansion or c.short}{extra} |')
            out.append("")
        else:
            for c in members:
                out += [f"### {c.heading} {{#{c.id}}}", "", c.definition, ""]
                out += [line + "\n" for line in _relations(vocab, c)]
                if c.see:
                    out += ["**Related**: " + " | ".join(f"[{s['title']}](../{s['page']})" for s in c.see), ""]
        out += ["---", ""]

    scheme = vocab.schemes[VIDEO]
    out += [f"## {scheme['title']} {{#{VIDEO}}}", "", " ".join(scheme["description"].split()), ""]
    for c in vocab.in_scheme(VIDEO):
        src = vocab.sources[c.source["ref"]]
        slides = c.source.get("slides")
        first_slide = re.match(r"\d+", str(slides or "")) if not isinstance(slides, list) else None
        video = _video_url(vocab, c)
        if video:
            source = f"**Source**: [{src['title']}, {_timestamp(c.source['at'])}]({video})"
        elif src.get("url"):
            source = f"**Source**: [{src['title']}]({src['url']})"
        else:
            source = f"**Source**: {src['title']}"
        if slides and first_slide and src.get("slides"):
            source += f", [{_slide_text(slides)}](../{src['slides']}#page={first_slide.group(0)})"
        elif slides:
            source += f", {_slide_text(slides)}"
        if src.get("post"):
            source += f" | [post](../{src['post']})"
        out += [f"### {c.heading} {{#{c.id}}}", "", c.definition, ""]
        out += [line + "\n" for line in _relations(vocab, c)]
        out += [source, ""]
    return "\n".join(out)


def abbreviation_block(vocab: Vocabulary) -> str:
    return "\n".join(f"*[{c_label}]: {vocab.concepts[cid].short}" for c_label, cid in vocab.website_labels.items())


def _uri(base: str, ident: str) -> str:
    return f"{base}#{ident}"


def render_jsonld(vocab: Vocabulary, base: str) -> str:
    sets = []
    for sid, scheme in vocab.schemes.items():
        terms = []
        for c in vocab.in_scheme(sid):
            term = {
                "@type": "DefinedTerm",
                "@id": _uri(base, c.id),
                "name": c.pref,
                "termCode": c.id,
                "url": _uri(base, c.id),
                "inDefinedTermSet": _uri(base, sid),
                "description": " ".join((c.definition or c.expansion or "").split()),
            }
            alternate = ([c.expansion] if c.expansion else []) + c.alt
            if alternate:
                term["alternateName"] = alternate
            terms.append(term)
        sets.append({
            "@type": "DefinedTermSet",
            "@id": _uri(base, sid),
            "name": scheme["title"],
            "description": " ".join(scheme["description"].split()),
            "url": _uri(base, sid),
            "hasDefinedTerm": terms,
        })
    data = {"@context": "https://schema.org", "@graph": sets}
    # Escape "<" so no string can close the script element.
    return json.dumps(data, ensure_ascii=False, indent=1).replace("<", "\\u003c")


def _lit(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    return f'"{escaped}"@en'


def render_turtle(vocab: Vocabulary, base: str, page_url) -> str:
    """SKOS in Turtle. page_url maps a docs path to its absolute URL."""
    out = [
        "# SKOS export of the Adaptive Enforcement Lab vocabulary. Generated from vocabulary.yml.",
        "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .",
        "@prefix dct: <http://purl.org/dc/terms/> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        f"@prefix ael: <{base}#> .",
        "",
    ]
    for sid, scheme in vocab.schemes.items():
        tops = [c.id for c in vocab.in_scheme(sid) if not c.broader]
        out += [
            f"ael:{sid} a skos:ConceptScheme ;",
            f"    dct:title {_lit(scheme['title'])} ;",
            f"    dct:description {_lit(' '.join(scheme['description'].split()))} ;",
            "    skos:hasTopConcept " + ", ".join(f"ael:{t}" for t in tops) + " .",
            "",
        ]
    for col in vocab.collections.values():
        members = [c.id for c in vocab.in_scheme(WEBSITE) if c.collection == col["id"]]
        if members:
            out += [
                f"ael:{col['id']} a skos:Collection ;",
                f"    skos:prefLabel {_lit(col['title'])} ;",
                "    skos:member " + ", ".join(f"ael:{m}" for m in members) + " .",
                "",
            ]
    related_back: dict[str, list[str]] = {}
    for c in vocab.concepts.values():
        for r in c.related:
            related_back.setdefault(r, []).append(c.id)
    for c in vocab.concepts.values():
        props = [("skos:inScheme", [f"ael:{c.scheme}"])]
        if not c.broader:
            props.append(("skos:topConceptOf", [f"ael:{c.scheme}"]))
        props.append(("skos:prefLabel", [_lit(c.pref)]))
        alts = ([c.expansion] if c.expansion else []) + c.alt
        if alts:
            props.append(("skos:altLabel", [_lit(a) for a in alts]))
        if c.hidden:
            props.append(("skos:hiddenLabel", [_lit(h) for h in c.hidden]))
        if c.definition:
            props.append(("skos:definition", [_lit(" ".join(c.definition.split()))]))
        for prop, ids in (("skos:broader", c.broader), ("skos:narrower", c.narrower),
                          ("skos:related", sorted(set(c.related + related_back.get(c.id, []))))):
            if ids:
                props.append((prop, [f"ael:{i}" for i in ids]))
        for kind, targets in list(c.match.items()) + list(c.matched_by.items()):
            props.append((f"skos:{MATCH[kind]}", [f"ael:{t}" for t in targets]))
        if c.see:
            props.append(("rdfs:seeAlso", [f"<{page_url(s['page'])}>" for s in c.see]))
        if c.source:
            url = _source_url(vocab, c)
            props.append(("dct:source", [f"<{url}>" if url else _lit(_source_text(vocab, c))]))
        body = " ;\n".join(f"    {p} " + ", ".join(v) for p, v in props)
        out += [f"ael:{c.id} a skos:Concept ;", body + " .", ""]
    return "\n".join(out)


def render_term_list(vocab: Vocabulary, base: str) -> tuple[str, str]:
    """Spellings for transcription prompts and caption checks: every preferred and alternative label."""
    entries, seen, lines = [], set(), []
    for c in vocab.concepts.values():
        forms = [c.pref] + ([c.expansion] if c.expansion else []) + c.alt
        entries.append({
            "id": c.id,
            "scheme": c.scheme,
            "write": c.pref,
            "forms": forms,
            "hidden": c.hidden,
            "url": _uri(base, c.id),
        })
        for form in forms:
            if form not in seen:
                seen.add(form)
                lines.append(form)
    text = "\n".join(lines) + "\n"
    return text, json.dumps({"terms": entries}, ensure_ascii=False, indent=1) + "\n"


# ---------------------------------------------------------------------------
# First-use links

TOKEN = re.compile(r"<abbr\b[^>]*>(.*?)</abbr>|<(/?)(a|h[1-6]|code|pre)\b[^>]*?(/?)>", re.S)


def link_first_use(content: str, labels: dict[str, str], href: str) -> str:
    """Wrap the first tooltip of each term, outside links, headings and code, in a glossary link."""
    out, pos, depth, linked = [], 0, 0, set()
    for m in TOKEN.finditer(content):
        if m.group(3):  # a, heading, code, pre
            if m.group(2):
                depth = max(0, depth - 1)
            elif not m.group(4):
                depth += 1
            continue
        cid = labels.get(html.unescape(m.group(1)))
        if depth or cid is None or cid in linked:
            continue
        linked.add(cid)
        out += [content[pos:m.start()], f'<a class="glossary-term" href="{href}#{cid}">{m.group(0)}</a>']
        pos = m.end()
    out.append(content[pos:])
    return "".join(out)


GLOSSARY_LINK = re.compile(r"\]\((?!https?:)([^)\s#]*glossary/(?:index\.md)?)#([^)\s]+)\)")
LOCAL_LINK = re.compile(r"\]\(#([^)\s]+)\)")


# ---------------------------------------------------------------------------
# MkDocs events

_state: dict = {}


def on_config(config):
    path = os.path.join(os.path.dirname(config.config_file_path), SOURCE)
    try:
        vocab = load(path, config.docs_dir)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PluginError(f"vocabulary: {SOURCE} is invalid:\n{exc}") from exc
    _state.clear()
    _state.update(vocab=vocab, path=path, base=config.site_url.rstrip("/") + "/glossary/")
    return config


def on_serve(server, config, builder):
    server.watch(_state["path"])
    return server


def on_files(files: Files, config):
    if files.get_file_from_path(GLOSSARY) is not None:
        raise PluginError(f"vocabulary: docs/{GLOSSARY} is generated; edit {SOURCE} instead")
    page = File.generated(config, GLOSSARY, content=render_glossary(_state["vocab"], config.repo_url.rstrip("/")))
    files.append(page)
    for uri in GENERATED:
        files.append(File.generated(config, uri, content=""))
    return files


def on_env(env, config, files: Files):
    # URLs are final here (the blog plugin rewrites post URLs in on_files), and
    # static files are not copied yet: fill in the generated downloads now.
    vocab, base = _state["vocab"], _state["base"]
    site = config.site_url.rstrip("/") + "/"

    def page_url(path: str) -> str:
        f = files.get_file_from_path(path)
        return site + (f.url if f else path)

    files.get_file_from_path(TURTLE).content_string = render_turtle(vocab, base, page_url)
    txt, js = render_term_list(vocab, base)
    files.get_file_from_path(TERMS_TXT).content_string = txt
    files.get_file_from_path(TERMS_JSON).content_string = js
    return env


def on_page_markdown(markdown: str, page, config, files):
    vocab = _state["vocab"]
    is_glossary = page.file.src_uri == GLOSSARY
    for m in GLOSSARY_LINK.finditer(markdown):
        if m.group(2) not in vocab.anchors:
            log.warning("vocabulary: %s links to glossary term '#%s', which has no entry in %s",
                        page.file.src_uri, m.group(2), SOURCE)
    if is_glossary:
        for m in LOCAL_LINK.finditer(markdown):
            if m.group(1) not in vocab.anchors:
                log.warning("vocabulary: glossary links to '#%s', which has no entry", m.group(1))
    return markdown + "\n\n" + abbreviation_block(vocab) + "\n"


def on_page_content(content: str, page, config, files):
    vocab = _state["vocab"]
    if page.file.src_uri == GLOSSARY:
        return content + f'\n<script type="application/ld+json">{render_jsonld(vocab, _state["base"])}</script>\n'
    href = get_relative_url("glossary/", page.file.url) if page.file.url else "glossary/"
    return link_first_use(content, vocab.website_labels, href)
