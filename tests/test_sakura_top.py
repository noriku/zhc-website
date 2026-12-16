from unittest.mock import MagicMock
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_sakura_top import prepare

PAYLOAD = b'<html><meta name="robots" content="noindex"></html>'
ENV = {"SAKURA_FTP_HOST": "example.sakura.ne.jp", "SAKURA_FTP_USERNAME": "test-user", "SAKURA_FTP_PASSWORD": "test-password"}


def server(names, index=PAYLOAD):
    ftp = MagicMock()
    ftp.__enter__.return_value = ftp
    ftp.pwd.return_value = "/home/test-user/www"
    ftp.nlst.return_value = names
    ftp.retrbinary.side_effect = lambda command, callback: callback(PAYLOAD if command.endswith("zhc-preview.html") else index)
    return MagicMock(return_value=ftp), ftp


class SakuraTopTests(unittest.TestCase):
    def test_create_only_index_after_verifying_review_copy(self):
        factory, ftp = server(["zhc-preview.html"])
        prepare(PAYLOAD, ENV, factory)
        ftp.cwd.assert_called_once_with("www")
        self.assertEqual(ftp.storbinary.call_args.args[0], "STOR index.html")
        self.assertEqual(ftp.storbinary.call_args.args[1].getvalue(), PAYLOAD)
        self.assertEqual([c.args[0] for c in ftp.retrbinary.call_args_list], ["RETR zhc-preview.html", "RETR index.html"])

    def test_existing_page_or_config_never_replaced(self):
        for names in [["zhc-preview.html", "index.html"], ["zhc-preview.html", "index.php"], ["zhc-preview.html", ".htaccess"], []]:
            factory, ftp = server(names, b"old page")
            with self.assertRaises(ValueError):
                prepare(PAYLOAD, ENV, factory)
            ftp.storbinary.assert_not_called()

    def test_repeat_identical_top_needs_no_write(self):
        factory, ftp = server(["zhc-preview.html", "index.html"])
        prepare(PAYLOAD, ENV, factory)
        ftp.storbinary.assert_not_called()
