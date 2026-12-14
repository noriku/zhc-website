import base64
import ftplib
import io
from pathlib import Path
import ssl
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_lolipop_preview import build
from deploy_lolipop_preview import transfer, settings

HTML = '<html><head><title>ZHC</title></head><body>承認済み原稿</body><style>div{background:url("assets/ryuko-ishikawa-portrait.jpg")}</style></html>'
JPEG = b'\xff\xd8\xfforiginal-portrait'
PAYLOAD = build(HTML, JPEG).encode("utf-8")
ENV = {"LOLIPOP_FTP_HOST": "ftp.example.test", "LOLIPOP_FTP_USERNAME": "test-user", "LOLIPOP_FTP_PASSWORD": "test-password"}


def server(payload=PAYLOAD):
    ftp = MagicMock()
    ftp.__enter__.return_value = ftp
    ftp.size.return_value = 100
    ftp.retrbinary.side_effect = lambda command, callback: callback(payload)
    factory = MagicMock(return_value=ftp)
    return factory, ftp


class PreviewTests(unittest.TestCase):
    def test_build_preserves_copy_and_original_image_bytes(self):
        page = build(HTML, JPEG)
        self.assertIn('<body>承認済み原稿</body>', page)
        self.assertIn('name="robots" content="noindex"', page)
        self.assertIn(base64.b64encode(JPEG).decode(), page)
        self.assertNotIn('url("assets/', page)

    def test_build_refuses_missing_photo_or_existing_index_policy(self):
        for source, photo in [(HTML.replace('assets/ryuko-ishikawa-portrait.jpg', 'wrong.jpg'), JPEG), (HTML, b'not a jpeg'), (HTML.replace('</head>', '<meta name="robots" content="index"></head>'), JPEG)]:
            with self.subTest(source=source, photo=photo):
                with self.assertRaises(ValueError):
                    build(source, photo)

    def test_no_credentials_never_connects(self):
        factory, ftp = server()
        with self.assertRaises(ValueError):
            transfer(PAYLOAD, {}, factory)
        factory.assert_not_called()

    def test_invalid_connection_settings_never_connect(self):
        for changes in [{"LOLIPOP_FTP_HOST": "ftp://example.test/"}, {"LOLIPOP_FTP_DIRECTORY": "../other"}, {"LOLIPOP_FTP_USERNAME": "user\r\nDELE index.html"}]:
            factory, ftp = server()
            with self.assertRaises(ValueError):
                transfer(PAYLOAD, ENV | changes, factory)
            factory.assert_not_called()

    def test_only_one_fixed_filename_is_written_and_tls_is_verified(self):
        factory, ftp = server()
        transfer(PAYLOAD, ENV, factory)
        context = factory.call_args.kwargs['context']
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual([call[0] for call in ftp.method_calls], ['connect', 'login', 'prot_p', 'set_pasv', 'cwd', 'voidcmd', 'size', 'size', 'storbinary', 'retrbinary'])
        ftp.connect.assert_called_once_with('ftp.example.test', 21)
        ftp.cwd.assert_called_once_with('.')
        self.assertEqual([c.args[0] for c in ftp.size.call_args_list], ['index.html', 'index_e.html'])
        self.assertEqual(ftp.storbinary.call_args.args[0], 'STOR zhc-preview.html')
        self.assertEqual(ftp.storbinary.call_args.args[1].getvalue(), PAYLOAD)
        self.assertEqual(ftp.retrbinary.call_args.args[0], 'RETR zhc-preview.html')

    def test_unverified_directory_never_uploads(self):
        factory, ftp = server()
        ftp.size.side_effect = ftplib.error_perm('550 missing')
        with self.assertRaises(ValueError):
            transfer(PAYLOAD, ENV, factory)
        ftp.storbinary.assert_not_called()

    def test_corrupt_upload_is_not_reported_as_success(self):
        factory, ftp = server(b'different data')
        with self.assertRaisesRegex(ValueError, 'verification failed'):
            transfer(PAYLOAD, ENV, factory)

    def test_non_review_or_oversized_payload_never_connects(self):
        for payload in [b'<html>production page</html>', b'x' * (2 * 1024 * 1024 + 1)]:
            factory, ftp = server()
            with self.assertRaises(ValueError):
                transfer(payload, ENV, factory)
            factory.assert_not_called()


if __name__ == '__main__':
    unittest.main()
