import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
IGNORED_DIRS = {".git", "_research", "__pycache__", "node_modules"}
RESOURCE_TAGS = {("img", "src"), ("script", "src"), ("source", "src"), ("iframe", "src"), ("video", "src"), ("audio", "src"), ("embed", "src")}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.html_lang = ""
        self.title_parts = []
        self._in_title = False
        self.metas = []
        self.links = []
        self.anchors = []
        self.resources = []
        self.ids = []
        self.names = set()
        self.h1_count = 0
        self.ldjson_blocks = []
        self._ld_buf = None
        self.has_charset = False

    def handle_starttag(self, tag, attrs):
        values = {key.lower(): (value if value is not None else "") for key, value in attrs}
        if tag == "html":
            self.html_lang = values.get("lang", "").strip()
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            self.metas.append(values)
            if "charset" in values:
                self.has_charset = True
        if "id" in values and values["id"].strip():
            self.ids.append(values["id"].strip())
        if "name" in values and tag == "a" and values["name"].strip():
            self.names.add(values["name"].strip())
        if tag == "h1":
            self.h1_count += 1
        if tag == "link":
            self.links.append(values)
            if values.get("href"):
                self.resources.append(("link", values["href"]))
        if tag in ("a", "area") and values.get("href"):
            self.anchors.append(values["href"])
            self.resources.append((tag, values["href"]))
        for resource_tag, attr in RESOURCE_TAGS:
            if tag == resource_tag and values.get(attr):
                self.resources.append((tag, values[attr]))
        if tag == "script" and values.get("type", "").split(";")[0].strip().lower() == "application/ld+json":
            self._ld_buf = []

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._ld_buf is not None:
            self.ldjson_blocks.append("".join(self._ld_buf))
            self._ld_buf = None

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)
        if self._ld_buf is not None:
            self._ld_buf.append(data)


@dataclass
class Page:
    rel: str
    path: Path
    raw: str
    parser: PageParser
    title: str = ""
    description: str = ""
    canonical: str = ""
    anchors: set = field(default_factory=set)
    alternates: list = field(default_factory=list)


def norm_space(value):
    return re.sub(r"\s+", " ", value or "").strip()


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def find_meta(metas, attr, value):
    expected = value.lower()
    matches = []
    for meta in metas:
        key = meta.get(attr, "").strip().lower()
        content = meta.get("content", "").strip()
        if key == expected:
            matches.append((meta, content))
    return matches


def is_service_page(raw):
    text = norm_space(re.sub(r"<[^>]+>", " ", raw)).lower()
    return text.startswith("google-site-verification") or text.startswith("verification:")


def read_base_url(cli_value):
    if cli_value:
        return cli_value.rstrip("/")
    cname = ROOT / "CNAME"
    if cname.exists():
        domain = norm_space(cname.read_text(encoding="utf-8").splitlines()[0] if cname.read_text(encoding="utf-8").strip() else "")
        if domain:
            return "https://" + domain
    return ""


def url_to_rel(url, base_url):
    parsed = urlsplit(url.strip())
    base = urlsplit(base_url)
    if parsed.scheme not in ("http", "https"):
        return None, "ожидается абсолютный URL"
    if parsed.netloc.lower() != base.netloc.lower():
        return None, f"чужой домен {parsed.netloc}"
    if parsed.query or parsed.fragment:
        return None, "query/fragment не допускаются"
    path = unquote(parsed.path)
    if not path.startswith("/"):
        return None, "путь должен начинаться с /"
    if path.endswith("/"):
        path += "index.html"
    rel = path.lstrip("/")
    if not rel:
        rel = "index.html"
    return rel, None


def expected_url(rel, base_url):
    if rel == "index.html":
        path = "/"
    elif rel.endswith("/index.html"):
        path = "/" + rel[:-len("index.html")]
    else:
        path = "/" + rel
    return base_url + path


def flatten_ld(data):
    if isinstance(data, list):
        result = []
        for item in data:
            result.extend(flatten_ld(item))
        return result
    if isinstance(data, dict):
        if "@graph" in data and isinstance(data["@graph"], list):
            return data["@graph"]
        return [data]
    return []


def has_context(data):
    if isinstance(data, list):
        return bool(data) and all(has_context(item) for item in data)
    if isinstance(data, dict):
        return "@context" in data
    return False


