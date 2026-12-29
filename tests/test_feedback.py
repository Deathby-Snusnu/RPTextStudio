"""Draft-only issue links, allowlisted metadata and efficient local export."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from feedback import (
    CATEGORIES, FeedbackDraft, FeedbackError, ISSUES_URL, MAX_URL_BYTES,
    build_draft, export_markdown, markdown, prefilled_url, template_url,
    technical_info,
)


class FeedbackTests(unittest.TestCase):
    def test_categories_and_templates(self):
        root = Path(__file__).resolve().parents[1]
        for category, (label, template) in CATEGORIES.items():
            with self.subTest(category=category):
                draft = build_draft(category, 'Überblick & Test?', 'ß = % / # ? & +',
                                    steps='PRIVATE_STEPS', expected='PRIVATE_EXPECTED', actual='PRIVATE_ACTUAL')
                url = urlsplit(prefilled_url(draft))
                self.assertEqual((url.scheme, url.netloc, url.path),
                                 ('https', 'github.com', '/Deathby-Snusnu/RPTextStudio/issues/new'))
                self.assertFalse(url.fragment)
                query = parse_qs(url.query)
                self.assertEqual(query, {'template': [template], 'title': [draft.title], 'body': [draft.body]})
                self.assertIn(label, draft.body)
                self.assertEqual('PRIVATE_STEPS' in draft.body, category == 'bug')
                self.assertEqual('PRIVATE_EXPECTED' in draft.body, category == 'bug')
                self.assertEqual('PRIVATE_ACTUAL' in draft.body, category == 'bug')
                self.assertEqual(parse_qs(urlsplit(template_url(category)).query), {'template': [template]})
                self.assertTrue((root / '.github' / 'ISSUE_TEMPLATE' / template).is_file())

    def test_technical_data_opt_in_only(self):
        with patch('feedback.technical_info', return_value='SAFE_METADATA') as technical:
            draft = build_draft('ux', 'Dialog', 'Unübersichtlich.')
            technical.assert_not_called()
            self.assertNotIn('SAFE_METADATA', draft.body)
            draft = build_draft('ux', 'Dialog', 'Unübersichtlich.', include_technical=True)
            technical.assert_called_once_with()
            self.assertIn('SAFE_METADATA', draft.body)

    def test_coarse_technical_data_allowlist(self):
        with patch('feedback.platform.system', return_value='PRIVATE_HOST AND ACCOUNT'), \
                patch('feedback.build_identity', return_value='PRIVATE_PATH'):
            info = technical_info()
            self.assertNotIn('PRIVATE', info)
            self.assertIn('Andere Plattform', info)
        with patch('feedback.platform.system', return_value='Windows'), \
                patch('feedback.build_identity', return_value='123456789abc'):
            info = technical_info()
            self.assertIn('Windows', info)
            self.assertIn('123456789abc', info)

    def test_long_draft_has_safe_fallback_without_truncation(self):
        draft = build_draft('feature', 'Titel', 'ä'*3000)
        self.assertIsNone(prefilled_url(draft))
        self.assertIn('ä'*3000, markdown(draft))
        decoded = urlsplit(template_url(draft.category))
        self.assertNotIn('title', parse_qs(decoded.query))
        self.assertNotIn('body', parse_qs(decoded.query))
        self.assertLess(len(template_url(draft.category)), MAX_URL_BYTES)

    def test_bad_text_rejected_and_secrets_not_echoed(self):
        examples = [
            ('unknown', 'Titel', 'Beschreibung'),
            ('bug', ' ', 'Beschreibung'),
            ('bug', 'Titel', ' '),
            ('bug', 'x'*121, 'Beschreibung'),
            ('bug', 'Titel\nZeile', 'Beschreibung'),
            ('bug', 'Titel', 'a\u202eb'),
            ('bug', 'Titel', 'a\x00b'),
            ('bug', 'Titel', 'x'*6001),
            ('bug', 'Titel', 'sk-' + 'A'*32),
            ('bug', 'Titel', 'ghp_' + 'X'*32),
            ('bug', 'Titel', 'github_pat_' + 'Y'*32),
            ('bug', 'Titel', 'Bearer ' + 'X'*32),
            ('bug', 'Titel', '-----BEGIN PRIVATE KEY-----'),
        ]
        for category, title, description in examples:
            with self.subTest(category=category, length=len(description)), self.assertRaises(FeedbackError) as error:
                build_draft(category, title, description)
            if len(description) > 20:
                self.assertNotIn(description, str(error.exception))
        with self.assertRaises(FeedbackError):
            build_draft('bug','Titel','x', steps='sk-'+'A'*32)
        with self.assertRaises(FeedbackError):
            prefilled_url(FeedbackDraft('general','title','sk-'+'A'*32))

    def test_no_hidden_bug_fields_in_other_categories(self):
        draft = build_draft('general', 'Titel', 'Text', steps='sk-'+'A'*32)
        self.assertNotIn('sk-', draft.body)
        self.assertNotIn('Reproduktion', draft.body)

    def test_export_is_exclusive_and_local(self):
        draft = build_draft('bug', 'Titel', 'Fehler', steps='1. Test')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root / 'feedback.md'
            export_markdown(path, draft)
            self.assertEqual(path.read_text(encoding="utf-8"), markdown(draft))
            with self.assertRaises(FileExistsError):
                export_markdown(path, build_draft('general','Anderer Titel','Neuer Inhalt'))
            self.assertEqual(path.read_text(encoding="utf-8"), markdown(draft))
            with self.assertRaises(FeedbackError):
                export_markdown(root / 'wrong.lua', draft)
            linked = root / 'link.md'
            try:
                linked.symlink_to(path)
            except (OSError, NotImplementedError):
                return  # Windows permissions may forbid symbolic links
            with self.assertRaises(FileExistsError):
                export_markdown(linked, draft)
            self.assertEqual(path.read_text(encoding="utf-8"), markdown(draft))


if __name__ == '__main__':
    unittest.main()
