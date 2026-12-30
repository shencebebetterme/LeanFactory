"""Check both premise guides against the selected inputs, theorem names and reviewed revisions."""

from copy import deepcopy
import re
import unittest

from factory.catalog import cards
from factory.derivations.review import entries, pages
from factory.projects import Failure, HERE, read_json


class PremiseGuides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = cards()
        cls.notes = read_json(HERE / "factory/derivations/reviews.json")
        cls.traces = read_json(HERE / "evidence/derivations.json")

    def test_same_references(self):
        docs = pages(self.cards)
        self.assertEqual(set(docs), {"evidence/PREMISES.md", "evidence/PREMISES.zh-CN.md"})
        links = []
        for doc in docs.values():
            headings = re.findall(r"^###? (\S+)$", doc, re.M)
            self.assertEqual([k for k in headings if k in self.notes], list(
                k for name, row in self.cards.items()
                for k in (name, *(p["label"] for p in row["certificate"]["profiles"]))))
            self.assertEqual(set(re.findall(r"\]\(#([a-z0-9-]+)\)", doc)), {k.lower() for k in self.notes})
            links.append(re.findall(r"\]\((https://github\.com/[^)]+)\)", doc))
        self.assertEqual(links[0], links[1])
        self.assertEqual(len(links[0]), 285)
        self.assertEqual(sum("#L" in url for url in links[0]), 180)

    def test_stale_reviews(self):
        for edit in (lambda d: d.pop("ties"),
                     lambda d: d.update(unknown=d["ties"]),
                     lambda d: d["ties"].update(line=True),
                     lambda d: d["ties"].update(source="../README.md"),
                     lambda d: d["ties"].update(revision="e" * 40),
                     lambda d: d["ties"]["zh"].pop("limit"),
                     lambda d: d["ties"]["en"].update(argument=" "),
                     lambda d: d.update(qwen=d["qwen-wide"]),
                     lambda d: d.update(**{"row-words": d["lean-mxfp4-convert"]})):
            notes = deepcopy(self.notes)
            edit(notes)
            with self.subTest(line=edit.__code__.co_firstlineno), self.assertRaises(Failure):
                entries(self.cards, notes, self.traces)

    def test_stale_derivations(self):
        for edit in (lambda d: d.pop("workers/R1"),
                     lambda d: d["workers/R1"].update(rule="True.intro"),
                     lambda d: d["workers/R1"].update(proofSHA256="e" * 64),
                     lambda d: d["workers/R1"].update(witness="rfl"),
                     lambda d: d["lean-lora"]["inputs"].reverse()):
            traces = deepcopy(self.traces)
            edit(traces)
            with self.subTest(line=edit.__code__.co_firstlineno), self.assertRaises(Failure):
                entries(self.cards, self.notes, traces)
