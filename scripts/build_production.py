"""Build the approved bilingual site for production without altering clinical copy."""
from pathlib import Path
import re
from build_lolipop_preview import build as build_review, PHOTO, ROOT

OUTPUT = ROOT / "build/production"
ORIGIN = "https://cliniczhc.info/"
TITLE = "Zendo Health Center（ZHC）｜日本語・英語のオンライン診療"
DESCRIPTION = "日本とアメリカをつなぐ、こころのクリニック。日本語または英語で、家族システム精神療法を中心としたZoomによるオンライン診療を行います。ご予約・相談料はクリニック事務のMariさんへメールでお問い合わせください。"


def build(source, portrait):
    page = build_review(source, portrait)
    page = page.replace('<meta name="robots" content="noindex">', '')
    page, count = re.subn(r"<title>.*?</title>", "<title>" + TITLE + "</title>", page, count=1, flags=re.S)
    if count != 1:
        raise ValueError("Expected one page title")
    page, count = re.subn(r'<div class="review".*?(?=<div class="shell")', '', page, count=1, flags=re.S)
    if count != 1:
        raise ValueError("Expected the existing review controls")
    page, count = re.subn(r'<div class="notice">.*?</div>', '', page, count=1, flags=re.S)
    if count != 1:
        raise ValueError("Expected the existing draft notice")
    page = re.sub(r'<span id="footer-note">.*?</span>', '', page, count=1, flags=re.S)
    page = re.sub(r"^ document\.getElementById\('footer-note'\).*?;\n", '', page, flags=re.M)
    page = re.sub(r"^ document\.querySelector\('\.notice'\).*?;\n", '', page, flags=re.M)
    page = page.replace('Review draft. Please email Mari', 'Please email Mari')
    metadata = ('<meta name="description" content="' + DESCRIPTION + '">'
                '<link rel="canonical" href="' + ORIGIN + '">'
                '<meta property="og:type" content="website">'
                '<meta property="og:title" content="' + TITLE + '">'
                '<meta property="og:description" content="' + DESCRIPTION + '">'
                '<meta property="og:url" content="' + ORIGIN + '">')
    page = page.replace('</head>', metadata + '</head>', 1)
    if any(text in page for text in ['noindex', '未公開原稿', 'スマホ版ワイヤーフレーム', '本番サイトへの反映なし', 'Review draft only', "getElementById('footer-note')", "querySelector('.notice')"]):
        raise ValueError("A draft-only label or handler remains")
    return page


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source = (ROOT / 'zhc-design.html').read_text(encoding='utf-8')
    (OUTPUT / 'index.html').write_text(build(source, (ROOT / PHOTO).read_bytes()), encoding='utf-8')
    (OUTPUT / 'robots.txt').write_text('User-agent: *\nAllow: /\n\nSitemap: ' + ORIGIN + 'sitemap.xml\n', encoding='utf-8')
    (OUTPUT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + ORIGIN + '</loc></url></urlset>\n', encoding='utf-8')
    print('Built production index.html, robots.txt and sitemap.xml')


if __name__ == '__main__':
    main()
