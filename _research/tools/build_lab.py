import html
import json
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = "https://piarbook.ru"
OG_IMAGE = BASE + "/assets/og-image.png"
OG_ALT = "Plefir Theory — Теория Плэфира"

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

LATEX_MAP = {
    r"\pi": "π", r"\sigma": "σ", r"\varepsilon": "ε", r"\epsilon": "ε",
    r"\nabla": "∇", r"\partial": "∂", r"\Phi": "Φ", r"\rho": "ρ",
    r"\beta": "β", r"\gamma": "γ", r"\alpha": "α", r"\lambda": "λ",
    r"\delta": "δ", r"\tau": "τ", r"\theta": "θ", r"\mu": "μ",
    r"\approx": "≈", r"\sim": "∼", r"\to": "→", r"\rightarrow": "→",
    r"\Rightarrow": "⇒", r"\ge": "≥", r"\geq": "≥", r"\le": "≤",
    r"\leq": "≤", r"\ne": "≠", r"\neq": "≠", r"\pm": "±",
    r"\cdot": "·", r"\times": "×", r"\infty": "∞", r"\sum": "Σ",
    r"\int": "∫", r"\sqrt": "√",
}
CODE_LINKS = {
    "current-model.md": "tekushchaya-model.html",
    "registry.md": "reestr.html",
    "questions.md": "voprosy.html",
}


def esc(v):
    return html.escape(str(v), quote=True)


def formula_html(expr):
    s = html.escape(expr.strip())
    for cmd in sorted(LATEX_MAP, key=len, reverse=True):
        s = s.replace(cmd, LATEX_MAP[cmd])
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", s)
    s = re.sub(r"\^\{([^{}]+)\}", r"<sup>\1</sup>", s)
    s = re.sub(r"\^([A-Za-z0-9+\-]+)", r"<sup>\1</sup>", s)
    s = re.sub(r"_\{([^{}]+)\}", r"<sub>\1</sub>", s)
    s = re.sub(r"_([A-Za-z0-9]+)", r"<sub>\1</sub>", s)
    return f'<span class="formula">{s}</span>'


def inline_md(text, link_ids=True):
    tokens = []

    def stash(value):
        tokens.append(value)
        return f"\x00{len(tokens) - 1}\x00"

    def code_repl(match):
        value = match.group(1)
        href = CODE_LINKS.get(value)
        if href:
            return stash(f'<a href="{href}"><code>{html.escape(value)}</code></a>')
        return stash("<code>" + html.escape(value) + "</code>")

    def latex_repl(match):
        return stash(formula_html(match.group(1)))

    def link_repl(match):
        label = html.escape(match.group(1), quote=False)
        label = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", label)
        url = match.group(2).strip()
        if url.lower().startswith("javascript:"):
            url = "#"
        return stash(f'<a href="{html.escape(url, quote=True)}">{label}</a>')

    text = re.sub(r"`([^`]+)`", code_repl, text)
    text = re.sub(r"\\\((.+?)\\\)", latex_repl, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link_repl, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)

    if link_ids:
        def id_repl(match):
            rid = match.group(1)
            if rid.startswith("Q-"):
                return f'<a href="voprosy.html#{rid}">{rid}</a>'
            return f'<a href="reestr.html#{rid}">{rid}</a>'

        text = re.sub(r"(?<![\w-])([PHQD]-\d{3})(?![\w-])", id_repl, text)

    def restore(value):
        for _ in range(6):
            if "\x00" not in value:
                break
            value = re.sub(r"\x00(\d+)\x00", lambda m: tokens[int(m.group(1))], value)
        return value

    return restore(text)


def parse_table(lines, i):
    rows = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        cells = [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
        sep = all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells if cell)
        if not sep:
            rows.append(cells)
        i += 1
    if not rows:
        return "", i
    labels = [re.sub(r"[*`]", "", cell).strip() for cell in rows[0]]
    kind = ""
    if labels and labels[0] == "ID":
        if len(labels) == 7:
            kind = " lab-table--registry"
        elif len(labels) == 6:
            kind = " lab-table--questions"
    head = "".join(f"<th>{inline_md(cell)}</th>" for cell in rows[0])
    body = ""
    for row in rows[1:]:
        rid = row[0].strip() if row and re.fullmatch(r"[PHQD]-\d{3}", row[0].strip()) else None
        tds = []
        for idx, cell in enumerate(row):
            link = not (idx == 0 and rid)
            label = esc(labels[idx]) if idx < len(labels) else ""
            tds.append(f'<td data-label="{label}">{inline_md(cell, link_ids=link)}</td>')
        attrs = f' id="{rid}"' if rid else ""
        body += f"<tr{attrs}>" + "".join(tds) + "</tr>"
    return f'<div class="table-wrap lab-table-wrap"><table class="lab-table{kind}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>', i


