import sys
import pathlib
import re
import os
import html
import json

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_lab as base

ROOT = base.ROOT
BASE = base.BASE
OG_IMAGE = base.OG_IMAGE
OG_ALT = base.OG_ALT
METRIKA = base.METRIKA
base.CODE_LINKS = {
    "current-model.md": "current-model.html",
    "registry.md": "registry.html",
    "questions.md": "questions.html",
}
RU_PAGES = {
    "index.html": "index.html",
    "current-model.html": "tekushchaya-model.html",
    "registry.html": "reestr.html",
    "questions.html": "voprosy.html",
}


def esc(v):
    return html.escape(str(v), quote=True)


def fix_links(value):
    return (value
            .replace('href="voprosy.html#', 'href="questions.html#')
            .replace('href="reestr.html#', 'href="registry.html#'))


def head_en(title, desc, canonical, ru_url, ld):
    ld_json = json.dumps(ld, ensure_ascii=False, indent=2).replace("</", "<\\/")
    lines = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f"  <title>{esc(title)}</title>",
        f'  <meta name="description" content="{esc(desc)}">',
        '  <link rel="stylesheet" href="../../assets/styles.css">',
        f'  <link rel="canonical" href="{esc(canonical)}">',
        f'  <link rel="alternate" hreflang="ru" href="{esc(ru_url)}">',
        f'  <link rel="alternate" hreflang="en" href="{esc(canonical)}">',
        f'  <link rel="alternate" hreflang="x-default" href="{esc(ru_url)}">',
        '  <link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml">',
        '  <link rel="icon" href="../../favicon.ico" sizes="any">',
        '  <link rel="apple-touch-icon" href="../../assets/apple-touch-icon.png">',
        '  <meta property="og:type" content="website">',
        '  <meta property="og:site_name" content="Plefir Theory">',
        f'  <meta property="og:title" content="{esc(title)}">',
        f'  <meta property="og:description" content="{esc(desc)}">',
        f'  <meta property="og:url" content="{esc(canonical)}">',
        '  <meta property="og:locale" content="en_US">',
        '  <meta property="og:locale:alternate" content="ru_RU">',
        f'  <meta property="og:image" content="{OG_IMAGE}">',
        '  <meta property="og:image:width" content="1200">',
        '  <meta property="og:image:height" content="630">',
        f'  <meta property="og:image:alt" content="{esc(OG_ALT)}">',
        '  <meta name="twitter:card" content="summary_large_image">',
        f'  <meta name="twitter:title" content="{esc(title)}">',
        f'  <meta name="twitter:description" content="{esc(desc)}">',
        f'  <meta name="twitter:image" content="{OG_IMAGE}">',
        f'  <meta name="twitter:image:alt" content="{esc(OG_ALT)}">',
        '  <script type="application/ld+json">',
    ]
    for line in ld_json.splitlines():
        lines.append("  " + line)
    lines += ["  </script>", "</head>"]
    return "\n".join(lines)


def header_en(page):
    ru_page = RU_PAGES[page]
    return f'''  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="../index.html" aria-label="Plefir Theory — home">
        <span class="brand-mark" aria-hidden="true">ТП</span>
        <span class="brand-text">
          <strong>Plefir Theory</strong>
          <span>Теория Плэфира</span>
        </span>
      </a>
      <div class="header-right">
        <nav class="site-menu" aria-label="Main menu">
          <a href="../">Articles</a>
          <a href="../articles/index.html">LiveJournal Entries</a>
          <a href="../library/index.html">Library</a>
          <a href="index.html">Lab</a>
          <a href="../contacts.html">Contacts</a>
          <a href="../index.html#sources">Primary sources</a>
        </nav>
        <nav class="lang-switch" aria-label="Language">
          <a href="../../ru/laboratoriya/{ru_page}" lang="ru" hreflang="ru">RU</a>
          <span class="current" aria-current="page">EN</span>
        </nav>
      </div>
    </div>
  </header>'''


def footer_en():
    return '''  <footer class="site-footer">
    <div class="wrap footer-inner">
      <p>© S. N. Yakubenko, 2026 · Plefir Theory · v0.1</p>
      <p><a href="../../index.html">Language selection</a> · <a href="../privacy-policy.html">Privacy Policy</a></p>
    </div>
  </footer>'''