def collect_pages(errors):
    pages = {}
    skipped = []
    for path in sorted(ROOT.rglob("*.html")):
        rel_parts = path.relative_to(ROOT).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue
        rel = path.relative_to(ROOT).as_posix()
        try:
            raw = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{rel}: файл не в UTF-8 ({exc})")
            continue
        if is_service_page(raw):
            skipped.append(rel)
            continue
        parser = PageParser()
        try:
            parser.feed(raw)
            parser.close()
        except Exception as exc:
            errors.append(f"{rel}: ошибка разбора HTML ({exc})")
            continue
        title = norm_space(" ".join(parser.title_parts))
        desc_matches = find_meta(parser.metas, "name", "description")
        description = desc_matches[0][1] if desc_matches else ""
        page = Page(rel=rel, path=path, raw=raw, parser=parser, title=title, description=description)
        page.anchors = set(parser.ids) | set(parser.names)
        pages[rel] = page
    return pages, skipped


def check_reference(url, page, pages, base_url, errors):
    url = url.strip()
    if not url:
        return 0
    if url.startswith("#"):
        fragment = unquote(url[1:])
        if fragment and fragment.lower() != "top":
            target = pages.get(page.rel)
            if target and fragment not in target.anchors:
                errors.append(f"{page.rel}: якорь #{fragment} не найден")
            return 1
        return 0
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme and scheme not in ("http", "https"):
        return 0
    if url.startswith("//"):
        return 0
    base_host = urlsplit(base_url).netloc.lower()
    if scheme:
        if parsed.netloc.lower() != base_host:
            return 0
        raw_path = unquote(parsed.path) or "/"
    else:
        raw_path = unquote(parsed.path)
    if not raw_path:
        candidate = page.path
    elif raw_path.startswith("/"):
        candidate = ROOT / raw_path.lstrip("/")
    else:
        candidate = page.path.parent / raw_path
    try:
        root_resolved = ROOT.resolve()
        candidate = candidate.resolve()
        candidate.relative_to(root_resolved)
    except ValueError:
        errors.append(f"{page.rel}: локальная ссылка ведёт за пределы сайта: {url}")
        return 1
    if raw_path.endswith("/") or candidate.is_dir():
        candidate = candidate / "index.html"
    if not candidate.exists():
        errors.append(f"{page.rel}: файл не найден для ссылки {url}")
        return 1
    target_rel = candidate.relative_to(ROOT.resolve()).as_posix()
    fragment = unquote(parsed.fragment)
    if fragment and target_rel in pages and fragment.lower() != "top":
        if fragment not in pages[target_rel].anchors:
            errors.append(f"{page.rel}: якорь #{fragment} не найден в {target_rel}")
        return 1
    return 1


