"""Tests for hooks/vocabulary.py. No network, no MkDocs build.

Run: python3 -m unittest scripts/tests/test_vocabulary.py   (needs PyYAML and mkdocs)
"""

import os
import sys
import tempfile
import textwrap
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

import vocabulary as v  # noqa: E402

HEAD = """
schemes:
  - {id: website, title: W, description: w}
  - {id: video, title: V, description: v}
collections:
  - {id: col, title: Col}
sources:
  - {id: talk, title: T, video: https://youtu.be/x, post: p.md, slides: s.pdf}
  - {id: deck, title: D}
  - {id: paper, title: P, url: https://doi.org/10.1/x}
concepts:
"""


def load_text(body: str):
    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as fh:
        fh.write(HEAD + textwrap.indent(textwrap.dedent(body), "  "))
    try:
        return v.load(fh.name)
    finally:
        os.unlink(fh.name)


class SourceFile(unittest.TestCase):
    def test_repository_vocabulary_is_valid(self):
        vocab = v.load(os.path.join(ROOT, v.SOURCE), os.path.join(ROOT, "docs"))
        self.assertGreater(len(vocab.in_scheme(v.WEBSITE)), 50)
        self.assertGreater(len(vocab.in_scheme(v.VIDEO)), 5)


class Validation(unittest.TestCase):
    def assertInvalid(self, body, fragment):
        with self.assertRaises(ValueError) as ctx:
            load_text(body)
        self.assertIn(fragment, str(ctx.exception))

    def test_valid_mapping_is_inverted(self):
        vocab = load_text("""
            - {id: a, collection: col, pref: A, definition: An a.}
            - {id: b, scheme: video, pref: b, definition: A b., source: {ref: talk, at: 1}, match: {broad: [a]}}
        """)
        self.assertEqual(vocab.concepts["a"].matched_by, {"narrow": ["b"]})

    def test_duplicate_website_label(self):
        self.assertInvalid("""
            - {id: a, collection: col, pref: A, definition: x.}
            - {id: b, collection: col, pref: B, alt: [A], definition: y.}
        """, "already belongs to a")

    def test_match_inside_one_scheme(self):
        self.assertInvalid("""
            - {id: a, collection: col, pref: A, definition: x.}
            - {id: b, collection: col, pref: B, definition: y., match: {close: [a]}}
        """, "must be a term in the other scheme")

    def test_video_term_needs_source(self):
        self.assertInvalid("""
            - {id: b, scheme: video, pref: b, definition: y.}
        """, "need source.ref")

    def test_published_video_needs_time(self):
        self.assertInvalid("""
            - {id: b, scheme: video, pref: b, definition: y., source: {ref: talk, slides: "3"}}
        """, "source.at (seconds) is required")

    def test_unpublished_talk_and_citation_need_no_time(self):
        vocab = load_text("""
            - {id: b, scheme: video, pref: b, definition: y., source: {ref: deck, slides: [Intro]}}
            - {id: c, scheme: video, pref: c, definition: z., source: {ref: paper}}
        """)
        self.assertEqual(len(vocab.in_scheme(v.VIDEO)), 2)

    def test_unknown_source_key(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as fh:
            fh.write(HEAD.replace("{id: deck, title: D}", "{id: deck, title: D, vidoe: x}"))
        try:
            with self.assertRaises(ValueError) as ctx:
                v.load(fh.name)
        finally:
            os.unlink(fh.name)
        self.assertIn("source deck: unknown keys", str(ctx.exception))

    def test_definition_required(self):
        self.assertInvalid("""
            - {id: a, collection: col, pref: A}
        """, "needs a definition")

    def test_unknown_key(self):
        self.assertInvalid("""
            - {id: a, collection: col, pref: A, definiton: x.}
        """, "unknown keys")


class Rendering(unittest.TestCase):
    def test_tooltip_defaults_to_first_sentence(self):
        c = v.Concept(id="x", scheme="website", pref="X", definition="First one. Second one.")
        self.assertEqual(c.short, "First one")
        c = v.Concept(id="y", scheme="website", pref="Y", expansion="Why Not", definition="Long. Text.")
        self.assertEqual(c.short, "Why Not - Long")

    def test_first_use_link(self):
        html = ('<h2><abbr title="t">OPA</abbr></h2><p><a href="x"><abbr title="t">OPA</abbr></a> '
                '<abbr title="t">OPA</abbr> and <abbr title="t">OPA</abbr></p>')
        out = v.link_first_use(html, {"OPA": "opa"}, "../glossary/")
        self.assertEqual(out.count('class="glossary-term"'), 1)
        self.assertIn('<a class="glossary-term" href="../glossary/#opa"><abbr title="t">OPA</abbr></a> and', out)

    def test_source_lines(self):
        vocab = load_text("""
            - {id: a, scheme: video, pref: a, definition: x., source: {ref: talk, at: 75, slides: "3-4"}}
            - {id: b, scheme: video, pref: b, definition: y., source: {ref: deck, slides: [Intro, End]}}
            - {id: c, scheme: video, pref: c, definition: z., source: {ref: paper}}
        """)
        page = v.render_glossary(vocab, "https://example.org/repo")
        self.assertIn("**Source**: [T, 1:15](https://youtu.be/x?t=75), [slides 3-4](../s.pdf#page=3) | [post](../p.md)",
                      page)
        self.assertIn("**Source**: D, slides \u201cIntro\u201d, \u201cEnd\u201d\n", page)
        self.assertIn("**Source**: [P](https://doi.org/10.1/x)\n", page)
        ttl = v.render_turtle(vocab, "https://example.org/glossary/", lambda p: p)
        self.assertIn('dct:source "D, slides \u201cIntro\u201d, \u201cEnd\u201d"@en', ttl)
        self.assertIn("dct:source <https://doi.org/10.1/x>", ttl)
        self.assertIn("dct:source <https://youtu.be/x?t=75>", ttl)

    def test_glossary_link_pattern(self):
        md = "[a](../glossary/#opa) [b](../../glossary/index.md#nope) [c](https://csrc.nist.gov/glossary/#x)"
        self.assertEqual([m.group(2) for m in v.GLOSSARY_LINK.finditer(md)], ["opa", "nope"])


if __name__ == "__main__":
    unittest.main()
