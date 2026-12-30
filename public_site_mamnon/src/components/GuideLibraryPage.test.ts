import { describe, expect, it } from "vitest";
import { classifyGuideAudience, classifyGuideProduct, shouldDisplayGuideResource } from "../lib/guideClassification";

describe("guide library classification", () => {
  it("distinguishes the four TITKUL products", () => {
    expect(classifyGuideProduct("Hướng dẫn sử dụng Website Quản Lý Trường Học")).toBe("website");
    expect(classifyGuideProduct("HDSD HDSchool trên Mobile App")).toBe("hdschool");
    expect(classifyGuideProduct("Hướng dẫn đăng nhập H2School")).toBe("h2school");
    expect(classifyGuideProduct("HDSD HDSchool trên MiniApp Zalo")).toBe("miniapp");
  });

  it("groups manuals by user and education level", () => {
    expect(classifyGuideAudience("Đối với Ban Giám Hiệu")).toBe("Ban Giám Hiệu");
    expect(classifyGuideAudience("Đối với Giáo viên")).toBe("Giáo viên");
    expect(classifyGuideAudience("Hướng dẫn sử dụng MiniApp dành cho Phụ huynh")).toBe("Phụ huynh");
    expect(classifyGuideAudience("Đối với Học sinh")).toBe("Học sinh");
    expect(classifyGuideAudience("Hướng dẫn Website cấp THCS – THPT")).toBe("Cấp THCS – THPT");
    expect(classifyGuideAudience("Hướng dẫn thanh toán học phí trên ứng dụng HDSchool")).toBe("Phụ huynh");
    expect(classifyGuideAudience("Video hướng dẫn MiniApp cho Giáo viên và Phụ huynh")).toBe("Giáo viên & Phụ huynh");
  });

  it("only displays preschool-compatible guides and excludes Tiểu học / THCS – THPT levels", () => {
    expect(
      shouldDisplayGuideResource({
        product: "website",
        available: true,
        title: "Hướng dẫn sử dụng Website cho cấp Mầm non",
        audience: "Cấp mầm non",
      })
    ).toBe(true);
    expect(
      shouldDisplayGuideResource({
        product: "miniapp",
        title: "Hướng dẫn sử dụng MiniApp dành cho Phụ huynh",
        audience: "Phụ huynh",
      })
    ).toBe(true);
    expect(
      shouldDisplayGuideResource({
        product: "website",
        available: true,
        title: "Hướng dẫn sử dụng Website cho cấp Tiểu học",
        audience: "Cấp tiểu học",
      })
    ).toBe(false);
    expect(
      shouldDisplayGuideResource({
        product: "website",
        available: true,
        title: "Hướng dẫn sử dụng Website cho cấp THCS – THPT",
        audience: "Cấp THCS – THPT",
      })
    ).toBe(false);
    expect(shouldDisplayGuideResource({ product: "website", available: false })).toBe(false);
    expect(shouldDisplayGuideResource({ product: "hdschool", available: true })).toBe(false);
  });
});
