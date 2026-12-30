/**
 * CKEditor 4 (old PHP Sota) compatible Rich HTML decoder & normalizer for Sota Admin.
 *
 * Ensures typing, pasting plain text, pasting HTML (from news sites, Word, Zalo, Facebook),
 * editing legacy entity-encoded rows (`&lt;p&gt;...`), and editing in Source Mode all produce
 * clean `<p>`, `<article>`, `<h1>`..`<h6>`, `<ul>`, `<div>` HTML matching old Sota.
 */

const REAL_TAG_RE = /<[a-zA-Z!/]/;
const ANY_TAG_RE = /<\/?[a-zA-Z][a-zA-Z0-9-]*\b[^>]*>/;
const ENCODED_TAG_RE =
  /&(?:lt|#0*60|#x0*3c);\s*\/?\s*(?:p|div|article|section|header|footer|aside|h[1-6]|ul|ol|li|br|hr|strong|b|em|i|u|s|span|a|img|blockquote|figure|figcaption|table|thead|tbody|tfoot|tr|th|td|sub|sup|mark|small|pre|code)\b/i;

const PHP_ENTITY_RE =
  /&(lt|gt|quot|apos|#0*39|#x0*27|#0*34|#x0*22|#0*60|#x0*3c|#0*62|#x0*3e|amp);/gi;

const VOID_TAGS = new Set(["br", "hr", "img"]);
const DROPPED_TAGS = new Set([
  "script",
  "style",
  "object",
  "embed",
  "form",
  "iframe",
  "svg",
  "math",
  "template",
  "head",
  "title",
  "meta",
  "link",
  "base",
  "input",
  "button",
  "select",
  "textarea",
]);

const ALLOWED_TAGS = new Set([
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
]);

const BLOCK_TAGS = new Set([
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
]);

const CONTAINER_WRAP_INLINE_TAGS = new Set([
  "article",
  "section",
  "header",
  "footer",
  "aside",
  "blockquote",
]);

const DIV_KEEP_ATTRS = new Set(["class", "id", "align", "style", "role"]);

const NEWLINE_CHILDREN_PARENTS = new Set([
  "article",
  "section",
  "header",
  "footer",
  "aside",
  "blockquote",
  "div",
  "ul",
  "ol",
  "table",
  "thead",
  "tbody",
  "tfoot",
  "tr",
  "figure",
]);
const DOUBLE_NEWLINE_PARENTS = new Set(["article", "section", "blockquote"]);

const SAFE_STYLE_PROP_RE =
  /^(text-align|font-weight|font-style|text-decoration|color|background-color)\s*:\s*([#a-zA-Z0-9(),.\s%-]{1,48})$/i;

function escapeHtmlText(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function escapeAttr(val: string): string {
  return val
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

/**
 * Losslessly decode PHP `htmlspecialchars()` HTML once when no real `<tag>` exists.
 */
export function decodeLegacyEntityHtml(value?: string | null): string {
  const raw = value ?? "";
  if (!raw) return "";
  if (!REAL_TAG_RE.test(raw) && ENCODED_TAG_RE.test(raw)) {
    return raw.replace(PHP_ENTITY_RE, (full, entity: string) => {
      const key = entity.toLowerCase();
      if (key === "lt" || /^#0*60$/.test(key) || /^#x0*3c$/.test(key)) return "<";
      if (key === "gt" || /^#0*62$/.test(key) || /^#x0*3e$/.test(key)) return ">";
      if (key === "quot" || /^#0*34$/.test(key) || /^#x0*22$/.test(key)) return '"';
      if (key === "apos" || /^#0*39$/.test(key) || /^#x0*27$/.test(key)) return "'";
      if (key === "amp") return "&";
      return full;
    });
  }
  return raw;
}

/**
 * Convert plain text to CKEditor `ENTER_P` HTML (`\n\n` -> `</p><p>`, `\n` -> `<br>`).
 */
export function plainTextToCkeHtml(text?: string | null): string {
  const raw = (text ?? "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").replace(/^\n+|\n+$/g, "");
  if (!raw.trim()) return "";
  const paragraphs = raw
    .split(/\n[ \t]*\n+/)
    .map((para) =>
      para
        .split("\n")
        .map((line) => escapeHtmlText(line))
        .join("<br>")
        .trim()
    )
    .filter(Boolean)
    .map((inner) => `<p>${inner}</p>`);
  return paragraphs.join("\n\n");
}

function safeUrl(raw: string, forImage = false): string | null {
  const url = raw.trim();
  if (!url || url.startsWith("//") || /[\u0000-\u001F]/.test(url)) return null;
  if (/^https?:\/\//i.test(url)) return url;
  if (!forImage && /^(mailto|tel):/i.test(url)) return url;
  if (url.startsWith("/") || (!forImage && url.startsWith("#"))) return url;
  if (/^[a-z][a-z0-9+.-]*:/i.test(url)) return null;
  const cleanRel = url.replace(/^\.\//, "");
  return forImage ? `/${cleanRel}` : cleanRel;
}

interface RichNode {
  kind: "root" | "element" | "text";
  tag: string;
  attrs: Array<[string, string]>;
  text: string;
  children: RichNode[];
}

function sanitizeElementAttrs(el: Element, tag: string): Array<[string, string]> {
  const map = new Map<string, string>();
  for (const attr of Array.from(el.attributes)) {
    const lname = attr.name.toLowerCase();
    if (lname.startsWith("on")) continue;
    const val = attr.value.trim();
    if (["class", "title", "alt", "id"].includes(lname) && val.length <= 200) {
      if (lname === "class" && /^Apple-|^Mso/i.test(val)) continue;
      if (val || lname === "alt") map.set(lname, val);
    } else if (["width", "height", "colspan", "rowspan"].includes(lname) && /^\d{1,4}$/.test(val)) {
      map.set(lname, val);
    } else if (lname === "align" && /^(left|center|right|justify)$/i.test(val)) {
      map.set("align", val.toLowerCase());
    } else if (lname === "style" && val) {
      const kept = val
        .split(";")
        .map((d) => d.trim())
        .filter((d) => d && SAFE_STYLE_PROP_RE.test(d));
      if (kept.length > 0) map.set("style", kept.join("; "));
    } else if (lname === "target" && tag === "a" && val === "_blank") {
      map.set("target", "_blank");
    }
  }

  if (tag === "a") {
    const rawHref = el.getAttribute("href") || "";
    let cleanHref = rawHref ? safeUrl(rawHref, false) : null;
    if (!cleanHref && el.getAttribute("data-href")) {
      cleanHref = safeUrl(el.getAttribute("data-href") || "", false);
    }
    if (cleanHref) map.set("href", cleanHref);
    if (map.get("target") === "_blank") map.set("rel", "noopener noreferrer");
  }

  if (tag === "img") {
    const rawSrc = el.getAttribute("src") || el.getAttribute("data-src") || "";
    const cleanSrc = rawSrc ? safeUrl(rawSrc, true) : null;
    if (cleanSrc) map.set("src", cleanSrc);
  }

  const order = [
    "href",
    "src",
    "alt",
    "title",
    "class",
    "id",
    "align",
    "style",
    "width",
    "height",
    "colspan",
    "rowspan",
    "target",
    "rel",
  ];
  return order.filter((k) => map.has(k)).map((k) => [k, map.get(k)!]);
}

function domToRichTree(parent: ParentNode): RichNode {
  const root: RichNode = { kind: "root", tag: "", attrs: [], text: "", children: [] };

  const visit = (domNode: ChildNode, target: RichNode) => {
    if (domNode.nodeType === Node.TEXT_NODE) {
      const txt = domNode.nodeValue ?? "";
      if (txt) {
        // Preserve non-breaking space as &nbsp; like CKEditor
        const encoded = escapeHtmlText(txt).replace(/\u00a0/g, "&nbsp;");
        target.children.push({ kind: "text", tag: "", attrs: [], text: encoded, children: [] });
      }
      return;
    }
    if (domNode.nodeType !== Node.ELEMENT_NODE) return;
    const el = domNode as Element;
    const tag = el.tagName.toLowerCase();
    if (DROPPED_TAGS.has(tag)) return;
    if (!ALLOWED_TAGS.has(tag)) {
      // Unwrap unknown formatting wrapper tags while keeping their text/children
      for (const ch of Array.from(el.childNodes)) visit(ch, target);
      return;
    }
    const attrs = sanitizeElementAttrs(el, tag);
    if (tag === "img" && !attrs.some(([k]) => k === "src")) return;
    const node: RichNode = { kind: "element", tag, attrs, text: "", children: [] };
    if (!VOID_TAGS.has(tag)) {
      for (const ch of Array.from(el.childNodes)) visit(ch, node);
    }
    target.children.push(node);
  };

  for (const ch of Array.from(parent.childNodes)) visit(ch, root);
  return root;
}

function hasBlockDescendant(node: RichNode): boolean {
  for (const ch of node.children) {
    if (ch.kind === "element" && (BLOCK_TAGS.has(ch.tag) || hasBlockDescendant(ch))) {
      return true;
    }
  }
  return false;
}

function isWhitespaceOnlyText(node: RichNode): boolean {
  return node.kind === "text" && !node.text.trim();
}

function isEmptyParagraphChildren(children: RichNode[]): boolean {
  for (const ch of children) {
    if (ch.kind === "text") {
      const stripped = ch.text.replace(/&nbsp;|&#160;|\u00a0/gi, "").trim();
      if (stripped) return false;
    } else if (ch.kind === "element") {
      if (ch.tag === "img") return false;
      if (ch.tag !== "br" && !isEmptyParagraphChildren(ch.children)) return false;
    }
  }
  return true;
}

function isTrulyBlankParagraph(node: RichNode): boolean {
  return node.kind === "element" && node.tag === "p" && isEmptyParagraphChildren(node.children);
}

function wrapInlineRuns(children: RichNode[]): RichNode[] {
  const result: RichNode[] = [];
  let buf: RichNode[] = [];

  const flush = () => {
    if (buf.length === 0) return;
    while (buf.length > 0 && isWhitespaceOnlyText(buf[0]) && buf[0].text.includes("\n")) {
      buf.shift();
    }
    while (
      buf.length > 0 &&
      isWhitespaceOnlyText(buf[buf.length - 1]) &&
      buf[buf.length - 1].text.includes("\n")
    ) {
      buf.pop();
    }
    if (buf.length === 0 || buf.every(isWhitespaceOnlyText)) {
      buf = [];
      return;
    }
    if (buf.every((n) => (n.kind === "element" && n.tag === "br") || isWhitespaceOnlyText(n))) {
      result.push({
        kind: "element",
        tag: "p",
        attrs: [],
        text: "",
        children: [{ kind: "text", tag: "", attrs: [], text: "&nbsp;", children: [] }],
      });
    } else {
      if (buf.length > 1 && buf[buf.length - 1].kind === "element" && buf[buf.length - 1].tag === "br") {
        buf.pop();
      }
      result.push({ kind: "element", tag: "p", attrs: [], text: "", children: [...buf] });
    }
    buf = [];
  };

  for (const ch of children) {
    if (ch.kind === "element" && BLOCK_TAGS.has(ch.tag)) {
      flush();
      result.push(ch);
    } else {
      buf.push(ch);
    }
  }
  flush();
  return result;
}

function normalizeNode(node: RichNode): void {
  for (const ch of node.children) {
    if (ch.kind === "element") normalizeNode(ch);
  }

  if (node.kind === "element" && node.tag === "div") {
    const hasKeepAttr = node.attrs.some(([k]) => DIV_KEEP_ATTRS.has(k));
    if (!hasKeepAttr && !hasBlockDescendant(node)) {
      node.tag = "p";
      node.attrs = [];
    }
  }

  if (node.kind === "element" && node.tag === "p") {
    if (isEmptyParagraphChildren(node.children)) {
      node.children = [{ kind: "text", tag: "", attrs: [], text: "&nbsp;", children: [] }];
    } else if (
      node.children.length > 1 &&
      node.children[node.children.length - 1].kind === "element" &&
      node.children[node.children.length - 1].tag === "br"
    ) {
      node.children.pop();
    }
  }

  const shouldWrap =
    node.kind === "root" ||
    (node.kind === "element" && CONTAINER_WRAP_INLINE_TAGS.has(node.tag)) ||
    (node.kind === "element" && node.tag === "div" && hasBlockDescendant(node));

  if (shouldWrap) {
    node.children = wrapInlineRuns(node.children);
  }
}

function hasMeaningfulContent(root: RichNode): boolean {
  for (const ch of root.children) {
    if (ch.kind === "text") {
      if (ch.text.replace(/&nbsp;|&#160;|\u00a0/gi, "").trim()) return true;
    } else if (ch.kind === "element") {
      if (ch.tag === "img" || ch.tag === "hr" || ch.tag === "table") return true;
      if (hasMeaningfulContent(ch)) return true;
    }
  }
  return false;
}

function serializeNode(node: RichNode): string {
  if (node.kind === "text") return node.text;
  if (node.kind === "root") {
    return node.children
      .filter((ch) => !isWhitespaceOnlyText(ch))
      .map(serializeNode)
      .filter(Boolean)
      .join("\n\n");
  }

  const attrStr = node.attrs.map(([k, v]) => ` ${k}="${escapeAttr(v)}"`).join("");
  if (VOID_TAGS.has(node.tag)) return `<${node.tag}${attrStr}>`;

  if (
    NEWLINE_CHILDREN_PARENTS.has(node.tag) &&
    node.children.some((c) => c.kind === "element" && BLOCK_TAGS.has(c.tag))
  ) {
    const sep = DOUBLE_NEWLINE_PARENTS.has(node.tag) ? "\n\n" : "\n";
    const inner = node.children
      .filter((ch) => !isWhitespaceOnlyText(ch))
      .map(serializeNode)
      .filter(Boolean)
      .join(sep);
    return inner ? `<${node.tag}${attrStr}>\n${inner}\n</${node.tag}>` : `<${node.tag}${attrStr}></${node.tag}>`;
  }

  let inner = node.children.map(serializeNode).join("");
  if (BLOCK_TAGS.has(node.tag) && node.tag !== "pre") {
    inner = inner.replace(/[ \t]*\n[ \t]*/g, " ").trim();
  }
  return `<${node.tag}${attrStr}>${inner}</${node.tag}>`;
}

/**
 * Normalize plain text, `contentEditable` HTML, or pasted HTML into CKEditor-standard HTML.
 */
export function normalizeCkeHtml(value?: string | null): string {
  const decoded = decodeLegacyEntityHtml(value);
  if (!decoded) return "";
  const cleaned = decoded
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .replace(/<!--[\s\S]*?-->/g, "");
  if (!cleaned.trim()) return "";
  if (!ANY_TAG_RE.test(cleaned)) {
    return plainTextToCkeHtml(cleaned);
  }
  if (typeof DOMParser === "undefined") {
    return cleaned;
  }
  const doc = new DOMParser().parseFromString(`<body>${cleaned}</body>`, "text/html");
  const tree = domToRichTree(doc.body);
  normalizeNode(tree);

  while (tree.children.length > 0 && isTrulyBlankParagraph(tree.children[tree.children.length - 1])) {
    tree.children.pop();
  }
  while (tree.children.length > 0 && isTrulyBlankParagraph(tree.children[0])) {
    tree.children.shift();
  }

  if (!hasMeaningfulContent(tree)) return "";
  return serializeNode(tree);
}
