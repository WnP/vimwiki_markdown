import unittest

from vimwiki_markdown import convert_straight_quotes_in_html


class SmartQuoteTests(unittest.TestCase):
    def test_converts_chinese_adjacent_quotes(self):
        html, warnings = convert_straight_quotes_in_html(
            '<p>是"女孩子家怎么能这么邋遢"。</p>'
        )
        self.assertEqual(html, '<p>是“女孩子家怎么能这么邋遢”。</p>')
        self.assertEqual(warnings, [])

    def test_converts_english_quotes(self):
        html, warnings = convert_straight_quotes_in_html(
            '<p>He said, "hello".</p>'
        )
        self.assertEqual(html, '<p>He said, “hello”.</p>')
        self.assertEqual(warnings, [])

    def test_skips_code_text(self):
        html, warnings = convert_straight_quotes_in_html(
            '<p>Use <code>"x"</code>, then say "ok".</p>'
        )
        self.assertEqual(html, '<p>Use <code>"x"</code>, then say “ok”.</p>')
        self.assertEqual(warnings, [])

    def test_keeps_html_attributes(self):
        html, warnings = convert_straight_quotes_in_html(
            '<p><a title="keep">"text"</a></p>'
        )
        self.assertEqual(html, '<p><a title="keep">“text”</a></p>')
        self.assertEqual(warnings, [])

    def test_warns_and_keeps_odd_quotes(self):
        html, warnings = convert_straight_quotes_in_html('<p>bad "quote</p>')
        self.assertEqual(html, '<p>bad "quote</p>')
        self.assertEqual(len(warnings), 1)
        self.assertIn('odd number', warnings[0])

    def test_warns_and_keeps_measurements(self):
        html, warnings = convert_straight_quotes_in_html('<p>5" x 7" photo</p>')
        self.assertEqual(html, '<p>5" x 7" photo</p>')
        self.assertEqual(len(warnings), 1)
        self.assertIn('suspicious', warnings[0])


if __name__ == '__main__':
    unittest.main()