def cookie_en():
    return '''  <div class="cookie-banner" id="cookie-banner" role="region" aria-label="Cookie notice" hidden>
    <p>We use cookies and Yandex Metrica to analyse traffic and improve the site. By continuing to use the site, you agree to the <a href="../privacy-policy.html">Privacy Policy</a>.</p>
    <button type="button" class="cookie-accept" data-cookie-accept>Accept</button>
  </div>
  <script src="../../assets/cookie-consent.js"></script>'''


def nav_en(active=None):
    items = [
        ("index.html", "Laboratory"),
        ("current-model.html", "Current model"),
        ("registry.html", "Registry"),
        ("questions.html", "Open questions"),
    ]
    links = []
    for href, label in items:
        cur = ' aria-current="page"' if href == active else ""
        links.append(f'          <a href="{href}"{cur}>{label}</a>')
    return '        <nav class="section-nav" aria-label="Laboratory documents">\n' + "\n".join(links) + '\n        </nav>'


def related_en():
    return '''        <section class="related-links" aria-label="Related materials">
          <h2>Related materials</h2>
          <ul>
            <li><a href="../library/index.html">LiveJournal Materials Library — working notes</a></li>
            <li><a href="../origin-of-the-universe-and-stellar-evolution.html">Scientific article “Origin of the Universe, the First Star, and Stellar Evolution: A Working Hypothesis”</a></li>
            <li><a href="../articles/index.html">LiveJournal entries</a></li>
            <li><a href="../index.html">Back to home</a></li>
          </ul>
        </section>'''


def page_html_en(title, desc, canonical, ru_url, h1, eyebrow, meta_lines, status_text, body_html, ld, active=None):
    meta_html = "\n".join("            <p>" + line + "</p>" for line in meta_lines)
    nav_html = nav_en(active) if active else ""
    page = active or "index.html"
    wide = " article-wrap--wide" if "lab-table" in body_html else ""
    return f'''{head_en(title, desc, canonical, ru_url, ld)}
<body>
  <a class="skip-link" href="#main">Skip to content</a>
{header_en(page)}

  <main id="main" class="article-page">
    <div class="wrap article-wrap{wide}">
      <p class="article-back"><a href="../index.html">← Back to home</a></p>

      <article class="article-body">
        <header class="article-header">
          <p class="eyebrow">{eyebrow}</p>
          <h1>{esc(h1)}</h1>
          <div class="page-meta">
{meta_html}
          </div>
          <p class="status article-status"><strong>Status.</strong> {status_text}</p>
{nav_html}
        </header>

{body_html}
      </article>
    </div>
  </main>

{footer_en()}
  <a class="back-to-top" href="#top" aria-label="Back to top" title="Back to top"><span aria-hidden="true">↑</span></a>
{METRIKA}
{cookie_en()}
</body>
</html>
'''


def lab_ld_en(name, canonical, desc, page_type="WebPage"):
    return {
        "@context": "https://schema.org",
        "@type": page_type,
        "name": name,
        "url": canonical,
        "description": desc,
        "inLanguage": "en",
        "dateModified": "2026-12-21",
        "creativeWorkStatus": "Working notes",
        "isPartOf": {"@type": "WebSite", "name": "Plefir Theory", "url": BASE + "/"},
    }
