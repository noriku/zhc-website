"""Publish three fixed production files after backing up and checking the current top."""
import ftplib
import hashlib
import io
import json
import os
from pathlib import Path
import ssl
import sys
from deploy_sakura_preview import MAX_BYTES, ROOT, settings, summary

FILES = ('index.html', 'robots.txt', 'sitemap.xml')
STAGING_SHA = 'db49a8588d29d4fd33d62734b52c69f54ffc96887a8048235a42cf27e5c1ed8d'
BACKUP = ROOT / 'build/production-backup'


def publish(payloads, env, backup=BACKUP, ftp_factory=ftplib.FTP_TLS):
    if set(payloads) != set(FILES) or any(not 0 < len(b) <= MAX_BYTES for b in payloads.values()):
        raise ValueError('Only three fixed, nonempty production files may be published')
    if b'noindex' in payloads['index.html'] or b'rel="canonical" href="https://cliniczhc.info/"' not in payloads['index.html']:
        raise ValueError('Production indexing metadata is invalid')
    host, user, password = settings(env)
    with ftp_factory(context=ssl.create_default_context(), timeout=30) as ftp:
        ftp.connect(host, 21)
        ftp.login(user, password)
        ftp.prot_p()
        ftp.set_pasv(True)
        ftp.cwd('www')
        if ftp.pwd().rstrip('/').split('/')[-1] != 'www':
            raise ValueError('The www directory could not be verified')
        names = {n.rstrip('/').split('/')[-1] for n in ftp.nlst()}
        if 'index.html' not in names:
            raise ValueError('Expected staging top is missing; nothing uploaded')
        old = {}

        def download(name):
            data = bytearray()

            def receive(chunk):
                if len(data) + len(chunk) > MAX_BYTES:
                    raise ValueError('Backup/verification exceeded its size limit')
                data.extend(chunk)

            ftp.retrbinary('RETR ' + name, receive)
            return bytes(data)

        for name in FILES:
            if name in names:
                old[name] = download(name)
        if hashlib.sha256(old['index.html']).hexdigest() != STAGING_SHA and old['index.html'] != payloads['index.html']:
            raise ValueError('Current index.html differs from the verified staging page; nothing uploaded')
        backup.mkdir(parents=True, exist_ok=True)
        for name, content in old.items():
            (backup / name).write_bytes(content)
        (backup / 'manifest.json').write_text(json.dumps({name: hashlib.sha256(old[name]).hexdigest() if name in old else None for name in FILES}, indent=2), encoding='utf-8')
        # Publish discovery files first; index.html last removes noindex only after they verify.
        for name in ('robots.txt', 'sitemap.xml', 'index.html'):
            if old.get(name) == payloads[name]:
                continue
            ftp.storbinary('STOR ' + name, io.BytesIO(payloads[name]))
            if download(name) != payloads[name]:
                raise ValueError('Production upload verification failed for ' + name)


if __name__ == '__main__':
    try:
        publish({name: (ROOT / 'build/production' / name).read_bytes() for name in FILES}, os.environ)
        print('Verified production publication: index.html, robots.txt, sitemap.xml')
        summary('## 本番ページと検索向けファイルを転送・照合しました\n承認済み原稿を保持し、トップページのnoindexを解除しました。既存3ファイルは変更前に保存しています。確認用ページ、元のワイヤーフレーム、.htaccess、DNSは変更していません。Search Consoleの所有権確認・サイトマップ送信は別途必要です。')
    except ValueError as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    except ftplib.all_errors:
        print('Verified FTPS publication failed; credentials and raw server responses were not logged.', file=sys.stderr)
        sys.exit(1)
