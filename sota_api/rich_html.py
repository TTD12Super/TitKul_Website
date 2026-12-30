"""CKEditor 4 (old PHP Sota) compatible Rich HTML decoder & normalizer.

Old PHP Sota used CKEditor 4.13 (`ENTER_P`, `allowedContent = true`, `entities = false`)
and stored `$data[$col] = htmlspecialchars($value)` in MariaDB, decoding on edit with
`htmlspecialchars_decode()`.

This module provides:
1. `decode_legacy_entity_html(value)`: losslessly decodes legacy PHP `htmlspecialchars()`
   rows (which contain `&lt;p&gt;...` and zero real `<tag>` tokens) without double-decoding
   raw HTML rows that contain literal `&lt;...&gt;` inside text nodes.
2. `plain_text_to_cke_html(text)`: matches `CKEDITOR.tools.transformPlainTextToHtml` in
   `ENTER_P` mode — blank lines split `<p>...</p>` blocks; single newlines become `<br>`.
3. `normalize_cke_html(value)`: normalizes plain text, browser `contentEditable` output
   (`Text<div>Line 2</div><div><br></div>`), and pasted HTML (`<article>`, `<h1>`, `<div>`,
   `<ul>`, Zalo `data-href` links, etc.) into clean CKEditor-style `<p>` / semantic HTML,
   stripping dangerous scripts/handlers.
"""
from __future__ import annotations

import html
from html.parser import HTMLParser
import re
import urllib.parse
from dataclasses import dataclass, field


_REAL_TAG_RE = re.compile(r"<[a-zA-Z!/]")
_ANY_TAG_RE = re.compile(r"</?[a-zA-Z][a-zA-Z0-9-]*\b[^>]*>")
_ENCODED_TAG_RE = re.compile(
    r"&(?:lt|#0*60|#x0*3c);\s*/?\s*"
    r"(?:p|div|article|section|header|footer|aside|h[1-6]|ul|ol|li|br|hr|"
    r"strong|b|em|i|u|s|span|a|img|blockquote|figure|figcaption|"
    r"table|thead|tbody|tfoot|tr|th|td|sub|sup|mark|small|pre|code)\b",
    re.IGNORECASE,
)
_PHP_ENTITY_RE = re.compile(
    r"&(lt|gt|quot|apos|#0*39|#x0*27|#0*34|#x0*22|#0*60|#x0*3c|#0*62|#x0*3e|amp);",
    re.IGNORECASE,
)

_PHP_ENTITY_MAP = {
    "lt": "<",
    "#60": "<",
    "#x3c": "<",
    "gt": ">",
    "#62": ">",
    "#x3e": ">",
    "quot": '"',
    "#34": '"',
    "#x22": '"',
    "apos": "'",
    "#39": "'",
    "#x27": "'",
    "amp": "&",
}

VOID_TAGS = frozenset({"br", "hr", "img"})

DROPPED_CONTENT_TAGS = frozenset(
    {"script", "style", "object", "embed", "form", "iframe", "svg", "math", "template", "head", "title"}
)
DROPPED_VOID_TAGS = frozenset({"meta", "link", "base", "input", "button", "select", "textarea"})

ALLOWED_TAGS = frozenset(
    {
        "article",
        "section",
        "header",
        "footer",
        "aside",
        "figure",
        "figcaption",
        "blockquote",
        "div",
        "p",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "ul",
        "ol",
        "li",
        "table",
        "thead",
        "tbody",
        "tfoot",
        "tr",
        "th",
        "td",
        "pre",
        "hr",
        "br",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "s",
        "sub",
        "sup",
        "mark",
        "small",
        "code",
        "span",
        "a",
        "img",
    }
)

BLOCK_TAGS = frozenset(
    {
        "article",
        "section",
        "header",
        "footer",
        "aside",
        "figure",
        "figcaption",
        "blockquote",
        "div",
        "p",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "ul",
        "ol",
        "li",
        "table",
        "thead",
        "tbody",
        "tfoot",
        "tr",
        "th",
        "td",
        "pre",
        "hr",
    }
)

CONTAINER_WRAP_INLINE_TAGS = frozenset(
    {"article", "section", "header", "footer", "aside", "blockquote"}
)

DIV_KEEP_ATTRS = frozenset({"class", "id", "align", "style", "role"})