def check_site(base_url):
    errors = []
    pages, skipped = collect_pages(errors)
    if not pages:
        return errors + ["Не найдено ни одной страницы сайта."], {"pages": 0, "skipped": skipped}
    if not base_url:
        return errors + ["Не удалось определить базовый URL (нет CNAME или --base-url)."], {"pages": len(pages), "skipped": skipped}

    base_host = urlsplit(base_url).netloc.lower()
    title_seen = defaultdict(list)
    desc_seen = defaultdict(list)
    canonical_seen = defaultdict(list)
    ld_types = Counter()
    refs_checked = 0

    for page in pages.values():
        rel = page.rel
        p = page.parser
        if not p.html_lang:
            errors.append(f"{rel}: не указан lang у <html>")
        if not p.has_charset:
            errors.append(f"{rel}: нет <meta charset>")
        viewport = find_meta(p.metas, "name", "viewport")
        if not viewport or not viewport[0][1]:
            errors.append(f"{rel}: нет viewport")
        if p.h1_count != 1:
            errors.append(f"{rel}: должен быть ровно один <h1> (найдено {p.h1_count})")
        if not page.title:
            errors.append(f"{rel}: пустой <title>")
        else:
            title_seen[page.title.casefold()].append(rel)
        desc_matches = find_meta(p.metas, "name", "description")
        if len(desc_matches) != 1 or not desc_matches[0][1]:
            errors.append(f"{rel}: должен быть ровно один непустой meta description")
        if page.description:
            desc_seen[page.description.casefold()].append(rel)

        canon = [link for link in p.links if "canonical" in link.get("rel", "").lower().split()]
        if len(canon) != 1 or not canon[0].get("href"):
            errors.append(f"{rel}: должен быть ровно один canonical")
        else:
            page.canonical = canon[0]["href"].strip()
            canonical_seen[page.canonical].append(rel)
            expected = expected_url(rel, base_url)
            if page.canonical != expected:
                errors.append(f"{rel}: canonical {page.canonical} не совпадает с {expected}")
            if urlsplit(page.canonical).netloc.lower() != base_host:
                errors.append(f"{rel}: canonical ведёт на чужой домен")

        if not p.ldjson_blocks:
            errors.append(f"{rel}: нет JSON-LD")
        for index, block in enumerate(p.ldjson_blocks, 1):
            try:
                data = json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD #{index} не разбирается ({exc.msg})")
                continue
            if not has_context(data):
                errors.append(f"{rel}: JSON-LD #{index} без @context")
            objects = flatten_ld(data)
            if not objects:
                errors.append(f"{rel}: JSON-LD #{index} пуст")
            for obj in objects:
                if not isinstance(obj, dict) or not obj.get("@type"):
                    errors.append(f"{rel}: JSON-LD #{index} без @type")
                    continue
                types = obj["@type"] if isinstance(obj["@type"], list) else [obj["@type"]]
                for ld_type in types:
                    ld_types[str(ld_type)] += 1

        og = {}
        for meta in p.metas:
            prop = meta.get("property", "").strip().lower()
            if prop.startswith("og:"):
                og[prop] = meta.get("content", "").strip()
        for key in ("og:title", "og:description", "og:url", "og:type", "og:image", "og:site_name"):
            if not og.get(key):
                errors.append(f"{rel}: отсутствует {key}")
        if og.get("og:url") and page.canonical and og["og:url"] != page.canonical:
            errors.append(f"{rel}: og:url не совпадает с canonical")

        twitter = {}
        for meta in p.metas:
            name = meta.get("name", "").strip().lower()
            if name.startswith("twitter:"):
                twitter[name] = meta.get("content", "").strip()
        for key in ("twitter:card", "twitter:title", "twitter:description", "twitter:image"):
            if not twitter.get(key):
                errors.append(f"{rel}: отсутствует {key}")

        if not any("icon" in link.get("rel", "").lower().split() and link.get("href") for link in p.links):
            errors.append(f"{rel}: нет ссылки на favicon")

        duplicate_ids = [value for value, count in Counter(p.ids).items() if count > 1]
        if duplicate_ids:
            errors.append(f"{rel}: повторяются id: {', '.join(sorted(duplicate_ids))}")
        if p.ids.count("cookie-banner") != 1:
            errors.append(f"{rel}: должен быть ровно один баннер cookie (id=cookie-banner)")
        if len(re.findall(r"mc\.yandex\.ru/metrika/tag\.js", page.raw)) != 1:
            errors.append(f"{rel}: должен быть ровно один счётчик Яндекс.Метрики")

        alternates = []
        seen_langs = set()
        for link in p.links:
            rels = link.get("rel", "").lower().split()
            if "alternate" not in rels or "hreflang" not in link:
                continue
            lang = link.get("hreflang", "").strip().lower()
            href = link.get("href", "").strip()
            if not lang:
                errors.append(f"{rel}: alternate без hreflang")
                continue
            if lang in seen_langs:
                errors.append(f"{rel}: повторяется hreflang={lang}")
            seen_langs.add(lang)
            target_rel, problem = url_to_rel(href, base_url)
            if problem:
                errors.append(f"{rel}: hreflang={lang}: {problem}")
                continue
            if target_rel not in pages:
                errors.append(f"{rel}: hreflang={lang} ведёт на отсутствующую страницу {target_rel}")
                continue
            alternates.append((lang, target_rel))
        if "x-default" not in seen_langs:
            errors.append(f"{rel}: нет hreflang=x-default")
        page.alternates = alternates

        for tag, value in p.resources:
            refs_checked += check_reference(value, page, pages, base_url, errors)

    for title, rels in title_seen.items():
        if len(rels) > 1:
            errors.append(f"Дублируется title: {', '.join(rels)}")
    for desc, rels in desc_seen.items():
        if len(rels) > 1:
            errors.append(f"Дублируется description: {', '.join(rels)}")
    for canonical, rels in canonical_seen.items():
        if len(rels) > 1:
            errors.append(f"Дублируется canonical {canonical}: {', '.join(rels)}")

    for page in pages.values():
        target_rels = {target for _, target in page.alternates}
        for lang, target in page.alternates:
            if target == page.rel:
                continue
            back_targets = {back for _, back in pages[target].alternates}
            if page.rel not in back_targets:
                errors.append(f"{page.rel}: hreflang={lang} на {target} не имеет обратной ссылки")

    sitemap_locs = 0
    sitemap_path = ROOT / "sitemap.xml"
    if not sitemap_path.exists():
        errors.append("Нет файла sitemap.xml")
    else:
        try:
            tree = ET.parse(sitemap_path)
            root = tree.getroot()
        except ET.ParseError as exc:
            errors.append(f"sitemap.xml: ошибка XML ({exc})")
            root = None
        if root is not None:
            locs = []
            for child in list(root):
                if local_name(child.tag) != "url":
                    continue
                loc = None
                lastmod = ""
                for sub in list(child):
                    name = local_name(sub.tag)
                    if name == "loc":
                        loc = (sub.text or "").strip()
                    elif name == "lastmod":
                        lastmod = (sub.text or "").strip()
                if not loc:
                    errors.append("sitemap.xml: url без loc")
                    continue
                locs.append(loc)
                if lastmod:
                    try:
                        date.fromisoformat(lastmod)
                    except ValueError:
                        errors.append(f"sitemap.xml: некорректный lastmod {lastmod!r} у {loc}")
            sitemap_locs = len(locs)
            duplicate_locs = [loc for loc, count in Counter(locs).items() if count > 1]
            for loc in duplicate_locs:
                errors.append(f"sitemap.xml: дублируется URL {loc}")
            sitemap_page_rels = {}
            for loc in locs:
                target_rel, problem = url_to_rel(loc, base_url)
                if problem:
                    errors.append(f"sitemap.xml: {loc}: {problem}")
                    continue
                if target_rel not in pages:
                    errors.append(f"sitemap.xml: URL не соответствует странице сайта: {loc}")
                    continue
                sitemap_page_rels[target_rel] = loc
                if pages[target_rel].canonical != loc:
                    errors.append(f"sitemap.xml: URL не совпадает с canonical {target_rel}")
            for rel, page in pages.items():
                if rel not in sitemap_page_rels:
                    errors.append(f"sitemap.xml: отсутствует страница {rel}")

    cname = ROOT / "CNAME"
    if cname.exists():
        domain = cname.read_text(encoding="utf-8").strip()
        if domain and urlsplit(base_url).netloc.lower() != domain.lower():
            errors.append(f"CNAME={domain} не совпадает с базовым URL {base_host}")

    stats = {
        "pages": len(pages),
        "skipped": skipped,
        "refs": refs_checked,
        "sitemap": sitemap_locs,
        "ldjson": len(ld_types),
    }
    return errors, stats


