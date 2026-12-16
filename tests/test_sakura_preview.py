import ftplib
from pathlib import Path
import ssl
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from deploy_sakura_preview import transfer

PAYLOAD = b'<html><head><meta name="robots" content="noindex"></head></html>'
ENV = {"SAKURA_FTP_HOST": "example.sakura.ne.jp", "SAKURA_FTP_USERNAME": "test-user", "SAKURA_FTP_PASSWORD": "test-password"}


def server(payload=PAYLOAD):
    ftp = MagicMock()
    ftp.__enter__.return_value = ftp
    ftp.pwd.return_value = "/home/test-user/www"
    ftp.retrbinary.side_effect = lambda command, callback: callback(payload)
    return MagicMock(return_value=ftp), ftp


class SakuraPreviewTests(unittest.TestCase):
    def test_new_empty_www_can_receive_only_fixed_review_file(self):
        factory, ftp = server()
        transfer(PAYLOAD, ENV, factory)
        context = factory.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual([c[0] for c in ftp.method_calls], ["connect", "auth", "login", "prot_p", "set_pasv", "cwd", "pwd", "storbinary", "retrbinary"])
        ftp.cwd.assert_called_once_with("www")
        self.assertEqual(ftp.storbinary.call_args.args[0], "STOR zhc-preview.html")
        self.assertEqual(ftp.storbinary.call_args.args[1].getvalue(), PAYLOAD)
        self.assertEqual(ftp.retrbinary.call_args.args[0], "RETR zhc-preview.html")

    def test_invalid_or_missing_settings_never_connect(self):
        for env in [{}, ENV | {"SAKURA_FTP_HOST": "ftp.lolipop.jp"}, ENV | {"SAKURA_FTP_HOST": "example.sakura.ne.jp.evil.test"}, ENV | {"SAKURA_FTP_PASSWORD": "a\r\nDELE index.html"}]:
            factory, ftp = server()
            with self.assertRaises(ValueError):
                transfer(PAYLOAD, env, factory)
            factory.assert_not_called()

    def test_unverified_or_missing_www_never_uploads(self):
        factory, ftp = server()
        ftp.pwd.return_value = "/home/test-user"
        with self.assertRaises(ValueError):
            transfer(PAYLOAD, ENV, factory)
        ftp.storbinary.assert_not_called()
        factory, ftp = server()
        ftp.cwd.side_effect = ftplib.error_perm("550 missing")
        with self.assertRaises(ftplib.error_perm):
            transfer(PAYLOAD, ENV, factory)
        ftp.storbinary.assert_not_called()

    def test_corruption_is_not_reported_as_success(self):
        factory, ftp = server(b"corrupt")
        with self.assertRaisesRegex(ValueError, "verification failed"):
            transfer(PAYLOAD, ENV, factory)

    def test_non_review_page_never_connects(self):
        factory, ftp = server()
        with self.assertRaises(ValueError):
            transfer(b"<html>production</html>", ENV, factory)
        factory.assert_not_called()
