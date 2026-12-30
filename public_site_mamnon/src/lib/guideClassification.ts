export type GuideProductKey = "website" | "hdschool" | "h2school" | "miniapp";

function normalized(value: string): string {
  return value.toLocaleLowerCase("vi-VN").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}

export function classifyGuideProduct(value: string): GuideProductKey | null {
  const text = normalized(value);
  if (/mini\s?app|zalo/.test(text)) return "miniapp";
  if (/h2\s?school/.test(text)) return "h2school";
  if (/hd\s?school|hdschool/.test(text)) return "hdschool";
  if (/website|web quan ly|quan ly truong hoc/.test(text)) return "website";
  return null;
}

export function classifyGuideAudience(value: string): string {
  const text = normalized(value);
  if (/ban giam hieu|ban quan ly|admin/.test(text)) return "Ban Giám Hiệu";
  if (/giao vien|thay co/.test(text) && /phu huynh|gia dinh/.test(text)) return "Giáo viên & Phụ huynh";
  if (/giao vien|thay co/.test(text)) return "Giáo viên";
  if (/phu huynh|gia dinh/.test(text)) return "Phụ huynh";
  if (/hoc sinh/.test(text)) return "Học sinh";
  if (/hoc phi|thanh toan/.test(text)) return "Phụ huynh";
  if (/mam non/.test(text)) return "Cấp mầm non";
  if (/tieu hoc/.test(text)) return "Cấp tiểu học";
  if (/thcs|thpt|trung hoc/.test(text)) return "Cấp THCS – THPT";
  return "Tài liệu chung";
}

export function isNonPreschoolLevelText(value: string): boolean {
  const text = normalized(value);
  if (/mam non|mau giao|nha tre/.test(text)) return false;
  return /\b(tieu hoc|thcs|thpt|trung hoc|cap 1|cap 2|cap 3|pho thong|hdschool|hd school)\b/.test(text);
}

export function shouldDisplayGuideResource(resource: {
  product: GuideProductKey;
  available?: boolean;
  title?: string;
  audience?: string;
}): boolean {
  if (resource.available === false) return false;
  if (resource.product !== "website" && resource.product !== "miniapp" && resource.product !== "h2school") {
    return false;
  }
  if (
    resource.audience === "Cấp tiểu học" ||
    resource.audience === "Cấp THCS – THPT" ||
    isNonPreschoolLevelText(`${resource.title ?? ""} ${resource.audience ?? ""}`)
  ) {
    return false;
  }
  return true;
}
