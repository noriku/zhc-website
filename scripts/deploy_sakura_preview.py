"""Upload one review page to Sakura's www directory using verified FTPS."""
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
KEYS = ("SAKURA_FTP_HOST", "SAKURA_FTP_USERNAME", "SAKURA_FTP_PASSWORD")
REMOTE_NAME = "zhc-preview.html"
MAX_BYTES = 2 * 1024 * 1024


def settings(env):
    missing = [key for key in KEYS if not env.get(key)]
    if missing:
        raise ValueError("Missing GitHub Secrets: " + ", ".join(missing))
    host, user, password = (env[key] for key in KEYS)
    host, user = host.strip(), user.strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.sakura\.ne\.jp", host):
        raise ValueError("Use the official Sakura FTP hostname without a URL or path")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", user) or any(c in password for c in "\r\n\x00"):
        raise ValueError("Invalid private connection settings")
    return host, user, password


def transfer(payload, env, ftp_factory=ftplib.FTP_TLS):
    if not 0 < len(payload) <= MAX_BYTES or b'name="robots" content="noindex"' not in payload:
        raise ValueError("Only the generated noindex review page may be transferred")
    host, user, password = settings(env)
    with ftp_factory(context=ssl.create_default_context(), timeout=30) as ftp:
        print("FTPS stage: connect", flush=True)
        ftp.connect(host, 21)
        print("FTPS stage: negotiate TLS", flush=True)
        ftp.auth()
        print("FTPS stage: submit account credentials", flush=True)
        ftp.login(user, password)
        print("FTPS stage: encrypt data channel", flush=True)
        ftp.prot_p()
        ftp.set_pasv(True)
        print("FTPS stage: open www directory", flush=True)
        ftp.cwd("www")
        if ftp.pwd().rstrip("/").split("/")[-1] != "www":
            raise ValueError("The www directory could not be verified; nothing was uploaded")
        print("FTPS stage: upload review file", flush=True)
        ftp.storbinary("STOR " + REMOTE_NAME, io.BytesIO(payload))
        received = bytearray()

        def receive(chunk):
            if len(received) + len(chunk) > MAX_BYTES:
                raise ValueError("Review download exceeded the verification limit")
            received.extend(chunk)

        print("FTPS stage: verify uploaded file", flush=True)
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
        if not missing:
            settings(os.environ)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
                stream.write("ready=" + str(not missing).lower() + "\n")
        if missing:
            summary("## さくらの接続設定待ち：未転送\n不足しているSecrets: " + ", ".join(missing))
            print("Transfer skipped: private Sakura connection settings are missing.")
        else:
            print("Settings present; server access has not yet been verified.")
        return
    transfer(SOURCE.read_bytes(), os.environ)
    summary("## さくらへ確認用ページを転送・照合しました\n`www/zhc-preview.html` のみ。ドメイン・DNS・旧サイトは変更していません。")
    print("Verified transfer: www/zhc-preview.html only")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    except ssl.SSLCertVerificationError:
        print("FTPS certificate verification failed. Check the official server hostname; no insecure retry was attempted.", file=sys.stderr)
        sys.exit(1)
    except ftplib.all_errors as error:
        code = str(error)[:3]
        code = code if re.fullmatch(r"[0-9]{3}", code) else "unavailable"
        print("Failure type: " + type(error).__name__ + "; FTP status: " + code, file=sys.stderr)
        response = str(error).lower()
        if "login incorrect" in response or "authentication failed" in response:
            print("Server response category: login credentials rejected", file=sys.stderr)
        elif any(word in response for word in ("ip address", "foreign", "country", "access denied", "not allowed")):
            print("Server response category: access restriction; check hosting settings", file=sys.stderr)
        elif "too many" in response:
            print("Server response category: connection or attempt limit", file=sys.stderr)
        else:
            print("Server response category: unclassified; raw response withheld", file=sys.stderr)
        print("Verified FTPS connection or transfer failed. Check Sakura settings and access restrictions. Credentials were not logged; no insecure retry was attempted.", file=sys.stderr)
        sys.exit(1)
