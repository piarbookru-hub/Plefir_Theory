import html
import json
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIB = ROOT / "_research" / "library"
BASE = "https://piarbook.ru"
OG_IMAGE = BASE + "/assets/og-image.png"
OG_ALT = "Plefir Theory — Теория Плэфира"
AUTHOR = {"ru": "С. Н. Якубенко", "en": "S. N. Yakubenko"}
MONTHS_RU = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

ITEMS = json.loads((LIB / "index.json").read_text(encoding="utf-8"))
VALID_IDS = {str(x["id"]) for x in ITEMS}
BY_ID = {str(x["id"]): x for x in ITEMS}


def esc(value):
    return html.escape(str(value), quote=True)


def plain_md(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = text.replace("`", "")
    return html.unescape(text)


def shorten(text, limit=170):
    text = re.sub(r"\s+", " ", plain_md(text)).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    pos = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("; "), cut.rfind(" "))
    if pos >= int(limit * 0.55):
        cut = cut[:pos]
    return cut.rstrip(" ,;:—–-") + "…"


def inline_md(text, current_id=None):
    tokens = []
    def stash(value):
        tokens.append(value)
        return f"\x00{len(tokens) - 1}\x00"

    def label_md(value):
        value = html.escape(value, quote=False)
        value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
        return value

    def code_repl(match):
        return stash("<code>" + html.escape(match.group(1)) + "</code>")

    def link_repl(match):
        label = label_md(match.group(1))
        url = match.group(2).strip()
        if url.lower().startswith("javascript:"):
            url = "#"
        return stash(f'<a href="{html.escape(url, quote=True)}">{label}</a>')

    text = re.sub(r"`([^`]+)`", code_repl, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link_repl, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)

    def lj_repl(match):
        lid = match.group(1)
        if lid not in VALID_IDS:
            return match.group(0)
        if lid == current_id:
            return f'<span class="self-ref">LJ-{lid}</span>'
        return f'<a href="lj-{lid}.html">LJ-{lid}</a>'

    text = re.sub(r"\bLJ-(\d{6})\b", lj_repl, text)

    def restore(value):
        for _ in range(5):
            if "\x00" not in value:
                break
            value = re.sub(r"\x00(\d+)\x00", lambda m: tokens[int(m.group(1))], value)
        return value

    return restore(text)


def parse_table(lines, i):
    rows = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        cells = [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
        if not all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells if cell):
            rows.append(cells)
        i += 1
    if not rows:
        return "", i
    head = "".join(f"<th>{inline_md(cell)}</th>" for cell in rows[0])
    body = ""
    for row in rows[1:]:
        body += "<tr>" + "".join(f"<td>{inline_md(cell)}</td>" for cell in row) + "</tr>"
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>', i


def parse_list(lines, i, current_id=None):
    first = lines[i]
    base_indent = len(first) - len(first.lstrip(" "))
    ordered = bool(re.match(r"^\s*\d+\.\s+", first))
    tag = "ol" if ordered else "ul"
    items = []
    while i < len(lines):
        raw = lines[i]
        if not raw.strip():
            i += 1
            break
        match = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", raw)
        if not match:
            break
        indent = len(match.group(1))
        marker = match.group(2)
        if indent < base_indent:
            break
        if indent > base_indent:
            nested, i = parse_list(lines, i, current_id)
            if items:
                items[-1] += nested
            else:
                items.append(nested)
            continue
        is_ordered = marker[0].isdigit()
        if is_ordered != ordered:
            break
        items.append(inline_md(match.group(3).strip(), current_id))
        i += 1
    return f"<{tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{tag}>", i