def build_pages():
    out = ROOT / "en" / "lab"
    out.mkdir(parents=True, exist_ok=True)

    hub_body = '''        <p>The Laboratory brings together the working documents of the Plefir Theory research programme: the current working model, the registry of entries, and open questions. These are <strong>working materials</strong>, not a scientific article or final author material; statuses and versions show what is accepted into the working build, what is under discussion, and what is deferred.</p>
        <p>The documents are linked: from the registry you can move to questions and the model, from questions to related entries, and from LiveJournal library cards to the corresponding IDs.</p>

        <h2>Laboratory documents</h2>
        <ul class="library-list">
          <li class="library-item">
            <h3><a href="current-model.html">Current working model — v0.17</a></h3>
            <p class="library-annotation">Snapshot of the working version of 20.12.2026: origins, growth and stability, return of emission, geometry, cascade of worlds, and what remains unresolved.</p>
            <p class="library-links"><a href="current-model.html">Open document</a></p>
          </li>
          <li class="library-item">
            <h3><a href="registry.html">Registry of entries</a></h3>
            <p class="library-annotation">Concepts, hypotheses, questions, and decisions P/H/Q/D with statuses, authors, dates, and links to documents.</p>
            <p class="library-links"><a href="registry.html">Open registry</a></p>
          </li>
          <li class="library-item">
            <h3><a href="questions.html">Open questions</a></h3>
            <p class="library-annotation">Questions on the core of the paradigm, corpus alignment, and empirical checks: what depends on an answer and which approaches are possible.</p>
            <p class="library-links"><a href="questions.html">Open questions</a></p>
          </li>
        </ul>

        <p class="library-callout">The Russian version of this section is also available. The materials are working notes; they have not been peer-reviewed and are not an established scientific theory.</p>''' + related_en()
    hub_desc = "Plefir Theory Laboratory: working model, registry of P/H/Q/D entries, and open questions. Working materials, not a scientific article."
    hub_url = BASE + "/en/lab/"
    hub_html = page_html_en(
        "Laboratory — Plefir Theory",
        hub_desc,
        hub_url,
        BASE + "/ru/laboratoriya/",
        "Laboratory",
        "Plefir Theory · Laboratory · working materials",
        [
            '<strong>Status:</strong> working materials (working hypothesis) · <strong>Version:</strong> v0.17 · <strong>Date:</strong> 21.12.2026',
            '<strong>Section:</strong> Laboratory · <strong>Documents:</strong> current model, registry of entries, open questions',
            '<strong>Summary:</strong> working documents of the research programme with statuses, versions, and cross-links.',
        ],
        "Working materials (working hypothesis). The Laboratory documents have not been peer-reviewed and are not an established scientific theory.",
        hub_body,
        lab_ld_en("Laboratory — Plefir Theory", hub_url, hub_desc, "CollectionPage"),
        active="index.html",
    )
    (out / "index.html").write_text(hub_html, encoding="utf-8")

    cm_h1, cm_lines = base.read_doc("_research/lab/en/current-model.md")
    cm_body = fix_links(base.md_to_html(cm_lines)) + "\n\n" + related_en()
    cm_url = BASE + "/en/lab/current-model.html"
    cm_desc = "Plefir Theory working materials: snapshot of the current working model v0.17 (20.12.2026) — provisions, statuses, and version history. Not a scientific article."
    cm_html = page_html_en(
        "Current working model — v0.17 — Laboratory — Plefir Theory",
        cm_desc,
        cm_url,
        BASE + "/ru/laboratoriya/tekushchaya-model.html",
        cm_h1,
        "Plefir Theory Laboratory · working materials",
        [
            '<strong>Status:</strong> working materials (working hypothesis) · <strong>Version:</strong> v0.17 · <strong>Date:</strong> 21.12.2026',
            '<strong>Section:</strong> Laboratory · <strong>Document:</strong> Current working model · <strong>Snapshot:</strong> 20.12.2026',
            '<strong>Summary:</strong> provisions included in the working version; not a scientific article or approved author material.',
        ],
        "Working materials (working hypothesis). The status “adopted into the working version” means inclusion in the current build, not proof.",
        cm_body,
        lab_ld_en("Current working model — v0.17", cm_url, cm_desc),
        active="current-model.html",
    )
    (out / "current-model.html").write_text(cm_html, encoding="utf-8")

    reg_text = (ROOT / "_research" / "lab" / "en" / "registry.md").read_text(encoding="utf-8")
    reg_ids = re.findall(r"^\|\s*([PHQD]-\d{3})\s*\|", reg_text, re.M)
    reg_counts = {k: sum(1 for i in reg_ids if i.startswith(k)) for k in ("P", "H", "Q", "D")}
    reg_h1, reg_lines = base.read_doc("_research/lab/en/registry.md")
    reg_body = fix_links(base.md_to_html(reg_lines)) + "\n\n" + related_en()
    reg_url = BASE + "/en/lab/registry.html"
    reg_desc = f"Registry of Plefir Theory entries: {len(reg_ids)} records P/H/Q/D — concepts, hypotheses, questions, and decisions with statuses and links. Working materials."
    reg_html = page_html_en(
        "Registry of entries — Laboratory — Plefir Theory",
        reg_desc,
        reg_url,
        BASE + "/ru/laboratoriya/reestr.html",
        reg_h1,
        "Plefir Theory Laboratory · working materials",
        [
            '<strong>Status:</strong> working materials (working hypothesis) · <strong>Version:</strong> snapshot · <strong>Date:</strong> 21.12.2026',
            f'<strong>Section:</strong> Laboratory · <strong>Registry entries:</strong> {len(reg_ids)} (P — {reg_counts["P"]}, H — {reg_counts["H"]}, Q — {reg_counts["Q"]}, D — {reg_counts["D"]})',
            '<strong>Summary:</strong> a single registry of concepts, hypotheses, questions, and decisions with statuses and links to documents.',
        ],
        "Working materials. The registry records entry statuses; it is not a published canon and does not replace the scientific article.",
        reg_body,
        lab_ld_en("Registry of entries — Laboratory", reg_url, reg_desc, "CollectionPage"),
        active="registry.html",
    )
    (out / "registry.html").write_text(reg_html, encoding="utf-8")

    q_text = (ROOT / "_research" / "lab" / "en" / "questions.md").read_text(encoding="utf-8")
    q_ids = re.findall(r"^\|\s*(Q-\d{3})\s*\|", q_text, re.M)
    q_h1, q_lines = base.read_doc("_research/lab/en/questions.md")
    q_body = fix_links(base.md_to_html(q_lines)) + "\n\n" + related_en()
    q_url = BASE + "/en/lab/questions.html"
    q_desc = f"Open questions of Plefir Theory: {len(q_ids)} questions on the core of the paradigm, corpus alignment, and empirical checks. Working materials."
    q_html = page_html_en(
        "Open questions — Laboratory — Plefir Theory",
        q_desc,
        q_url,
        BASE + "/ru/laboratoriya/voprosy.html",
        q_h1,
        "Plefir Theory Laboratory · working materials",
        [
            '<strong>Status:</strong> working materials (working hypothesis) · <strong>Version:</strong> snapshot · <strong>Date:</strong> 21.12.2026',
            f'<strong>Section:</strong> Laboratory · <strong>Questions in tables:</strong> {len(q_ids)}',
            '<strong>Summary:</strong> open and deferred research questions: what depends on an answer, possible approaches, and related entries.',
        ],
        "Working materials. The questions record open points of the research and are not final conclusions.",
        q_body,
        lab_ld_en("Open questions — Laboratory", q_url, q_desc, "CollectionPage"),
        active="questions.html",
    )
    (out / "questions.html").write_text(q_html, encoding="utf-8")
    print("EN lab pages written:", len(list(out.glob("*.html"))), "reg ids:", len(reg_ids), "q ids:", len(q_ids), reg_counts)
