"""Send one fixed review file over explicit FTPS; never sync or delete server files."""
import argparse
import ftplib
import hashlib
import io
import os
from pathlib import Path
import re
import ssl
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "build/lolipop-preview/zhc-preview.html"
REMOTE_NAME = "zhc-preview.html"
KEYS = ("LOLIPOP_FTP_HOST", "LOLIPOP_FTP_USERNAME", "LOLIPOP_FTP_PASSWORD")
MAX_BYTES = 2 * 1024 * 1024


def settings(env):
    missing = [key for key in KEYS if not env.get(key)]
    if missing:
        raise ValueError("Missing GitHub Secrets: " + ", ".join(missing))
    host = env[KEYS[0]].strip()
    user = env[KEYS[1]].strip()
    password = env[KEYS[2]]
    directory = env.get("LOLIPOP_FTP_DIRECTORY", "").strip() or "."
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", host):
        raise ValueError("FTP host must be a hostname without a URL scheme or path")
    if not user or any(c in user + password for c in "\r\n\x00"):
        raise ValueError("Invalid FTP credentials; check the private settings")
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", directory) or ".." in directory.split("/"):
        raise ValueError("Invalid FTP directory")
    return host, user, password, directory


def transfer(payload: bytes, env, ftp_factory=ftplib.FTP_TLS):
    if not 0 < len(payload) <= MAX_BYTES or b'name="robots" content="noindex"' not in payload:
        raise ValueError("Only the generated noindex review page may be transferred")
    host, user, password, directory = settings(env)
    context = ssl.create_default_context()
    with ftp_factory(context=context, timeout=30) as ftp:
        ftp.connect(host, 21)
        ftp.login(user, password)  # FTP_TLS requires TLS before sending credentials.
        ftp.prot_p()  # Encrypt the data connection as well as the control connection.
        ftp.set_pasv(True)
        ftp.cwd(directory)
        ftp.voidcmd("TYPE I")
        for name in ("index.html", "index_e.html"):
            try:
                size = ftp.size(name)
            except ftplib.error_perm:
                raise ValueError("Existing site was not found in this directory; nothing was uploaded") from None
            if not isinstance(size, int) or size <= 0:
                raise ValueError("Existing site directory could not be verified; nothing was uploaded")
        ftp.storbinary("STOR " + REMOTE_NAME, io.BytesIO(payload))
        received = bytearray()

        def receive(chunk):
            if len(received) + len(chunk) > MAX_BYTES:
                raise ValueError("Transferred review page exceeded the verification limit")
            received.extend(chunk)

        ftp.retrbinary("RETR " + REMOTE_NAME, receive)
        if hashlib.sha256(received).digest() != hashlib.sha256(payload).digest():
            raise ValueError("Review upload verification failed")


def summary(message):
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(message + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-config", action="store_true")
    args = parser.parse_args()
    if args.check_config:
        missing = [key for key in KEYS if not os.environ.get(key)]
        ready = not missing
        if ready:
            settings(os.environ)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                stream.write("ready=" + str(ready).lower() + "\n")
        if missing:
            print("Transfer skipped. Missing private settings: " + ", ".join(missing))
            summary("## 接続設定待ち：ロリポップへは転送していません\n不足しているSecrets: " + ", ".join(missing))
        else:
            print("Connection settings are present; server access has not yet been verified.")
        return
    transfer(SOURCE.read_bytes(), os.environ)
    print("Verified transfer: zhc-preview.html only")
    summary("## 確認用ページを転送・照合しました\n転送ファイル：`zhc-preview.html`\n既存のトップページ・設定ファイル・画像フォルダは変更していません。")


if __name__ == "__main__":
    try:
        main()
    except ssl.SSLCertVerificationError:
        print("FTPS certificate verification failed. Check the official FTP hostname; no insecure retry was attempted.", file=sys.stderr)
        sys.exit(1)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    except ftplib.all_errors:
        print("FTPS connection, authentication or transfer failed. Check private settings and the hosting access restrictions. Credentials were not logged.", file=sys.stderr)
        sys.exit(1)
