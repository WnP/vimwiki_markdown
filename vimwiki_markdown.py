#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

import markdown

from html.parser import HTMLParser
from urllib.parse import urlparse

default_template = """<!DOCTYPE html>
<html>
    <head>
        <meta charset="UTF-8" />
        <meta name="date" content="%date%" scheme="YYYY-MM-DD">
        <meta name="viewport" content="width=device-width" />
        <title>%title%</title>
        <link rel="stylesheet" href="%root_path%style.css" type="text/css"
         media="screen" title="no title" charset="utf-8">
        <link rel="stylesheet" href="%root_path%pygmentize.css" type="text/css"
         media="screen" title="no title" charset="utf-8">
    </head>
    <body>

%content%

    </body>
</html>
"""
default_extension = ["fenced_code", "tables", "codehilite", "toc"]

vim = shutil.which("vim") and "vim" or (shutil.which("nvim") and "nvim")

if vim:
    # Retrieve auto index vimwiki option
    with subprocess.Popen(
        [vim, "-c", "echo g:vimwiki_dir_link", "-c", ":q", "--headless"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        auto_index = proc.stderr.read() == b"index"
else:
    auto_index = False


class LinkInlineProcessor(markdown.inlinepatterns.LinkInlineProcessor):
    """Fix wiki links"""

    def getLink(self, *args, **kwargs):
        href, title, index, handled = super().getLink(*args, **kwargs)
        url = urlparse(href)
        if not url.scheme.startswith("http") and not url.path.endswith(".html"):
            if auto_index and href.endswith("/"):
                href += "index.html"
            elif not href.endswith("/") and not url.fragment:
                href += ".html"
        return href, title, index, handled


def get(l, index, default):
    return l[index] if index < len(l) else default


def convert_task_lists(html):
    """Convert GitHub-style task list markers to unicode symbols in HTML list items."""
    # Pattern for checked items: <li> followed by optional whitespace,
    # [x] or [X], followed by optional whitespace
    html = re.sub(r'(<li>)\s*\[(x|X)\]\s*', r'\1☑ ', html)
    # Pattern for unchecked items: <li> followed by optional whitespace,
    # [ ] followed by optional whitespace
    html = re.sub(r'(<li>)\s*\[ \]\s*', r'\1☐ ', html)
    return html


QUOTE_SKIP_TAGS = {"code", "kbd", "pre", "samp", "script", "style"}


def _shorten(text, width=80):
    return re.sub(r"\s+", " ", text).strip()[:width]


def _looks_like_quote_pair(text, opening, closing):
    if closing <= opening + 1:
        return False
    if text[opening + 1].isspace() or text[closing - 1].isspace():
        return False
    if opening > 0 and text[opening - 1].isdigit():
        return False
    if text[closing - 1].isdigit():
        return False
    return True


def convert_straight_quote_pairs(text):
    """Convert balanced straight double quotes in a text node."""
    quote_count = text.count('"')
    if quote_count == 0:
        return text, []
    if quote_count % 2:
        return text, [
            'odd number of straight double quotes near "{}"'.format(
                _shorten(text)
            )
        ]

    positions = [i for i, char in enumerate(text) if char == '"']
    for opening, closing in zip(positions[::2], positions[1::2]):
        if not _looks_like_quote_pair(text, opening, closing):
            return text, [
                'suspicious straight double quotes near "{}"'.format(
                    _shorten(text)
                )
            ]

    chars = list(text)
    for opening, closing in zip(positions[::2], positions[1::2]):
        chars[opening] = "“"
        chars[closing] = "”"
    return "".join(chars), []


class StraightQuoteHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []
        self.skip_tags = []
        self.warnings = []

    def handle_starttag(self, tag, attrs):
        self.parts.append(self.get_starttag_text())
        if tag.lower() in QUOTE_SKIP_TAGS:
            self.skip_tags.append(tag.lower())

    def handle_startendtag(self, tag, attrs):
        self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        self.parts.append("</{}>".format(tag))
        tag = tag.lower()
        if tag in QUOTE_SKIP_TAGS:
            for index in range(len(self.skip_tags) - 1, -1, -1):
                if self.skip_tags[index] == tag:
                    del self.skip_tags[index]
                    break

    def handle_data(self, data):
        if self.skip_tags:
            self.parts.append(data)
            return
        data, warnings = convert_straight_quote_pairs(data)
        self.parts.append(data)
        self.warnings.extend(warnings)

    def handle_entityref(self, name):
        self.parts.append("&{};".format(name))

    def handle_charref(self, name):
        self.parts.append("&#{};".format(name))

    def handle_comment(self, data):
        self.parts.append("<!--{}-->".format(data))

    def handle_decl(self, decl):
        self.parts.append("<!{}>".format(decl))

    def handle_pi(self, data):
        self.parts.append("<?{}>".format(data))


def convert_straight_quotes_in_html(html):
    parser = StraightQuoteHTMLParser()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts), parser.warnings


def main():

    FORCE = sys.argv[1]  # noqa - not supported
    SYNTAX = sys.argv[2]
    EXTENSION = sys.argv[3]  # noqa - not supported
    OUTPUT_DIR = sys.argv[4]
    INPUT_FILE = sys.argv[5]
    CSS_FILE = sys.argv[6]  # noqa - not supported
    TEMPLATE_PATH = get(sys.argv, 7, os.getenv("VIMWIKI_TEMPLATE_PATH", ""))
    TEMPLATE_DEFAULT = get(
        sys.argv, 8, os.getenv("VIMWIKI_TEMPLATE_DEFAULT", "")
    )
    TEMPLATE_EXT = get(sys.argv, 9, os.getenv("VIMWIKI_TEMPLATE_EXT", ""))
    ROOT_PATH = get(sys.argv, 10, os.getenv("VIMWIKI_ROOT_PATH", os.getcwd()))

    # Only markdown is supported
    if SYNTAX != "markdown":
        sys.stderr.write("Unsupported syntax: " + SYNTAX)
        sys.exit(1)

    # Asign template
    template = default_template
    template_file = (
        os.path.join(TEMPLATE_PATH, TEMPLATE_DEFAULT) + TEMPLATE_EXT
    )
    if os.path.isfile(template_file):
        with open(template_file, "rb") as f:
            template = f.read().decode()

    # Get output filename
    filename, _ = os.path.splitext(os.path.basename(INPUT_FILE))
    output_file = os.path.join(OUTPUT_DIR, filename + ".html")

    # parse extension into dict
    extensions_env = os.getenv(
        "VIMWIKI_MARKDOWN_EXTENSIONS",
        "{}",
    )
    try:
        extensions = json.loads(extensions_env)
    except json.decoder.JSONDecodeError:
        # backward compatible
        extensions = extensions_env.split(",")

    if isinstance(extensions, list):
        extensions = {e: {} for e in extensions}

    extension_names = default_extension + list(extensions.keys())
    # Setup markdown parser
    md = markdown.Markdown(
        extensions=extension_names,
        extension_configs=extensions,
    )
    md.inlinePatterns.deregister("link")
    md.inlinePatterns.register(
        LinkInlineProcessor(markdown.inlinepatterns.LINK_RE, md), "link", 160
    )

    with open(INPUT_FILE, "rb") as f:
        content = ""
        placeholders = {}

        # Retrieve vimwiki placeholders
        for line in f:
            line = line.decode()[:-1]
            if line.startswith("%nohtml"):
                sys.exit(0)
            elif line.startswith("%title"):
                placeholders["%title%"] = line[7:]
            elif line.startswith("%date"):
                placeholders["%date%"] = line[6:]
            elif line.startswith("%template"):
                placeholders["template"] = line[10:]
            else:
                content += line + "\n"

        # Set default values
        if "%title%" not in placeholders:
            placeholders["%title%"] = filename
        if "%date%" not in placeholders:
            placeholders["%date%"] = datetime.datetime.today().strftime(
                "%Y-%m-%d"
            )
        if "template" in placeholders:
            t = placeholders.pop("template")
            template_file = os.path.join(TEMPLATE_PATH, t) + TEMPLATE_EXT
            if os.path.isfile(template_file):
                with open(template_file, "rb") as f:
                    template = f.read().decode()

        # Parse template
        for placeholder, value in placeholders.items():
            template = template.replace(placeholder, value)
        # use blank insted of os.getcwd() because - mean in root directory that contain css
        template = template.replace(
            "%root_path%", ROOT_PATH if ROOT_PATH != "-" else ""
        )

        # Parse content
        content = md.convert(content)
        content, quote_warnings = convert_straight_quotes_in_html(content)
        for warning in quote_warnings:
            sys.stderr.write(
                "vimwiki_markdown: smart quote skipped: {}\n".format(warning)
            )

        # Convert task list markers to unicode symbols
        content = convert_task_lists(content)

        # Merge template
        template = template.replace("%content%", content)

    with open(output_file, "wb") as o:
        o.write(template.encode())


if __name__ == "__main__":
    main()
