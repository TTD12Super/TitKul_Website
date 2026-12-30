import { describe, expect, it } from "vitest";
import { sanitizeRichHtml } from "./PublicArticleDetailPage";

describe("sanitizeRichHtml (CKEditor & legacy PHP parity)", () => {
  it("preserves <article>, <h1>, <p> and decodes legacy PHP htmlspecialchars(&amp;nbsp;) cleanly", () => {
    const legacy707 =
      "&lt;h1&gt;Thẻ thông minh TITKUL&lt;/h1&gt;\r\n\r\n&lt;article&gt;\r\n&lt;p&gt;Thứ Hai, 15/12/2026, 13:51&amp;nbsp;(GMT+7)&lt;/p&gt;\r\n&lt;/article&gt;";
    const out = sanitizeRichHtml(legacy707);
    expect(out).toContain("<h1>Thẻ thông minh TITKUL</h1>");
    expect(out).toContain("<article>");
    expect(out).toContain("13:51&nbsp;(GMT+7)</p>");
    expect(out).toContain("</article>");
  });

  it("recovers Zalo Web data-href when href is javascript:void(0) and drops onclick", () => {
    const zalo705 =
      '<p>Website: <a data-href="https://titkul.vn" href="javascript:void(0)" onclick="TrackLink.trackClickLink(this)">https://titkul.vn</a></p>';
    const out = sanitizeRichHtml(zalo705);
    expect(out).toContain('<a href="https://titkul.vn">https://titkul.vn</a>');
    expect(out).not.toContain("onclick");
    expect(out).not.toContain("javascript:");
  });

  it("does not double-unescape literal &lt;script&gt; inside already-raw HTML", () => {
    const raw = "<p>Ví dụ &lt;script&gt;alert(1)&lt;/script&gt;</p>";
    const out = sanitizeRichHtml(raw);
    expect(out).toBe("<p>Ví dụ &lt;script&gt;alert(1)&lt;/script&gt;</p>");
  });

  it("auto-wraps plain text paragraphs into <p> and <br />", () => {
    const plain = "Đoạn 1 dòng 1\nĐoạn 1 dòng 2\n\nĐoạn 2";
    expect(sanitizeRichHtml(plain)).toBe("<p>Đoạn 1 dòng 1<br />Đoạn 1 dòng 2</p>\n\n<p>Đoạn 2</p>");
  });
});