def parse_list(lines, i):
    first = lines[i]
    base = len(first) - len(first.lstrip(" "))
    ordered = bool(re.match(r"^\s*\d+\.\s+", first))
    tag = "ol" if ordered else "ul"
    items = []
    while i < len(lines):
        raw = lines[i]
        if not raw.strip():
            i += 1
            break
        m = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", raw)
        if not m:
            break
        indent = len(m.group(1))
        if indent < base:
            break
        if indent > base:
            nested, i = parse_list(lines, i)
            if items:
                items[-1] += nested
            else:
                items.append(nested)
            continue
        if m.group(2)[0].isdigit() != ordered:
            break
        items.append(inline_md(m.group(3).strip()))
        i += 1
    return f"<{tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{tag}>", i


def md_to_html(lines):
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
            text = heading.group(2).strip()
            anchor = ""
            sec = re.match(r"^(\d+)\.", text)
            if sec:
                anchor = f' id="section-{sec.group(1)}"'
            parts.append(f"<h{level}{anchor}>{inline_md(text)}</h{level}>")
            i += 1
            continue
        if line.lstrip().startswith("|"):
            table, i = parse_table(lines, i)
            parts.append(table)
            continue
        if re.match(r"^\s*(?:[-*+]|\d+\.)\s+", line):
            lst, i = parse_list(lines, i)
            parts.append(lst)
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip():
            nxt = lines[i]
            if re.match(r"^(#{2,4})\s+", nxt) or nxt.lstrip().startswith("|") or re.match(r"^\s*(?:[-*+]|\d+\.)\s+", nxt):
                break
            para.append(nxt.strip())
            i += 1
        parts.append("<p>" + inline_md(" ".join(para)) + "</p>")
    return "\n".join(parts)


def read_doc(rel):
    lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines) and lines[i].lstrip().startswith(">"):
        i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines) or not lines[i].startswith("# "):
        raise ValueError(f"no H1 in {rel}")
    h1 = lines[i][2:].strip()
    return h1, lines[i + 1:]
