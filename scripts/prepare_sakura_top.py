"""Create a review-only index.html in a new Sakura www directory; never replace a top page."""
import ftplib
import hashlib
import io
import os
import ssl
import sys

from deploy_sakura_preview import MAX_BYTES, SOURCE, settings, summary


def prepare(payload, env, ftp_factory=ftplib.FTP_TLS):
    if not 0 < len(payload) <= MAX_BYTES or b'name="robots" content="noindex"' not in payload:
        raise ValueError("Only the generated noindex review page may become the staging top")
    host, user, password = settings(env)
    with ftp_factory(context=ssl.create_default_context(), timeout=30) as ftp:
        ftp.connect(host, 21)
        ftp.login(user, password)
        ftp.prot_p()
        ftp.set_pasv(True)
        ftp.cwd("www")
        if ftp.pwd().rstrip("/").split("/")[-1] != "www":
            raise ValueError("The www directory could not be verified")
        names = {name.rstrip("/").split("/")[-1].lower() for name in ftp.nlst()}

        def download(name):
            received = bytearray()

            def receive(chunk):
                if len(received) + len(chunk) > MAX_BYTES:
                    raise ValueError("Verification download exceeded its limit")
                received.extend(chunk)

            ftp.retrbinary("RETR " + name, receive)
            return bytes(received)

        if "zhc-preview.html" not in names or download("zhc-preview.html") != payload:
            raise ValueError("Upload and verify the current review page before preparing the top")
        if names.intersection({"index.htm", "index.php", "index.shtml", "default.htm", ".htaccess"}):
            raise ValueError("Existing top page or server configuration found; nothing was written")
        if "index.html" in names:
            if download("index.html") == payload:
                return
            raise ValueError("Existing index.html differs; it was not replaced")
        ftp.storbinary("STOR index.html", io.BytesIO(payload))
        if hashlib.sha256(download("index.html")).digest() != hashlib.sha256(payload).digest():
            raise ValueError("Top page upload verification failed")


if __name__ == "__main__":
    try:
        prepare(SOURCE.read_bytes(), os.environ)
        print("Verified staging top: www/index.html; noindex retained")
        summary("## さくらの確認用トップページを準備・照合しました\n`www/index.html` は確認用ページと同じ内容で、noindexを保持しています。既存トップページは上書きしません。DNS・本番ドメインは変更していません。")
    except ValueError as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    except ftplib.all_errors:
        print("FTPS connection or staging top preparation failed; no credentials were logged.", file=sys.stderr)
        sys.exit(1)