def _replace_php_entity(match: re.Match[str]) -> str:
    raw_key = match.group(1).lower()
    if raw_key.startswith("#x"):
        norm = "#x" + (raw_key[2:].lstrip("0") or "0")
    elif raw_key.startswith("#"):
        norm = "#" + (raw_key[1:].lstrip("0") or "0")
    else:
        norm = raw_key
    return _PHP_ENTITY_MAP.get(norm, match.group(0))


def decode_legacy_entity_html(value: str | None) -> str:
    """Decode PHP `htmlspecialchars()` HTML once when no real `<tag>` is present."""
    if not value:
        return ""
    if not _REAL_TAG_RE.search(value) and _ENCODED_TAG_RE.search(value):
        return _PHP_ENTITY_RE.sub(_replace_php_entity, value)
    return value


def plain_text_to_cke_html(text: str | None) -> str:
    """Convert plain text to CKEditor `ENTER_P` HTML (`\\n\\n` -> `</p><p>`, `\\n` -> `<br>`)."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not cleaned.strip():
        return ""
    raw_paragraphs = re.split(r"\n[ \t]*\n+", cleaned)
    paragraphs: list[str] = []
    for para in raw_paragraphs:
        lines = para.split("\n")
        escaped_lines = [html.escape(line, quote=False) for line in lines]
        inner = "<br>".join(escaped_lines).strip()
        if inner:
            paragraphs.append(f"<p>{inner}</p>")
    return "\n\n".join(paragraphs)


def _is_safe_url(raw: str, *, for_image: bool = False) -> str | None:
    url = raw.strip()
    if not url or url.startswith("//") or any(ord(ch) < 32 for ch in url):
        return None
    parsed = urllib.parse.urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme in {"http", "https"} and parsed.hostname and parsed.username is None and parsed.password is None:
        return url
    if not for_image and scheme in {"mailto", "tel"} and not parsed.hostname:
        return url
    if not scheme:
        if url.startswith("/") or (not for_image and url.startswith("#")):
            return url
        clean_rel = re.sub(r"^\./", "", url)
        return f"/{clean_rel}" if for_image else clean_rel
    return None


_SAFE_STYLE_PROP_RE = re.compile(
    r"^(text-align|font-weight|font-style|text-decoration|color|background-color)\s*:\s*([#a-zA-Z0-9(),.\s%-]{1,48})$",
    re.IGNORECASE,
)


def _sanitize_attrs(tag: str, attrs: list[tuple[str, str | None]]) -> list[tuple[str, str]]:
    attr_map: dict[str, str] = {}
    raw_lookup = {k.lower(): (v or "") for k, v in attrs if k}
    for name, raw_val in attrs:
        if not name:
            continue
        lname = name.lower()
        if lname.startswith("on"):
            continue
        val = (raw_val or "").strip()
        if lname in {"class", "title", "alt", "id"} and re.fullmatch(r"[\w\s.,:;!?()/\-\u00C0-\u1EF9]{0,200}", val):
            if val or lname == "alt":
                attr_map[lname] = val
        elif lname in {"width", "height", "colspan", "rowspan"} and re.fullmatch(r"\d{1,4}", val):
            attr_map[lname] = val
        elif lname == "align" and val.lower() in {"left", "center", "right", "justify"}:
            attr_map["align"] = val.lower()
        elif lname == "style" and val:
            kept_styles: list[str] = []
            for decl in val.split(";"):
                decl = decl.strip()
                if decl and _SAFE_STYLE_PROP_RE.match(decl):
                    kept_styles.append(decl)
            if kept_styles:
                attr_map["style"] = "; ".join(kept_styles)
        elif lname == "target" and tag == "a" and val == "_blank":
            attr_map["target"] = "_blank"

    if tag == "a":
        candidate_href = raw_lookup.get("href", "").strip()
        safe_href = _is_safe_url(candidate_href, for_image=False) if candidate_href else None
        if not safe_href and raw_lookup.get("data-href"):
            safe_href = _is_safe_url(raw_lookup["data-href"], for_image=False)
        if safe_href:
            attr_map["href"] = safe_href
        if attr_map.get("target") == "_blank":
            attr_map["rel"] = "noopener noreferrer"

    if tag == "img":
        candidate_src = raw_lookup.get("src", "").strip() or raw_lookup.get("data-src", "").strip()
        safe_src = _is_safe_url(candidate_src, for_image=True) if candidate_src else None
        if safe_src:
            attr_map["src"] = safe_src

    ordered_keys = ["href", "src", "alt", "title", "class", "id", "align", "style", "width", "height", "colspan", "rowspan", "target", "rel"]
    return [(k, attr_map[k]) for k in ordered_keys if k in attr_map]


@dataclass
class _Node:
    kind: str  # "root" | "element" | "text"
    tag: str = ""
    attrs: list[tuple[str, str]] = field(default_factory=list)
    text: str = ""
    children: list["_Node"] = field(default_factory=list)


class _RichTreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.root = _Node(kind="root")
        self.stack: list[_Node] = [self.root]
        self.dropped_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ltag = tag.lower()
        if self.dropped_depth:
            if ltag in DROPPED_CONTENT_TAGS:
                self.dropped_depth += 1
            return
        if ltag in DROPPED_CONTENT_TAGS:
            self.dropped_depth = 1
            return
        if ltag in DROPPED_VOID_TAGS or ltag not in ALLOWED_TAGS:
            return
        clean_attrs = _sanitize_attrs(ltag, attrs)
        if ltag == "img" and not any(k == "src" for k, _ in clean_attrs):
            return
        node = _Node(kind="element", tag=ltag, attrs=clean_attrs)
        self.stack[-1].children.append(node)
        if ltag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ltag = tag.lower()
        self.handle_starttag(ltag, attrs)
        if len(self.stack) > 1 and self.stack[-1].tag == ltag:
            self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        ltag = tag.lower()
        if self.dropped_depth:
            if ltag in DROPPED_CONTENT_TAGS:
                self.dropped_depth -= 1
            return
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == ltag:
                del self.stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if not self.dropped_depth and data:
            self.stack[-1].children.append(_Node(kind="text", text=html.escape(data, quote=False)))

    def handle_entityref(self, name: str) -> None:
        if not self.dropped_depth:
            self.stack[-1].children.append(_Node(kind="text", text=f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if not self.dropped_depth:
            self.stack[-1].children.append(_Node(kind="text", text=f"&#{name};"))


def _has_block_descendant(node: _Node) -> bool:
    for child in node.children:
        if child.kind == "element" and (child.tag in BLOCK_TAGS or _has_block_descendant(child)):
            return True
    return False


def _is_whitespace_only_text(node: _Node) -> bool:
    return node.kind == "text" and not node.text.strip()


def _is_empty_paragraph_children(children: list[_Node]) -> bool:
    """True when a <p>/<div> contains only whitespace or a single trailing <br>."""
    meaningful: list[_Node] = []
    for ch in children:
        if ch.kind == "text":
            stripped = ch.text.replace("&nbsp;", "").replace("&#160;", "").replace("\u00a0", "").strip()
            if stripped:
                return False
            if ch.text.strip() or "&nbsp;" in ch.text or "\u00a0" in ch.text:
                meaningful.append(ch)
        elif ch.kind == "element":
            if ch.tag == "br":
                meaningful.append(ch)
            elif ch.tag == "img":
                return False
            else:
                if not _is_empty_paragraph_children(ch.children):
                    return False
    return True


def _is_truly_blank_paragraph(node: _Node) -> bool:
    if node.kind != "element" or node.tag != "p":
        return False
    for ch in node.children:
        if ch.kind == "text":
            stripped = ch.text.replace("&nbsp;", "").replace("&#160;", "").replace("\u00a0", "").strip()
            if stripped:
                return False
        elif ch.kind == "element":
            if ch.tag != "br" and not _is_empty_paragraph_children(ch.children):
                return False
    return True


def _wrap_inline_runs(children: list[_Node]) -> list[_Node]:
    result: list[_Node] = []
    inline_buf: list[_Node] = []

    def flush_buf() -> None:
        nonlocal inline_buf
        if not inline_buf:
            return
        # Trim pure formatting newlines at the outer edges of the run
        while inline_buf and _is_whitespace_only_text(inline_buf[0]) and "\n" in inline_buf[0].text:
            inline_buf.pop(0)
        while inline_buf and _is_whitespace_only_text(inline_buf[-1]) and "\n" in inline_buf[-1].text:
            inline_buf.pop()
        if not inline_buf:
            return
        if all(_is_whitespace_only_text(n) for n in inline_buf):
            inline_buf = []
            return
        if all(n.kind == "element" and n.tag == "br" or _is_whitespace_only_text(n) for n in inline_buf):
            result.append(_Node(kind="element", tag="p", children=[_Node(kind="text", text="&nbsp;")]))
        else:
            # Remove single trailing <br> browser artefact inside paragraph
            if len(inline_buf) > 1 and inline_buf[-1].kind == "element" and inline_buf[-1].tag == "br":
                inline_buf.pop()
            result.append(_Node(kind="element", tag="p", children=list(inline_buf)))
        inline_buf = []

    for child in children:
        if child.kind == "element" and child.tag in BLOCK_TAGS:
            flush_buf()
            result.append(child)
        else:
            inline_buf.append(child)
    flush_buf()
    return result


def _normalize_node(node: _Node) -> None:
    for child in node.children:
        if child.kind == "element":
            _normalize_node(child)

    if node.kind == "element" and node.tag == "div":
        has_keep_attr = any(k in DIV_KEEP_ATTRS for k, _ in node.attrs)
        if not has_keep_attr and not _has_block_descendant(node):
            node.tag = "p"
            node.attrs = []

    if node.kind == "element" and node.tag == "p":
        if _is_empty_paragraph_children(node.children):
            node.children = [_Node(kind="text", text="&nbsp;")]
        elif len(node.children) > 1 and node.children[-1].kind == "element" and node.children[-1].tag == "br":
            node.children.pop()

    should_wrap = (
        node.kind == "root"
        or (node.kind == "element" and node.tag in CONTAINER_WRAP_INLINE_TAGS)
        or (node.kind == "element" and node.tag == "div" and _has_block_descendant(node))
    )
    if should_wrap:
        node.children = _wrap_inline_runs(node.children)


def _has_meaningful_document_content(root: _Node) -> bool:
    for ch in root.children:
        if ch.kind == "text":
            stripped = ch.text.replace("&nbsp;", "").replace("&#160;", "").replace("\u00a0", "").strip()
            if stripped:
                return True
        elif ch.kind == "element":
            if ch.tag in {"img", "hr", "table"}:
                return True
            if _has_meaningful_document_content(ch):
                return True
    return False


_NEWLINE_CHILDREN_PARENTS = frozenset(
    {"article", "section", "header", "footer", "aside", "blockquote", "div", "ul", "ol", "table", "thead", "tbody", "tfoot", "tr", "figure"}
)
_DOUBLE_NEWLINE_PARENTS = frozenset({"article", "section", "blockquote"})


def _serialize_node(node: _Node) -> str:
    if node.kind == "text":
        return node.text
    if node.kind == "root":
        parts = [_serialize_node(ch) for ch in node.children if not _is_whitespace_only_text(ch)]
        return "\n\n".join(p for p in parts if p)

    attr_str = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in node.attrs)
    if node.tag in VOID_TAGS:
        return f"<{node.tag}{attr_str}>"

    if node.tag in _NEWLINE_CHILDREN_PARENTS and any(c.kind == "element" and c.tag in BLOCK_TAGS for c in node.children):
        inner_parts = [_serialize_node(ch) for ch in node.children if not _is_whitespace_only_text(ch)]
        sep = "\n\n" if node.tag in _DOUBLE_NEWLINE_PARENTS else "\n"
        inner = sep.join(p for p in inner_parts if p)
        return f"<{node.tag}{attr_str}>\n{inner}\n</{node.tag}>" if inner else f"<{node.tag}{attr_str}></{node.tag}>"

    inner = "".join(_serialize_node(ch) for ch in node.children)
    if node.tag in BLOCK_TAGS and node.tag != "pre":
        inner = re.sub(r"[ \t]*\n[ \t]*", " ", inner).strip()
    return f"<{node.tag}{attr_str}>{inner}</{node.tag}>"


def normalize_cke_html(value: str | None) -> str:
    """Normalize plain text or HTML into clean CKEditor 4 (`ENTER_P`) HTML."""
    decoded = decode_legacy_entity_html(value)
    if not decoded:
        return ""
    cleaned = decoded.replace("\r\n", "\n").replace("\r", "\n")
    # Strip HTML comments (including Word <!--[if gte mso 9]>...<![endif]-->)
    cleaned = re.sub(r"<!--[\s\S]*?-->", "", cleaned)
    if not cleaned.strip():
        return ""
    if not _ANY_TAG_RE.search(cleaned):
        return plain_text_to_cke_html(cleaned)

    builder = _RichTreeBuilder()
    builder.feed(cleaned)
    builder.close()
    _normalize_node(builder.root)

    # Drop leading/trailing blank spacer paragraphs left by contentEditable
    while builder.root.children and _is_truly_blank_paragraph(builder.root.children[-1]):
        builder.root.children.pop()
    while builder.root.children and _is_truly_blank_paragraph(builder.root.children[0]):
        builder.root.children.pop(0)

    if not _has_meaningful_document_content(builder.root):
        return ""
    return _serialize_node(builder.root)
