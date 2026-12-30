import { describe, expect, it } from "vitest";
import { cleanProductText } from "./productCatalog";

describe("cleanProductText", () => {
  it("decodes legacy escaped HTML before removing its tags", () => {
    expect(cleanProductText("&lt;p&gt;Phụ huynh theo dõi thực đơn &amp; điểm danh&lt;/p&gt;"))
      .toBe("Phụ huynh theo dõi thực đơn & điểm danh");
  });

  it("handles double-escaped tags and strips executable markup", () => {
    expect(cleanProductText("&amp;lt;p&amp;gt;Nội dung&lt;/p&gt;&lt;script&gt;alert(1)&lt;/script&gt;"))
      .toBe("Nội dung");
  });
});
