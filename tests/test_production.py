from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_production import build, ROOT, TITLE, DESCRIPTION
from deploy_production import publish

ENV = {'SAKURA_FTP_HOST': 'example.sakura.ne.jp', 'SAKURA_FTP_USERNAME': 'test-user', 'SAKURA_FTP_PASSWORD': 'test-password'}
INDEX = b'<html><link rel="canonical" href="https://cliniczhc.info/"></html>'
PAYLOADS = {'index.html': INDEX, 'robots.txt': b'User-agent: *\nAllow: /\n', 'sitemap.xml': b'<urlset></urlset>'}


def server(initial):
    state = dict(initial)
    ftp = MagicMock()
    ftp.__enter__.return_value = ftp
    ftp.pwd.return_value = '/home/test-user/www'
    ftp.nlst.side_effect = lambda: list(state)
    ftp.retrbinary.side_effect = lambda command, callback: callback(state[command.split(' ', 1)[1]])
    ftp.storbinary.side_effect = lambda command, stream: state.update({command.split(' ', 1)[1]: stream.read()})
    return MagicMock(return_value=ftp), ftp, state


class ProductionTests(unittest.TestCase):
    def test_actual_approved_clinical_markup_preserved_in_both_languages(self):
        source = (ROOT / 'zhc-design.html').read_text()
        page = build(source, (ROOT / 'assets/ryuko-ishikawa-portrait.jpg').read_bytes())
        for lang in ('ja', 'en'):
            pattern = r'<main id="page-' + lang + r'".*?</main>'
            original = re.search(pattern, source, re.S).group()
            actual = re.search(pattern, page, re.S).group()
            self.assertEqual(actual, original.replace('Review draft. Please email Mari', 'Please email Mari'))
        self.assertIn('function setLanguage(lang)', page)
        self.assertNotIn("querySelector('.notice')", page)
        self.assertNotIn("getElementById('footer-note')", page)

    def test_only_production_is_indexable_and_has_canonical_metadata(self):
        source = (ROOT / 'zhc-design.html').read_text()
        page = build(source, (ROOT / 'assets/ryuko-ishikawa-portrait.jpg').read_bytes())
        self.assertNotIn('noindex', page)
        self.assertNotIn('<div class="review"', page)
        self.assertNotIn('未公開原稿', page)
        self.assertIn('<title>' + TITLE + '</title>', page)
        self.assertIn('name="description" content="' + DESCRIPTION + '"', page)
        self.assertEqual(page.count('rel="canonical"'), 1)
        self.assertIn('rel="canonical" href="https://cliniczhc.info/"', page)

    def test_unknown_current_top_is_not_overwritten(self):
        factory, ftp, state = server({'index.html': b'unrelated page'})
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'differs'):
                publish(PAYLOADS, ENV, Path(directory), factory)
        ftp.storbinary.assert_not_called()

    def test_fixed_discovery_files_published_and_backup_saved(self):
        factory, ftp, state = server({'index.html': INDEX, 'robots.txt': b'old robots'})
        with tempfile.TemporaryDirectory() as directory:
            publish(PAYLOADS, ENV, Path(directory), factory)
            self.assertEqual((Path(directory) / 'index.html').read_bytes(), INDEX)
            self.assertEqual((Path(directory) / 'robots.txt').read_bytes(), b'old robots')
            self.assertTrue((Path(directory) / 'manifest.json').is_file())
        self.assertEqual([c.args[0] for c in ftp.storbinary.call_args_list], ['STOR robots.txt', 'STOR sitemap.xml'])
        self.assertEqual(state, PAYLOADS)

    def test_noindex_payload_and_unexpected_files_never_connect(self):
        for payloads in [PAYLOADS | {'index.html': INDEX + b'noindex'}, PAYLOADS | {'extra.html': b'bad'}]:
            factory = MagicMock()
            with self.assertRaises(ValueError):
                publish(payloads, ENV, ftp_factory=factory)
            factory.assert_not_called()