def md_to_html(lines, current_id=None):
    parts = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        heading = re.match(r"^(#{2,4})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            parts.append(f"<h{level}>{inline_md(heading.group(2).strip(), current_id)}</h{level}>")
            i += 1
            continue
        if line.lstrip().startswith("|"):
            table_html, i = parse_table(lines, i)
            parts.append(table_html)
            continue
        if re.match(r"^\s*(?:[-*+]|\d+\.)\s+", line):
            list_html, i = parse_list(lines, i, current_id)
            parts.append(list_html)
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip():
            nxt = lines[i]
            if re.match(r"^(#{2,4})\s+", nxt) or nxt.lstrip().startswith("|") or re.match(r"^\s*(?:[-*+]|\d+\.)\s+", nxt):
                break
            para.append(nxt.strip())
            i += 1
        parts.append("<p>" + inline_md(" ".join(para), current_id) + "</p>")
    return "\n".join(parts)


def extract_summary(lines, lang):
    title = "Краткое содержание" if lang == "ru" else "Summary"
    collecting = False
    buf = []
    for line in lines:
        if line.startswith("## "):
            if collecting:
                break
            if line[3:].strip() == title:
                collecting = True
            continue
        if collecting:
            if not line.strip():
                if buf:
                    break
                continue
            if line.lstrip().startswith(("- ", "* ", "> ")):
                if buf:
                    break
                continue
            buf.append(line.strip())
    return " ".join(buf)


def parse_card(path, lang):
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    meta_lines = []
    while i < len(lines) and lines[i].lstrip().startswith(">"):
        meta_lines.append(lines[i].lstrip()[1:].strip())
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines) or not lines[i].startswith("# "):
        raise ValueError(f"no H1 in {path}")
    h1 = lines[i][2:].strip()
    i += 1
    body_lines = lines[i:]
    summary = extract_summary(body_lines, lang)
    return {"meta_lines": meta_lines, "h1": h1, "body": md_to_html(body_lines, path.stem.replace("lj-", "")), "summary": summary}
METRIKA = '''  <!-- Yandex.Metrika counter -->
  <script type="text/javascript">
      (function(m,e,t,r,i,k,a){
          m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
          m[i].l=1*new Date();
          for (var j = 0; j < document.scripts.length; j++) {if (document.scripts[j].src === r) { return; }}
          k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
      })(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id=115233074', 'ym');

      ym(115233074, 'init', {ssr:true, webvisor:true, clickmap:true, ecommerce:"dataLayer", referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true});
  </script>
  <noscript><div><img src="https://mc.yandex.ru/watch/115233074" style="position:absolute; left:-9999px;" alt="" /></div></noscript>
  <!-- /Yandex.Metrika counter -->'''