def update_site():
    ru_map = [
        ("ru/laboratoriya/index.html", "index.html", "https://piarbook.ru/en/lab/"),
        ("ru/laboratoriya/tekushchaya-model.html", "current-model.html", "https://piarbook.ru/en/lab/current-model.html"),
        ("ru/laboratoriya/reestr.html", "registry.html", "https://piarbook.ru/en/lab/registry.html"),
        ("ru/laboratoriya/voprosy.html", "questions.html", "https://piarbook.ru/en/lab/questions.html"),
    ]
    for rel, en_page, en_url in ru_map:
        p = ROOT / rel
        s = p.read_text(encoding="utf-8")
        if f'hreflang="en"' not in s:
            s = re.sub(
                r'(  <link rel="alternate" hreflang="ru" href="[^"]+">\n)',
                lambda m: m.group(1) + f'  <link rel="alternate" hreflang="en" href="{en_url}">\n',
                s, count=1,
            )
        if f'<a href="../../en/lab/{en_page}" lang="en" hreflang="en">EN</a>' not in s:
            s = s.replace(
                '          <span class="current" aria-current="page">RU</span>',
                f'          <span class="current" aria-current="page">RU</span>\n          <a href="../../en/lab/{en_page}" lang="en" hreflang="en">EN</a>',
                1,
            )
        if rel == "ru/laboratoriya/index.html":
            s = s.replace(
                "Английская версия раздела находится в работе.",
                'Английская версия раздела доступна: <a href="../../en/lab/index.html">Lab</a>.',
            )
        p.write_text(s, encoding="utf-8")

    lab_index = ROOT / "en" / "lab" / "index.html"
    en_pages = [p for p in sorted((ROOT / "en").rglob("*.html")) if "en/lab/" not in p.relative_to(ROOT).as_posix()]
    menu_count = 0
    for p in en_pages:
        s = p.read_text(encoding="utf-8")
        if 'class="site-menu"' not in s:
            continue
        if ">Lab<" in s:
            continue
        m = re.search(r'(<nav class="site-menu"[^>]*>)([\s\S]*?)(</nav>)', s)
        if not m:
            continue
        block = m.group(2)
        bm = re.search(r'([ \t]*)<a href="[^"]+">Library</a>', block)
        if not bm:
            continue
        target = os.path.relpath(lab_index, p.parent).replace("\\", "/")
        new_block = block[:bm.end()] + f'\n{bm.group(1)}<a href="{target}">Lab</a>' + block[bm.end():]
        s = s[:m.start()] + m.group(1) + new_block + m.group(3) + s[m.end():]
        p.write_text(s, encoding="utf-8")
        menu_count += 1
    print("EN menu links added:", menu_count)

    print("EN home laboratory link is in the research-materials block")

    lib_idx = ROOT / "en" / "library" / "index.html"
    s = lib_idx.read_text(encoding="utf-8")
    if 'href="../lab/index.html"' not in s:
        needle = '            <li><a href="../index.html">Back to home</a></li>'
        if needle in s:
            s = s.replace(needle, needle + '\n            <li><a href="../lab/index.html">Laboratory: model, registry, and questions</a></li>', 1)
            lib_idx.write_text(s, encoding="utf-8")
            print("EN library index lab link added")

    art = ROOT / "en" / "origin-of-the-universe-and-stellar-evolution.html"
    s = art.read_text(encoding="utf-8")
    if 'href="lab/index.html"' not in s:
        m = re.search(r'(<section class="related-links" id="related">[\s\S]*?)          </ul>', s)
        if m:
            s = s[:m.end(1)] + '            <li><a href="lab/index.html">Laboratory: current model, registry, and open questions</a></li>\n          </ul>' + s[m.end():]
            art.write_text(s, encoding="utf-8")
            print("EN scientific article lab link added")

    cards = sorted((ROOT / "en" / "library").glob("lj-*.html"))
    changed = 0
    for p in cards:
        s = p.read_text(encoding="utf-8")
        ns = base.linkify_ids(s, "../lab/")
        ns = ns.replace("voprosy.html#", "questions.html#").replace("reestr.html#", "registry.html#")
        if ns != s:
            p.write_text(ns, encoding="utf-8")
            changed += 1
    print("EN cards with newly linked IDs:", changed)
    s = art.read_text(encoding="utf-8")
    ns = base.linkify_ids(s, "lab/")
    ns = ns.replace("voprosy.html#", "questions.html#").replace("reestr.html#", "registry.html#")
    if ns != s:
        art.write_text(ns, encoding="utf-8")
        print("EN scientific article IDs linked")

    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    if "en/lab/" in sm:
        print("sitemap already contains EN lab URLs")
        return
    if sm.count("<loc>") != 249:
        raise ValueError(f"unexpected sitemap count {sm.count('<loc>')}")
    labs = [
        "https://piarbook.ru/en/lab/",
        "https://piarbook.ru/en/lab/current-model.html",
        "https://piarbook.ru/en/lab/registry.html",
        "https://piarbook.ru/en/lab/questions.html",
    ]
    blocks = "".join(f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>2026-12-21</lastmod>\n  </url>\n' for loc in labs)
    sm = sm.replace("</urlset>", blocks + "</urlset>", 1)
    sm_path.write_text(sm, encoding="utf-8")
    print("sitemap updated; loc count:", sm.count("<loc>"))


if __name__ == "__main__":
    build_pages()
    update_site()