def head_html(title, desc, canonical, ld):
    ld_json = json.dumps(ld, ensure_ascii=False, indent=2).replace("</", "<\\/")
    lines = [
        "<!doctype html>",
        '<html lang="ru">',
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f"  <title>{esc(title)}</title>",
        f'  <meta name="description" content="{esc(desc)}">',
        '  <link rel="stylesheet" href="../../assets/styles.css">',
        f'  <link rel="canonical" href="{esc(canonical)}">',
        f'  <link rel="alternate" hreflang="ru" href="{esc(canonical)}">',
        f'  <link rel="alternate" hreflang="x-default" href="{esc(canonical)}">',
        '  <link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml">',
        '  <link rel="icon" href="../../favicon.ico" sizes="any">',
        '  <link rel="apple-touch-icon" href="../../assets/apple-touch-icon.png">',
        '  <meta property="og:type" content="website">',
        '  <meta property="og:site_name" content="Plefir Theory">',
        f'  <meta property="og:title" content="{esc(title)}">',
        f'  <meta property="og:description" content="{esc(desc)}">',
        f'  <meta property="og:url" content="{esc(canonical)}">',
        '  <meta property="og:locale" content="ru_RU">',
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


def lab_header():
    return '''  <header class="site-header">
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
          <a href="../biblioteka/index.html">Библиотека</a>
          <a href="index.html">Лаборатория</a>
          <a href="../kontakty.html">Контакты</a>
          <a href="../index.html#sources">Первоисточники</a>
        </nav>
        <nav class="lang-switch" aria-label="Язык">
          <span class="current" aria-current="page">RU</span>
        </nav>
      </div>
    </div>
  </header>'''


def lab_footer():
    return '''  <footer class="site-footer">
    <div class="wrap footer-inner">
      <p>© С. Н. Якубенко, 2026 · Plefir Theory · v0.1</p>
      <p><a href="../../index.html">Выбор языка</a> · <a href="../politika-konfidencialnosti.html">Политика конфиденциальности</a></p>
    </div>
  </footer>'''


def lab_cookie():
    return '''  <div class="cookie-banner" id="cookie-banner" role="region" aria-label="Уведомление о cookie" hidden>
    <p>Мы используем cookie и Яндекс.Метрику, чтобы анализировать посещаемость и улучшать сайт. Продолжая пользоваться сайтом, вы соглашаетесь с <a href="../politika-konfidencialnosti.html">политикой конфиденциальности</a>.</p>
    <button type="button" class="cookie-accept" data-cookie-accept>Принять</button>
  </div>
  <script src="../../assets/cookie-consent.js"></script>'''


def lab_nav(active=None):
    items = [
        ("index.html", "Лаборатория"),
        ("tekushchaya-model.html", "Текущая модель"),
        ("reestr.html", "Реестр записей"),
        ("voprosy.html", "Открытые вопросы"),
    ]
    links = []
    for href, label in items:
        cur = ' aria-current="page"' if href == active else ""
        links.append(f'          <a href="{href}"{cur}>{label}</a>')
    return '        <nav class="section-nav" aria-label="Документы лаборатории">\n' + "\n".join(links) + '\n        </nav>'


def page_html(title, desc, canonical, h1, eyebrow, meta_lines, status_text, body_html, ld, active=None):
    meta_html = "\n".join("            <p>" + line + "</p>" for line in meta_lines)
    nav_html = lab_nav(active) if active else ""
    wide = " article-wrap--wide" if "lab-table" in body_html else ""
    return f'''{head_html(title, desc, canonical, ld)}
<body>
  <a class="skip-link" href="#main">К содержанию</a>
{lab_header()}

  <main id="main" class="article-page">
    <div class="wrap article-wrap{wide}">
      <p class="article-back"><a href="../index.html">← На главную</a></p>

      <article class="article-body">
        <header class="article-header">
          <p class="eyebrow">{eyebrow}</p>
          <h1>{esc(h1)}</h1>
          <div class="page-meta">
{meta_html}
          </div>
          <p class="status article-status"><strong>Статус.</strong> {status_text}</p>
{nav_html}
        </header>

{body_html}
      </article>
    </div>
  </main>

{lab_footer()}
  <a class="back-to-top" href="#top" aria-label="Наверх" title="Наверх"><span aria-hidden="true">↑</span></a>
{METRIKA}
{lab_cookie()}
</body>
</html>
'''


def lab_ld(name, canonical, desc, page_type="WebPage"):
    return {
        "@context": "https://schema.org",
        "@type": page_type,
        "name": name,
        "url": canonical,
        "description": desc,
        "inLanguage": "ru",
        "dateModified": "2026-12-22",
        "creativeWorkStatus": "Рабочие материалы",
        "isPartOf": {"@type": "WebSite", "name": "Plefir Theory", "url": BASE + "/"},
    }
def related_block():
    return '''        <section class="related-links" aria-label="Связанные материалы">
          <h2>Связанные материалы</h2>
          <ul>
            <li><a href="../biblioteka/index.html">Библиотека материалов LiveJournal — рабочие заметки</a></li>
            <li><a href="../vozniknovenie-vselennoy-i-evolyuciya-zvezd.html">Научная статья «Возникновение Вселенной, Первая звезда и эволюция звёзд: рабочая гипотеза»</a></li>
            <li><a href="../stati/index.html">Записи LiveJournal</a></li>
            <li><a href="../index.html">На главную</a></li>
          </ul>
        </section>'''


def build_lab_pages():
    reg_text = (ROOT / "_research" / "registry.md").read_text(encoding="utf-8")
    q_text = (ROOT / "_research" / "questions.md").read_text(encoding="utf-8")
    reg_ids = re.findall(r"^\|\s*([PHQD]-\d{3})\s*\|", reg_text, re.M)
    q_ids = re.findall(r"^\|\s*(Q-\d{3})\s*\|", q_text, re.M)
    reg_counts = {k: sum(1 for i in reg_ids if i.startswith(k)) for k in ("P", "H", "Q", "D")}
    out = ROOT / "ru" / "laboratoriya"
    out.mkdir(parents=True, exist_ok=True)

    hub_body = '''        <p>В лаборатории собраны рабочие документы исследовательской программы «Теория Плэфира»: текущая рабочая модель, реестр записей и открытые вопросы. Это <strong>рабочие материалы</strong>, а не научная статья и не окончательный материал автора; статусы и версии показывают, что именно сейчас принято в работу, что обсуждается и что отложено.</p>
        <p>Документы связаны между собой: из реестра можно перейти к вопросам и модели, из вопросов — к связанным записям, а из карточек библиотеки LiveJournal — к соответствующим ID.</p>

        <h2>Документы лаборатории</h2>
        <ul class="library-list">
          <li class="library-item">
            <h3><a href="tekushchaya-model.html">Текущая рабочая модель — v0.27</a></h3>
            <p class="library-annotation">Снимок рабочей версии от 22.12.2026: начала, рост и устойчивость, возврат излучения, геометрия, каскад миров и что пока не решено.</p>
            <p class="library-links"><a href="tekushchaya-model.html">Открыть документ</a></p>
          </li>
          <li class="library-item">
            <h3><a href="reestr.html">Реестр записей</a></h3>
            <p class="library-annotation">Понятия, гипотезы, вопросы и решения P/H/Q/D со статусами, авторами, датами и ссылками на документы.</p>
            <p class="library-links"><a href="reestr.html">Открыть реестр</a></p>
          </li>
          <li class="library-item">
            <h3><a href="voprosy.html">Открытые вопросы</a></h3>
            <p class="library-annotation">Вопросы по ядру парадигмы, согласованию корпуса и эмпирическим проверкам: что зависит от ответа и какие подходы возможны.</p>
            <p class="library-links"><a href="voprosy.html">Открыть список вопросов</a></p>
          </li>
        </ul>

        <p class="library-callout">Английская версия раздела доступна: <a href="../../en/lab/index.html">Lab</a>. Материалы лаборатории — рабочие заметки; они не проходили научное рецензирование и не являются общепризнанной научной теорией.</p>''' + related_block()

    hub_meta = [
        '<strong>Статус:</strong> рабочие материалы (рабочая гипотеза) · <strong>Версия:</strong> v0.27 · <strong>Дата:</strong> 22.12.2026',
        '<strong>Раздел:</strong> Лаборатория · <strong>Документы:</strong> текущая модель, реестр записей, открытые вопросы',
        '<strong>Кратко:</strong> рабочие документы исследования со статусами, версиями и перекрёстными ссылками.',
    ]
    hub_desc = 'Лаборатория Plefir Theory: рабочая модель, реестр записей P/H/Q/D и открытые вопросы. Рабочие материалы, не научная статья.'
    hub_url = BASE + "/ru/laboratoriya/"
    hub_html = page_html(
        "Лаборатория — Plefir Theory",
        hub_desc,
        hub_url,
        "Лаборатория",
        "Plefir Theory · Лаборатория · рабочие материалы",
        hub_meta,
        "Рабочие материалы (рабочая гипотеза). Документы лаборатории не проходили научное рецензирование и не являются общепризнанной научной теорией.",
        hub_body,
        lab_ld("Лаборатория — Plefir Theory", hub_url, hub_desc, "CollectionPage"),
        active="index.html",
    )
    (out / "index.html").write_text(hub_html, encoding="utf-8")

    cm_h1, cm_lines = read_doc("_research/current-model.md")
    cm_body = md_to_html(cm_lines) + "\n\n" + related_block()
    cm_url = BASE + "/ru/laboratoriya/tekushchaya-model.html"
    cm_desc = "Рабочие материалы Plefir Theory: снимок текущей рабочей модели v0.27 (22.12.2026) — положения, статусы и история версий. Не научная статья."
    cm_meta = [
        '<strong>Статус:</strong> рабочие материалы (рабочая гипотеза) · <strong>Версия:</strong> v0.27 · <strong>Дата:</strong> 22.12.2026',
        '<strong>Раздел:</strong> Лаборатория · <strong>Документ:</strong> Текущая рабочая модель · <strong>Снимок:</strong> 22.12.2026',
        '<strong>Кратко:</strong> сводка положений, включённых в рабочую версию; не научная статья и не согласованный материал автора.',
    ]
    cm_html = page_html(
        "Текущая рабочая модель — v0.27 — Лаборатория — Plefir Theory",
        cm_desc,
        cm_url,
        cm_h1,
        "Лаборатория Plefir Theory · рабочие материалы",
        cm_meta,
        "Рабочие материалы (рабочая гипотеза). Статус «принято в рабочую версию» означает включённость в текущую сборку, а не доказанность.",
        cm_body,
        lab_ld("Текущая рабочая модель — v0.27", cm_url, cm_desc),
        active="tekushchaya-model.html",
    )
    (out / "tekushchaya-model.html").write_text(cm_html, encoding="utf-8")

    reg_h1, reg_lines = read_doc("_research/registry.md")
    reg_body = md_to_html(reg_lines) + "\n\n" + related_block()
    reg_url = BASE + "/ru/laboratoriya/reestr.html"
    reg_desc = f"Реестр записей Plefir Theory: {len(reg_ids)} записей P/H/Q/D — понятия, гипотезы, вопросы и решения со статусами и ссылками. Рабочие материалы."
    reg_meta = [
        '<strong>Статус:</strong> рабочие материалы (рабочая гипотеза) · <strong>Версия:</strong> снимок · <strong>Дата:</strong> 22.12.2026',
        f'<strong>Раздел:</strong> Лаборатория · <strong>Реестр записей:</strong> {len(reg_ids)} (P — {reg_counts["P"]}, H — {reg_counts["H"]}, Q — {reg_counts["Q"]}, D — {reg_counts["D"]})',
        '<strong>Кратко:</strong> единый реестр понятий, гипотез, вопросов и решений со статусами и ссылками на документы.',
    ]
    reg_html = page_html(
        "Реестр записей — Лаборатория — Plefir Theory",
        reg_desc,
        reg_url,
        reg_h1,
        "Лаборатория Plefir Theory · рабочие материалы",
        reg_meta,
        "Рабочие материалы. Реестр фиксирует статусы записей; он не является публикуемым каноном и не заменяет научную статью.",
        reg_body,
        lab_ld("Реестр записей — Лаборатория", reg_url, reg_desc, "CollectionPage"),
        active="reestr.html",
    )
    (out / "reestr.html").write_text(reg_html, encoding="utf-8")

    q_h1, q_lines = read_doc("_research/questions.md")
    q_body = md_to_html(q_lines) + "\n\n" + related_block()
    q_url = BASE + "/ru/laboratoriya/voprosy.html"
    q_desc = f"Открытые вопросы Plefir Theory: {len(q_ids)} вопросов по ядру парадигмы, согласованию корпуса и эмпирическим проверкам. Рабочие материалы."
    q_meta = [
        '<strong>Статус:</strong> рабочие материалы (рабочая гипотеза) · <strong>Версия:</strong> снимок · <strong>Дата:</strong> 22.12.2026',
        f'<strong>Раздел:</strong> Лаборатория · <strong>Вопросов в таблицах:</strong> {len(q_ids)}',
        '<strong>Кратко:</strong> открытые и отложенные вопросы исследования: что зависит от ответа, возможные подходы и связанные записи.',
    ]
    q_html = page_html(
        "Открытые вопросы — Лаборатория — Plefir Theory",
        q_desc,
        q_url,
        q_h1,
        "Лаборатория Plefir Theory · рабочие материалы",
        q_meta,
        "Рабочие материалы. Вопросы фиксируют открытые места исследования и не являются окончательными выводами.",
        q_body,
        lab_ld("Открытые вопросы — Лаборатория", q_url, q_desc, "CollectionPage"),
        active="voprosy.html",
    )
    (out / "voprosy.html").write_text(q_html, encoding="utf-8")
    print("lab pages written:", len(list(out.glob("*.html"))), "reg ids:", len(reg_ids), "q ids:", len(q_ids), reg_counts)


def linkify_ids(source, prefix):
    skip_tags = {"a", "script", "style", "code", "pre", "title"}
    tokens = re.split(r"(<[^>]+>)", source)
    stack = []
    out = []
    def repl(match):
        rid = match.group(1)
        target = "voprosy.html" if rid.startswith("Q-") else "reestr.html"
        return f'<a href="{prefix}{target}#{rid}">{rid}</a>'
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


def update_ru_site():
    lab_index = ROOT / "ru" / "laboratoriya" / "index.html"
    menu_updated = 0
    for p in sorted((ROOT / "ru").rglob("*.html")):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith("ru/laboratoriya/"):
            continue
        s = p.read_text(encoding="utf-8")
        if 'class="site-menu"' not in s:
            continue
        target = os.path.relpath(lab_index, p.parent).replace("\\", "/")
        if ">Лаборатория<" in s:
            continue
        m = re.search(r'(<nav class="site-menu"[^>]*>)([\s\S]*?)(</nav>)', s)
        if not m:
            continue
        block = m.group(2)
        bm = re.search(r'([ \t]*)<a href="[^"]+">Библиотека</a>', block)
        if not bm:
            continue
        new_block = block[:bm.end()] + f'\n{bm.group(1)}<a href="{target}">Лаборатория</a>' + block[bm.end():]
        s = s[:m.start()] + m.group(1) + new_block + m.group(3) + s[m.end():]
        p.write_text(s, encoding="utf-8")
        menu_updated += 1
    print("RU menu links added:", menu_updated)

    print("RU home laboratory link is in the research-materials block")

    lib_idx = ROOT / "ru" / "biblioteka" / "index.html"
    s = lib_idx.read_text(encoding="utf-8")
    if 'href="../laboratoriya/index.html"' not in s:
        needle = '            <li><a href="../index.html">На главную</a></li>'
        if needle in s:
            s = s.replace(needle, needle + '\n            <li><a href="../laboratoriya/index.html">Лаборатория: модель, реестр и вопросы</a></li>', 1)
            lib_idx.write_text(s, encoding="utf-8")
            print("library index lab link added")

    art = ROOT / "ru" / "vozniknovenie-vselennoy-i-evolyuciya-zvezd.html"
    s = art.read_text(encoding="utf-8")
    if 'href="laboratoriya/index.html"' not in s:
        needle = '            <li><a href="index.html">Все карточки библиотеки и хронология работы</a></li>'
        # not in article; just append related lab link before closing ul of related block
        m = re.search(r'(<section class="related-links" id="related">[\s\S]*?)          </ul>', s)
        if m:
            # insert as last li before </ul>
            s = s[:m.end(1)] + '            <li><a href="laboratoriya/index.html">Лаборатория: текущая модель, реестр и вопросы</a></li>\n          </ul>' + s[m.end():]
            art.write_text(s, encoding="utf-8")
            print("scientific article lab link added")

    cards = sorted((ROOT / "ru" / "biblioteka").glob("lj-*.html"))
    card_links = 0
    for p in cards:
        s = p.read_text(encoding="utf-8")
        ns = linkify_ids(s, "../laboratoriya/")
        if ns != s:
            p.write_text(ns, encoding="utf-8")
            card_links += 1
    print("RU cards with newly linked IDs:", card_links)
    s = art.read_text(encoding="utf-8")
    ns = linkify_ids(s, "laboratoriya/")
    if ns != s:
        art.write_text(ns, encoding="utf-8")
        print("scientific article IDs linked")

    sm_path = ROOT / "sitemap.xml"
    sm = sm_path.read_text(encoding="utf-8")
    if "ru/laboratoriya/" in sm:
        print("sitemap already contains laboratory URLs")
        return
    if sm.count("<loc>") != 245:
        raise ValueError(f"unexpected sitemap count {sm.count('<loc>')}")
    labs = [
        "https://piarbook.ru/ru/laboratoriya/",
        "https://piarbook.ru/ru/laboratoriya/tekushchaya-model.html",
        "https://piarbook.ru/ru/laboratoriya/reestr.html",
        "https://piarbook.ru/ru/laboratoriya/voprosy.html",
    ]
    blocks = "".join(f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>2026-12-21</lastmod>\n  </url>\n' for loc in labs)
    sm = sm.replace("</urlset>", blocks + "</urlset>", 1)
    sm_path.write_text(sm, encoding="utf-8")
    print("sitemap updated; loc count:", sm.count("<loc>"))


if __name__ == "__main__":
    build_lab_pages()
    update_ru_site()