def head_html(lang, title, desc, canonical, ru_url, en_url, xdefault, depth, og_type, ld):
    prefix = "../" * depth
    locale = "ru_RU" if lang == "ru" else "en_US"
    alt_locale = "en_US" if lang == "ru" else "ru_RU"
    ld_json = json.dumps(ld, ensure_ascii=False, indent=2).replace("</", "<\\/")
    lines = [
        "<!doctype html>",
        f'<html lang="{lang}">',
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f"  <title>{esc(title)}</title>",
        f'  <meta name="description" content="{esc(desc)}">',
        f'  <link rel="stylesheet" href="{prefix}assets/styles.css">',
        f'  <link rel="canonical" href="{esc(canonical)}">',
        f'  <link rel="alternate" hreflang="ru" href="{esc(ru_url)}">',
        f'  <link rel="alternate" hreflang="en" href="{esc(en_url)}">',
        f'  <link rel="alternate" hreflang="x-default" href="{esc(xdefault)}">',
        f'  <link rel="icon" href="{prefix}assets/favicon.svg" type="image/svg+xml">',
        f'  <link rel="icon" href="{prefix}favicon.ico" sizes="any">',
        f'  <link rel="apple-touch-icon" href="{prefix}assets/apple-touch-icon.png">',
        f'  <meta property="og:type" content="{og_type}">',
        '  <meta property="og:site_name" content="Plefir Theory">',
        f'  <meta property="og:title" content="{esc(title)}">',
        f'  <meta property="og:description" content="{esc(desc)}">',
        f'  <meta property="og:url" content="{esc(canonical)}">',
        f'  <meta property="og:locale" content="{locale}">',
        f'  <meta property="og:locale:alternate" content="{alt_locale}">',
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


def site_header(lang, page_name):
    if lang == "ru":
        return f'''  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="../index.html" aria-label="Plefir Theory — главная">
        <span class="brand-mark" aria-hidden="true">ТП</span>
        <span class="brand-text">
          <strong>Plefir Theory</strong>
          <span>Теория Плэфира</span>
        </span>
      </a>
      <div class="header-right">
        <nav class="site-menu" aria-label="Основное меню">
          <a href="../">Статьи</a>
          <a href="../stati/index.html">Записи LiveJournal</a>
          <a href="index.html">Библиотека</a>
          <a href="../laboratoriya/index.html">Лаборатория</a>
          <a href="../kontakty.html">Контакты</a>
          <a href="../index.html#sources">Первоисточники</a>
        </nav>
        <nav class="lang-switch" aria-label="Язык">
          <span class="current" aria-current="page">RU</span>
          <a href="../../en/library/{page_name}" lang="en" hreflang="en">EN</a>
        </nav>
      </div>
    </div>
  </header>'''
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
          <a href="index.html">Library</a>
          <a href="../lab/index.html">Lab</a>
          <a href="../contacts.html">Contacts</a>
          <a href="../index.html#sources">Primary sources</a>
        </nav>
        <nav class="lang-switch" aria-label="Language">
          <a href="../../ru/biblioteka/{page_name}" lang="ru" hreflang="ru">RU</a>
          <span class="current" aria-current="page">EN</span>
        </nav>
      </div>
    </div>
  </header>'''


def site_footer(lang):
    if lang == "ru":
        return '''  <footer class="site-footer">
    <div class="wrap footer-inner">
      <p>© С. Н. Якубенко, 2026 · Plefir Theory · v0.1</p>
      <p><a href="../../index.html">Выбор языка</a> · <a href="../politika-konfidencialnosti.html">Политика конфиденциальности</a></p>
    </div>
  </footer>'''
    return '''  <footer class="site-footer">
    <div class="wrap footer-inner">
      <p>© S. N. Yakubenko, 2026 · Plefir Theory · v0.1</p>
      <p><a href="../../index.html">Language selection</a> · <a href="../privacy-policy.html">Privacy Policy</a></p>
    </div>
  </footer>'''


def cookie_banner(lang):
    if lang == "ru":
        aria = "Уведомление о cookie"
        text = 'Мы используем cookie и Яндекс.Метрику, чтобы анализировать посещаемость и улучшать сайт. Продолжая пользоваться сайтом, вы соглашаетесь с <a href="../politika-konfidencialnosti.html">политикой конфиденциальности</a>.'
        button = "Принять"
    else:
        aria = "Cookie notice"
        text = 'We use cookies and Yandex Metrica to analyse traffic and improve the site. By continuing to use the site, you agree to the <a href="../privacy-policy.html">Privacy Policy</a>.'
        button = "Accept"
    return f'''  <div class="cookie-banner" id="cookie-banner" role="region" aria-label="{aria}" hidden>
    <p>{text}</p>
    <button type="button" class="cookie-accept" data-cookie-accept>{button}</button>
  </div>
  <script src="../../assets/cookie-consent.js"></script>'''


BACK_TOP = '''  <a class="back-to-top" href="#top" aria-label="{label}" title="{label}"><span aria-hidden="true">↑</span></a>'''
def breadcrumbs(lang, is_index=False):
    if lang == "ru":
        aria = "Навигация по разделу"
        label = "Библиотека"
        notes = "рабочие заметки"
        current = ' aria-current="page"' if is_index else ""
        notes_href = "#working-notes" if is_index else "index.html#working-notes"
        return f'<nav class="eyebrow breadcrumbs" aria-label="{aria}"><a href="../index.html">Plefir Theory</a> · <a href="index.html"{current}>{label}</a> · <a href="{notes_href}">{notes}</a></nav>'
    aria = "Section navigation"
    label = "Library"
    notes = "Working notes"
    current = ' aria-current="page"' if is_index else ""
    notes_href = "#working-notes" if is_index else "index.html#working-notes"
    return f'<nav class="eyebrow breadcrumbs" aria-label="{aria}"><a href="../index.html">Plefir Theory</a> · <a href="index.html"{current}>{label}</a> · <a href="{notes_href}">{notes}</a></nav>'


def linkify_ids(source, lang):
    skip_tags = {"a", "script", "style", "code", "pre", "title"}
    if lang == "ru":
        registry = "../laboratoriya/reestr.html"
        questions = "../laboratoriya/voprosy.html"
    else:
        registry = "../lab/registry.html"
        questions = "../lab/questions.html"
    tokens = re.split(r"(<[^>]+>)", source)
    stack = []
    out = []
    def repl(match):
        rid = match.group(1)
        target = questions if rid.startswith("Q-") else registry
        return f'<a href="{target}#{rid}">{rid}</a>'
    for token in tokens:
        if token.startswith("<"):
            tag = re.match(r"<\s*(/?)\s*([a-zA-Z0-9]+)", token)
            if tag:
                closing = bool(tag.group(1))
                name = tag.group(2).lower()
                if closing:
                    if name in stack:
                        idx = len(stack) - 1 - stack[::-1].index(name)
                        stack = stack[:idx]
                elif not token.rstrip(">").endswith("/") and name not in {"meta", "link", "img", "br", "hr", "input"}:
                    stack.append(name)
            out.append(token)
        else:
            if not any(t in skip_tags for t in stack):
                token = re.sub(r"(?<![\w-])([PHQD]-\d{3})(?![\w-])", repl, token)
            out.append(token)
    return "".join(out)


def card_page_html(lang, item, card):
    lid = str(item["id"])
    slug = item["slug"]
    page_name = f"lj-{lid}.html"
    h1 = card["h1"]
    snippet = shorten(card["summary"] or item["title_" + lang], 150)
    if lang == "ru":
        title = f"{h1} — Plefir Theory"
        desc = f"{snippet} · LJ-{lid}: карточка библиотеки Plefir Theory (рабочие заметки)."
        canonical = f"{BASE}/ru/biblioteka/{page_name}"
        ru_url = canonical
        en_url = f"{BASE}/en/library/{page_name}"
        xdefault = ru_url
        index_url = f"{BASE}/ru/biblioteka/"
        archive_href = f"../stati/{slug}.html"
        article_href = "../vozniknovenie-vselennoy-i-evolyuciya-zvezd.html"
        skip = "К содержанию"
        back_label = "← В библиотеку"
        eyebrow = "Библиотека Plefir Theory · рабочие заметки"
        status_text = "Рабочие заметки. Карточка содержит аналитическую сводку и не является окончательным материалом автора."
        related_title = "Связанные материалы"
        related_items = [
            (archive_href, "Запись LiveJournal на сайте"),
            (article_href, "Научная статья «Возникновение Вселенной, Первая звезда и эволюция звёзд: рабочая гипотеза»"),
            ("../index.html", "На главную"),
            ("index.html", "Все карточки библиотеки и хронология работы"),
        ]
        collection_name = "Библиотека материалов LiveJournal"
        status_ld = "Рабочие заметки"
        back_top = "Наверх"
        author = AUTHOR["ru"]
    else:
        title = f"{h1} — Plefir Theory"
        desc = f"{snippet} · LJ-{lid}: Plefir Theory library card (working notes)."
        canonical = f"{BASE}/en/library/{page_name}"
        ru_url = f"{BASE}/ru/biblioteka/{page_name}"
        en_url = canonical
        xdefault = ru_url
        index_url = f"{BASE}/en/library/"
        archive_href = f"../articles/{slug}.html"
        article_href = "../origin-of-the-universe-and-stellar-evolution.html"
        skip = "Skip to content"
        back_label = "← Back to library"
        eyebrow = "Plefir Theory Library · working notes"
        status_text = "Working notes. This card contains an analytical summary and is not final author material."
        related_title = "Related materials"
        related_items = [
            (archive_href, "LiveJournal entry on the website"),
            (article_href, "Scientific article “Origin of the Universe, the First Star, and Stellar Evolution: A Working Hypothesis”"),
            ("../index.html", "Back to home"),
            ("index.html", "All library cards and timeline"),
        ]
        collection_name = "LiveJournal Materials Library"
        status_ld = "Working notes"
        back_top = "Back to top"
        author = AUTHOR["en"]
    eyebrow_html = breadcrumbs(lang)
    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": h1,
        "description": desc,
        "url": canonical,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "inLanguage": lang,
        "author": {"@type": "Person", "name": author},
        "publisher": {"@type": "Organization", "name": "Plefir Theory", "url": BASE + "/"},
        "datePublished": "2026-12-20",
        "dateModified": "2026-12-21",
        "creativeWorkStatus": status_ld,
        "isBasedOn": item["original_url"],
        "isPartOf": {"@type": "CollectionPage", "name": collection_name, "url": index_url},
    }
    meta_html = "\n".join("            <p>" + inline_md(line, lid) + "</p>" for line in card["meta_lines"])
    related_html = "\n".join(f'            <li><a href="{esc(href)}">{esc(label)}</a></li>' for href, label in related_items)
    return f'''{head_html(lang, title, desc, canonical, ru_url, en_url, xdefault, 2, "article", ld)}
<body>
  <a class="skip-link" href="#main">{skip}</a>
{site_header(lang, page_name)}

  <main id="main" class="article-page">
    <div class="wrap article-wrap">
      <p class="article-back"><a href="index.html">{back_label}</a></p>

      <article class="article-body">
        <header class="article-header">
          {eyebrow_html}
          <h1>{esc(h1)}</h1>
          <div class="page-meta">
{meta_html}
          </div>
          <p class="status article-status"><strong>{"Статус." if lang == "ru" else "Status."}</strong> {status_text}</p>
        </header>

{card["body"]}

        <section class="related-links" aria-label="{related_title}">
          <h2>{related_title}</h2>
          <ul>
{related_html}
          </ul>
        </section>
      </article>
    </div>
  </main>

{site_footer(lang)}
{BACK_TOP.format(label=back_top)}
{METRIKA}
{cookie_banner(lang)}
</body>
</html>
'''
def index_page_html(lang, parsed, sorted_items):
    count = len(ITEMS)
    groups = []
    current = None
    for item in sorted_items:
        ym = item["date_iso"][:7]
        if current is None or current[0] != ym:
            current = (ym, [])
            groups.append(current)
        current[1].append(item)
    lang_dir = "ru/biblioteka" if lang == "ru" else "en/library"
    page_name = "index.html"
    ru_url = f"{BASE}/ru/biblioteka/"
    en_url = f"{BASE}/en/library/"
    if lang == "ru":
        canonical = ru_url
        title = "Библиотека материалов LiveJournal — Plefir Theory"
        desc = f"Рабочие заметки Plefir Theory: {count} карточек записей LiveJournal с краткими содержаниями, тезисами, связями с рабочей моделью и хронологией этапов."
        h1 = "Библиотека материалов LiveJournal"
        skip = "К содержанию"
        back_label = "← На главную"
        eyebrow = "Plefir Theory · Библиотека · рабочие заметки"
        status_text = "Рабочие заметки. Карточки содержат аналитическую сводку и не являются окончательным материалом автора."
        meta_html = f'''            <p><strong>Статус:</strong> рабочие заметки (не материал автора) · <strong>Версия:</strong> v0.1 · <strong>Дата:</strong> 21.12.2026</p>
            <p><strong>Раздел:</strong> Библиотека материалов LiveJournal · <strong>Карточек:</strong> {count} (RU + EN)</p>
            <p><strong>Кратко:</strong> карточки записей LiveJournal с краткими содержаниями, связями с рабочей моделью и хронологией этапов.</p>'''
        intro = f'''        <p>В библиотеке собраны {count} карточек записей LiveJournal по тегам «Теория Плэфира», «Космологическая модель Первой звезды» и «Социальные отношения». Это <strong>рабочие заметки</strong>: краткие содержания, ключевые тезисы, термины, связи с рабочей моделью и открытые вопросы. Карточки расположены в хронологическом порядке — от ранних записей к поздним, чтобы был виден ход работы и её этапы.</p>
        <p>Каждая карточка ведёт к первоисточнику в LiveJournal, к странице записи на сайте, к научной статье и к связанным карточкам. <a href="../vozniknovenie-vselennoy-i-evolyuciya-zvezd.html">Научная статья</a> · <a href="../stati/index.html">Записи LiveJournal</a> · <a href="../index.html">На главную</a>.</p>'''
        toc_label = "Этапы работы"
        archive_prefix = "../stati/"
        archive_label = "Запись LiveJournal на сайте"
        orig_label = "Оригинал"
        related = [
            ("../vozniknovenie-vselennoy-i-evolyuciya-zvezd.html", "Научная статья «Возникновение Вселенной, Первая звезда и эволюция звёзд: рабочая гипотеза»"),
            ("../stati/index.html", "Записи LiveJournal"),
            ("../index.html", "На главную"),
        ]
        collection_name = "Библиотека материалов LiveJournal"
        back_top = "Наверх"
        author = AUTHOR["ru"]
        months = MONTHS_RU
    else:
        canonical = en_url
        title = "LiveJournal Materials Library — Plefir Theory"
        desc = f"Plefir Theory working notes: {count} LiveJournal entry cards with summaries, theses, links to the working model, and a timeline of stages."
        h1 = "LiveJournal Materials Library"
        skip = "Skip to content"
        back_label = "← Back to home"
        eyebrow = "Plefir Theory · Library · working notes"
        status_text = "Working notes. The cards contain analytical summaries and are not final author material."
        meta_html = f'''            <p><strong>Status:</strong> working notes (not author material) · <strong>Version:</strong> v0.1 · <strong>Date:</strong> 21.12.2026</p>
            <p><strong>Section:</strong> LiveJournal Materials Library · <strong>Cards:</strong> {count} (RU + EN)</p>
            <p><strong>Summary:</strong> LiveJournal entry cards with summaries, links to the working model, and a chronology of stages.</p>'''
        intro = f'''        <p>The library contains {count} cards for LiveJournal entries tagged “Plefir Theory”, “The First Star Cosmological Model”, and “Social Relations”. These are <strong>working notes</strong>: summaries, key theses, terms, links to the working model, and open questions. The cards are ordered chronologically, from earlier entries to later ones, so that the progress and stages of the work are visible.</p>
        <p>Each card links to the original LiveJournal entry, the entry page on this website, the scientific article, and related cards. <a href="../origin-of-the-universe-and-stellar-evolution.html">Scientific article</a> · <a href="../articles/index.html">LiveJournal entries</a> · <a href="../index.html">Back to home</a>.</p>'''
        toc_label = "Stages of work"
        archive_prefix = "../articles/"
        archive_label = "LiveJournal entry on the website"
        orig_label = "Original"
        related = [
            ("../origin-of-the-universe-and-stellar-evolution.html", "Scientific article “Origin of the Universe, the First Star, and Stellar Evolution: A Working Hypothesis”"),
            ("../articles/index.html", "LiveJournal entries"),
            ("../index.html", "Back to home"),
        ]
        collection_name = "LiveJournal Materials Library"
        back_top = "Back to top"
        author = AUTHOR["en"]
        months = MONTHS_EN
    eyebrow_html = breadcrumbs(lang, is_index=True)
    ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": title,
        "url": canonical,
        "description": desc,
        "inLanguage": lang,
        "dateModified": "2026-12-21",
        "isPartOf": {"@type": "WebSite", "name": "Plefir Theory", "url": BASE + "/"},
    }
    toc = []
    blocks = []
    for ym, group in groups:
        year, month = ym.split("-")
        month_label = (months[int(month) - 1].capitalize() if lang == "ru" else months[int(month) - 1]) + f" {year}"
        anchor = f"month-{ym}"
        toc.append(f'          <a href="#{anchor}">{esc(month_label)} ({len(group)})</a>')
        items_html = []
        for item in group:
            lid = str(item["id"])
            card = parsed[(lang, lid)]
            short = shorten(card["summary"] or item["title_" + lang], 180)
            date_local = item["date_ru"] if lang == "ru" else item["date_en"]
            archive_href = archive_prefix + item["slug"] + ".html"
            items_html.append(f'''          <li class="library-item">
            <p class="library-date"><time datetime="{item["date_iso"]}T{item["time"]}">{esc(date_local)}</time></p>
            <h3><a href="lj-{lid}.html">{esc(card["h1"])}</a></h3>
            <p class="library-annotation">{esc(short)}</p>
            <p class="library-links"><a href="{esc(archive_href)}">{archive_label}</a> · <a href="{esc(item["original_url"])}" target="_blank" rel="noopener noreferrer">{orig_label}</a></p>
          </li>''')
        blocks.append(f'''        <h2 id="{anchor}">{esc(month_label)}</h2>
        <ul class="library-list">
{chr(10).join(items_html)}
        </ul>''')
    toc_html = "\n".join(toc)
    blocks_html = "\n\n".join(blocks)
    related_html = "\n".join(f'            <li><a href="{esc(href)}">{esc(label)}</a></li>' for href, label in related)
    return f'''{head_html(lang, title, desc, canonical, ru_url, en_url, ru_url, 2, "website", ld)}
<body>
  <a class="skip-link" href="#main">{skip}</a>
{site_header(lang, page_name)}

  <main id="main" class="article-page">
    <div class="wrap article-wrap">
      <p class="article-back"><a href="../index.html">{back_label}</a></p>

      <article class="article-body">
        <header class="article-header">
          {eyebrow_html}
          <h1>{esc(h1)}</h1>
          <div class="page-meta">
{meta_html}
          </div>
          <p class="status article-status" id="working-notes"><strong>{"Статус." if lang == "ru" else "Status."}</strong> {status_text}</p>
        </header>

{intro}

        <nav class="section-nav" aria-label="{toc_label}">
{toc_html}
        </nav>

{blocks_html}

        <section class="related-links" aria-label="{"Связанные материалы" if lang == "ru" else "Related materials"}">
          <h2>{"Связанные материалы" if lang == "ru" else "Related materials"}</h2>
          <ul>
{related_html}
          </ul>
        </section>
      </article>
    </div>
  </main>

{site_footer(lang)}
{BACK_TOP.format(label=back_top)}
{METRIKA}
{cookie_banner(lang)}
</body>
</html>
'''


def main():
    parsed = {}
    for lang in ("ru", "en"):
        for item in ITEMS:
            lid = str(item["id"])
            path = LIB / lang / f"lj-{lid}.md"
            if not path.exists():
                raise ValueError(f"missing card {path}")
            parsed[(lang, lid)] = parse_card(path, lang)
    out_dirs = {"ru": ROOT / "ru" / "biblioteka", "en": ROOT / "en" / "library"}
    for out_dir in out_dirs.values():
        out_dir.mkdir(parents=True, exist_ok=True)
    sorted_items = sorted(ITEMS, key=lambda x: (x["date_iso"], x["time"], str(x["id"])))
    written = 0
    for item in ITEMS:
        lid = str(item["id"])
        for lang in ("ru", "en"):
            page = linkify_ids(card_page_html(lang, item, parsed[(lang, lid)]), lang)
            (out_dirs[lang] / f"lj-{lid}.html").write_text(page, encoding="utf-8")
            written += 1
    for lang in ("ru", "en"):
        page = index_page_html(lang, parsed, sorted_items)
        (out_dirs[lang] / "index.html").write_text(page, encoding="utf-8")
        written += 1
    print("generated library pages:", written)


if __name__ == "__main__":
    main()



