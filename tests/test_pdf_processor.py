import os
import unittest

from app import pdf_processor as pp


class TestCleaningAndSplitting(unittest.TestCase):
    def test_clean_page_text_removes_page_numbers_and_merges(self):
        raw = """
12
This is an examp-
le of a line wrap
with punctuation , spaces  before ; and after .

Page 13
""".strip("\n")
        cleaned = pp.clean_page_text(raw)
        # Page numbers removed
        self.assertNotIn("12\n", cleaned)
        self.assertNotIn("Page 13", cleaned)
        # Hyphenation merged
        self.assertIn("example", cleaned)
        # Spaces before punctuation removed
        self.assertIn("punctuation, spaces before; and after.", cleaned)
        # Single paragraph preserved
        self.assertNotIn("\n\n\n", cleaned)

    def test_merge_pages_and_offsets(self):
        pages = [
            "One.\n\nPara two.",
            "2\nSecond page text.",
            "Third page text? yes!",
        ]
        include = [0, 1, 2]
        merged, starts, ends = pp.merge_pages_continuous(pages, include)
        self.assertTrue(merged.startswith("One."))
        self.assertIn("Second page text.", merged)
        self.assertIn("Third page text? yes!", merged)
        self.assertEqual(len(starts), 3)
        self.assertEqual(len(ends), 3)
        self.assertTrue(all(0 <= s <= len(merged) for s in starts))
        self.assertTrue(all(0 <= e < len(merged) for e in ends))

    def test_compute_splits_and_apply(self):
        # Build a text of three pages worth
        pages = [
            "A sentence one. Another; here.",
            "Page 2\nMore text here? Indeed.",
            "Third page. Final bits; done.",
        ]
        merged, _, page_ends = pp.merge_pages_continuous(pages, [0, 1, 2])
        splits = pp.compute_split_offsets(merged, page_ends, pages_per_block=2)
        blocks = pp.split_text_by_offsets(merged, splits)
        # Expect two blocks: pages (1-2) and (3)
        self.assertGreaterEqual(len(blocks), 2)
        self.assertTrue(blocks[0].strip())
        self.assertTrue(blocks[-1].strip())


class TestAbbreviations(unittest.TestCase):
    def check(self, s, expected):
        self.assertEqual(pp.normalize_abbreviations(s), expected)

    def test_titles(self):
        self.check("Sr. João", "Senhor João")
        self.check("Sra. Maria", "Senhora Maria")
        self.check("Srta. Silva", "Senhorita Silva")
        self.check("Dr. Carlos", "Doutor Carlos")
        self.check("Dra. Ana", "Doutora Ana")
        self.check("Prof. Lima", "Professor Lima")
        self.check("Profa. Lima", "Professora Lima")
        self.check("Eng. Rocha", "Engenheiro Rocha")
        self.check("Arq. Souza", "Arquiteto Souza")
        self.check("Pe. João", "Padre João")

    def test_common(self):
        self.check("Use p.ex. esta forma, etc.", "Use por exemplo esta forma, etcetera")
        self.check("aprox. 10 itens, qtd. 5", "aproximadamente 10 itens, quantidade 5")
        self.check("qtde. 8, obs. finale", "quantidade 8, observação finale")

    def test_legal(self):
        self.check("Art. 5º, Inc. II, Par. único", "Artigo 5º, Inciso II, Parágrafo único")
        self.check("Cap. 2, Vol. III", "Capítulo 2, Volume III")

    def test_religion(self):
        self.check("Sto. Antônio e Sta. Rita", "Santo Antônio e Santa Rita")
        self.check("S. Paulo", "São Paulo")
        # Preserve case
        self.check("s. pedro", "são pedro")

    def test_not_inside_words(self):
        # Should not change when not separated (no space) or followed by lowercase
        self.check("detecção etc.ética Sr.algo", "detecção etc.ética Sr.algo")


if __name__ == "__main__":
    unittest.main()
