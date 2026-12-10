"""Build the two offline HTML readers from the paired Markdown sources. Built with Pandoc 3.14."""

import json
import os
import subprocess
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
CHAPTERS = [
    ("model", "MODEL", "模型推导", "Model derivation"),
    ("physics", "PHYSICS-CHEMISTRY", "质谱的物理与化学", "Physics and chemistry"),
    ("trace", "TRACE", "基峰的两个来源", "Tracing the base peak"),
    ("caffeine", "CAFFEINE", "咖啡因逐峰复算", "Peak-by-peak comparison"),
    ("installation", "../README", "安装与使用", "Using the workbench"),
]


def pandoc(args, data):
    process = subprocess.run(["pandoc", *args], input=data, encoding="utf-8",
                             capture_output=True, check=True)
    if process.stderr.strip():
        raise RuntimeError(process.stderr)
    return process.stdout


def lookup_path(stem, language):
    return (HERE / (stem + (".en.md" if language == "en" else ".md"))).resolve()


def render(language):
    sources = {lookup_path(stem, lang): (key, lang) for key, stem, _, _ in CHAPTERS for lang in ("zh", "en")}
    navigation, articles, outline = [], [], []
    for key, stem, zh, en in CHAPTERS:
        source = lookup_path(stem, language)
        content = source.read_text(encoding="utf-8")
        # The reader has its own sticky language switch. The Markdown links serve GitHub.
        lines = [line for line in content.splitlines() if not ("中文" in line and "English" in line and ".md)" in line and len(line) < 170)]
        document = json.loads(pandoc(["--from=markdown-implicit_figures", "--to=json"], "\n".join(lines)))
        headings = []

        def prepare(node):
            if isinstance(node, list):
                for item in node:
                    prepare(item)
                return
            if not isinstance(node, dict):
                return
            kind, value = node.get("t"), node.get("c")
            if kind == "Header":
                level = value[0]
                anchor = key if not headings else f"{key}-s{len(headings)}"
                headings.append(level)
                value[1][0] = anchor
            if kind in ("Link", "Image"):
                target = urlsplit(value[2][0])
                if target.path and not target.scheme and not target.netloc:
                    path = (source.parent / unquote(target.path)).resolve()
                    if path in sources:
                        chapter, lang = sources[path]
                        prefix = "" if lang == language else f"guide.{lang}.html"
                        value[2][0] = f"{prefix}#{chapter}"
                    else:
                        relative = Path(os.path.relpath(path, HERE)).as_posix()
                        value[2][0] = relative + ("#" + target.fragment if target.fragment else "")
            prepare(value)

        prepare(document["blocks"])
        outline.append(headings)
        body = pandoc(["--from=json", "--to=html5", "--math-method=mathml",
                       "--syntax-highlighting=none", "--wrap=none"], json.dumps(document))
        articles.append(f'<article aria-labelledby="{key}">\n{body}</article>')
        navigation.append(f'<a href="#{key}">{escape(en if language == "en" else zh)}</a>')
    english = language == "en"
    title = "ICEBERG 2.0 · Model guide" if english else "ICEBERG 2.0 · 模型原理"
    other = "zh" if english else "en"
    other_title = "中文" if english else "English"
    nav_label = "Chapters" if english else "章节"
    page = f"""<!doctype html>
<html lang="{'en' if english else 'zh-CN'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<link rel="stylesheet" href="guide.css"><script defer src="guide.js"></script></head>
<body><header><a class="brand" href="#model">ICEBERG <small>2.0</small></a>
<strong>{'Model guide' if english else '模型原理'}</strong>
<a id="language" lang="{other}" hreflang="{other}" href="guide.{other}.html">{other_title}</a></header>
<div class="reader"><nav aria-label="{nav_label}"><b>{nav_label}</b>{''.join(navigation)}</nav>
<main>{''.join(articles)}</main></div></body></html>
"""
    return page, outline


if __name__ == "__main__":
    zh, zh_outline = render("zh")
    en, en_outline = render("en")
    if zh_outline != en_outline:
        raise ValueError("Heading levels must match across languages for section-aware navigation.")
    for lang, page in (("zh", zh), ("en", en)):
        (HERE / f"guide.{lang}.html").write_text(page, encoding="utf-8", newline="\n")