def main():
    parser = argparse.ArgumentParser(description="Проверка технического состояния статического сайта Plefir Theory.")
    parser.add_argument("--base-url", help="базовый URL сайта (по умолчанию берётся из CNAME)")
    parser.add_argument("--quiet", action="store_true", help="краткий вывод: только итог и ошибки")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    base_url = read_base_url(args.base_url)
    errors, stats = check_site(base_url)
    if args.quiet:
        if errors:
            print(f"ОШИБКИ ({len(errors)}):")
            for error in errors:
                print(f"  - {error}")
            print(f"Сайт: ошибок — {len(errors)}.")
            return 1
        print(f"Сайт: OK ({stats.get('pages', 0)} страниц, {stats.get('refs', 0)} ссылок).")
        return 0
    print(f"Корень сайта: {ROOT}")
    print(f"Базовый URL: {base_url or 'не определён'}")
    print(f"Страниц: {stats.get('pages', 0)}; служебных HTML пропущено: {len(stats.get('skipped', []))}")
    if stats.get("pages"):
        print(f"Внутренние ссылки и ресурсы: проверено {stats.get('refs', 0)}")
        print(f"sitemap.xml: {stats.get('sitemap', 0)} URL")
        print(f"JSON-LD: типов {stats.get('ldjson', 0)}")
    if errors:
        print(f"ОШИБКИ ({len(errors)}):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("Ошибок не найдено.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
