import type { PublicProduct } from "@/lib/publicApi";

export const productPresets = [
  {
    key: "website",
    title: "Website Quản Lý Trường Học",
    shortName: "Website Quản Lý Trường Học",
    detailTitle: "Website Quản Lý Trường Học",
    badge: "Desktop Web",
    detailBadge: "01 · DESKTOP WEB PLATFORM",
    metaTags: ["Trình duyệt Desktop", "Ban Giám Hiệu · Giáo Viên · Bếp", "Liên thông Mobile App"],
    overview: "Một cổng quản trị tập trung cho toàn bộ nhịp vận hành hàng ngày",
    audience: [
      ["Ban Giám Hiệu", "Theo dõi hoạt động và tiến độ toàn trường."],
      ["Giáo viên", "Cập nhật công việc chuyên môn và thông tin lớp học."],
      ["Bộ phận bán trú", "Phối hợp thực đơn và các tác vụ bán trú."],
    ],
    description: "Cổng điều hành tổng thể dành cho Ban Giám Hiệu, giáo viên và bộ phận bếp bán trú trên trình duyệt.",
    href: "/san-pham?detail=website",
    images: ["/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg"],
  },
  {
    key: "hdschool",
    title: "Ứng dụng HDSchool",
    shortName: "HDSchool",
    detailTitle: "Ứng dụng HDSchool",
    badge: "Mobile App",
    detailBadge: "02 · MOBILE APP (TIỂU HỌC → THPT)",
    metaTags: ["Ứng dụng di động", "Phụ huynh · Học sinh · Giáo viên", "Đồng bộ cổng quản lý"],
    overview: "Cầu nối thông tin hàng ngày giữa gia đình và nhà trường",
    audience: [
      ["Phụ huynh", "Tra cứu điểm danh, kết quả học tập, thông báo và hoạt động của con."],
      ["Học sinh", "Xem điểm, thời khóa biểu, bài tập và thông tin học tập từ nhà trường."],
      ["Gia đình học sinh", "Theo dõi các cập nhật học tập và thông tin từ nhà trường thuận tiện trên ứng dụng."],
    ],
    description: "Ứng dụng di động giúp phụ huynh theo dõi điểm danh, báo bài, bảng điểm và gửi đơn nghỉ phép nhanh chóng.",
    href: "/hdschool",
    images: [
      "/assets/images/titkul/section-4/hd-school/hd-school-01.jpeg",
      "/assets/images/titkul/section-4/hd-school/hd-school-02.webp",
      "/assets/images/titkul/section-4/hd-school/hd-school-03.webp",
      "/assets/images/titkul/section-4/hd-school/hd-school-04.webp",
    ],
  },
  {
    key: "h2school",
    title: "Ứng dụng H2School",
    shortName: "H2School",
    detailTitle: "Ứng dụng H2School",
    badge: "Mobile App",
    detailBadge: "03 · MOBILE APP (MẦM NON)",
    metaTags: ["Ứng dụng di động", "Chuyên biệt khối Mầm non", "Tăng trưởng · Nghỉ phép · Điểm danh"],
    overview: "Trải nghiệm ấm áp, thân thiện dành riêng cho nhà trường mầm non",
    audience: [
      ["Phụ huynh", "Tra cứu điểm danh, thực đơn, sổ bé ngoan và thông tin sinh hoạt của học sinh."],
      ["Học sinh", "Theo dõi các thông tin hằng ngày được nhà trường chia sẻ phù hợp với lứa tuổi."],
      ["Gia đình học sinh", "Nắm bắt cập nhật về hoạt động, dinh dưỡng và việc chăm sóc bé tại trường."],
    ],
    description: "Nền tảng thân thiện cho khối mầm non với luồng theo dõi tăng trưởng, duyệt đơn và điểm danh giáo viên.",
    href: "/h2school",
    images: [
      "/assets/images/titkul/section-4/h2school/h2school-landing-01.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-02.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-03.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-04.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-05.png",
    ],
  },
  {
    key: "miniapp",
    title: "TITKUL Zalo MiniApp",
    shortName: "MiniApp",
    detailTitle: "TITKUL Zalo MiniApp",
    badge: "Zalo MiniApp",
    detailBadge: "04 · ZALO MINIAPP (ZERO INSTALL)",
    metaTags: ["Mở ngay trên Zalo", "Không cần cài thêm app", "Kết nối Zalo OA nhà trường"],
    overview: "Tiện ích học đường ngay trong ứng dụng Zalo quen thuộc",
    audience: [
      ["Phụ huynh", "Tra cứu điểm danh, thực đơn, sổ bé ngoan và thông tin của học sinh ngay trên Zalo."],
      ["Gia đình", "Theo dõi các cập nhật về hoạt động, dinh dưỡng và sức khỏe của bé."],
      ["Người chăm sóc", "Mở nhanh thông tin cần thiết mà không phải cài thêm một ứng dụng riêng."],
    ],
    description: "Mở trực tiếp trên Zalo không cần cài đặt thêm ứng dụng để xem thực đơn tuần, sổ bé ngoan và chỉ số BMI.",
    href: "/san-pham?detail=miniapp",
    images: [
      "/assets/images/titkul/section-4/miniapp/miniapp-new-01.webp",
      "/assets/images/titkul/section-4/miniapp/miniapp-new-02.png",
      "/assets/images/titkul/section-4/miniapp/miniapp-new-03.png",
      "/assets/images/titkul/section-4/miniapp/miniapp-new-04.png",
    ],
  },
] as const;

export type ProductPreset = (typeof productPresets)[number];

export const miniappProductCopy = {
  description: "TITKUL MiniApp giúp phụ huynh tra cứu nhanh điểm danh, thực đơn, sổ bé ngoan, thông tin sức khỏe và các cập nhật từ nhà trường ngay trong Zalo. Gia đình có thể theo dõi những thông tin cần thiết của học sinh thuận tiện mỗi ngày mà không cần cài thêm ứng dụng riêng.",
  body: [
    "TITKUL MiniApp giúp phụ huynh truy cập nhanh các chức năng học đường ngay trong Zalo: Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí, Cân AI, Quản lý bán trú và Nhắc thuốc.",
    "Thông tin hiển thị theo trường và hồ sơ học sinh đang theo dõi, đồng bộ với hệ thống quản lý của nhà trường.",
  ],
};

export type ProductTextPair = readonly [title: string, description: string];
export type ProductResource = { kind: "pdf" | "word" | "video"; typeLabel: string; title: string; url: string };
export type ProductDetailCopy = {
  capabilities?: ProductTextPair[];
  highlights?: string[];
  benefits?: ProductTextPair[];
  workflow?: ProductTextPair[];
  guides?: string[];
  resources?: ProductResource[];
  faqs?: ProductTextPair[];
};

export const defaultProductWorkflow: ProductTextPair[] = [
  ["Khảo sát nhu cầu", "Trao đổi mục tiêu và quy trình hiện tại của đơn vị."],
  ["Cấu hình hệ thống", "Thiết lập thông tin, phân quyền và dữ liệu ban đầu."],
  ["Tập huấn sử dụng", "Hướng dẫn các vai trò thực hiện công việc trên hệ thống."],
  ["Đồng hành vận hành", "Tiếp nhận phản hồi trong quá trình sử dụng thực tế."],
];

export const defaultProductFaqs: ProductTextPair[] = [
  ["Có cần cài phần mềm riêng không?", "Tùy nền tảng: Website dùng trên trình duyệt; các ứng dụng truy cập theo hướng dẫn của TITKUL."],
  ["Nhà trường được hướng dẫn sử dụng không?", "Đội ngũ TITKUL hỗ trợ cấu hình và hướng dẫn sử dụng theo quy trình thực tế của đơn vị."],
  ["Có thể trao đổi trước khi đăng ký không?", "Nhà trường có thể gửi yêu cầu để đội ngũ TITKUL tư vấn và sắp xếp buổi giới thiệu."],
];

export const productDetailCopy: Partial<Record<ProductPreset["key"], ProductDetailCopy>> = {
  website: {
    capabilities: [
      ["Dashboard tổng quan", "Biểu đồ phân bố BMI theo khối, tiến độ nhập sổ bé ngoan từng lớp và hoạt động gần đây."],
      ["Thực đơn & bán trú", "Quản lý thực đơn hàng ngày, công cụ bếp và liên kết theo dõi khẩu phần dinh dưỡng."],
      ["Sổ bé ngoan điện tử", "Theo dõi trạng thái hoàn thành của từng lớp (Đạt / Đang nhập / Chưa nộp) trực quan."],
      ["Điểm danh GV & HS", "Tách riêng luồng điểm danh giáo viên và học sinh kèm danh sách đơn xin nghỉ phép chờ duyệt."],
    ],
    highlights: [
      "Giao diện đăng nhập bảo mật và phân quyền theo từng vai trò trong nhà trường",
      "Bảng tổng hợp phân bố BMI toàn trường và so sánh theo từng khối lớp",
      "Theo dõi nhật ký thao tác mới nhất giúp minh bạch quá trình cập nhật dữ liệu",
      "Danh sách sinh nhật học sinh lọc nhanh theo Tuần hoặc Tháng",
      "Liên kết trực tiếp từ thẻ Đơn xin nghỉ phép sang trang duyệt đơn và điểm danh",
      "Đồng bộ hai chiều với ứng dụng phụ huynh HDSchool, H2School và MiniApp",
    ],
    benefits: [
      ["Dễ nhìn tổng thể", "Tất cả cảnh báo quan trọng đều xuất hiện ngay trên trang dashboard chính."],
      ["Giảm việc giấy tờ", "Thay thế tổng hợp thủ công bằng danh sách lọc và theo dõi trạng thái rõ ràng."],
      ["Phối hợp liền mạch", "Kết nối Ban Giám Hiệu, giáo viên và bộ phận bếp trên cùng luồng dữ liệu."],
      ["Sẵn sàng mở rộng", "Dễ dàng ghép nối thêm các phân hệ ứng dụng di động cho phụ huynh."],
    ],
    workflow: [
      ["Khảo sát & phân quyền", "Thiết lập tài khoản cho Ban Giám Hiệu, giáo viên và bộ phận bếp."],
      ["Cập nhật dữ liệu lớp", "Nhập danh sách học sinh, thực đơn và cấu hình năm học."],
      ["Tập huấn đội ngũ", "TITKUL hướng dẫn trực tiếp từng nghiệp vụ tại phòng họp nhà trường."],
      ["Vận hành & đồng bộ", "Theo dõi tiến độ hàng ngày và kết nối thông tin tới phụ huynh."],
    ],
    guides: ["Hướng dẫn đăng nhập & phân quyền tài khoản", "Cách đọc biểu đồ phân bố BMI & tiến độ sổ bé ngoan", "Quy trình cấu hình thực đơn & duyệt đơn xin nghỉ phép"],
    resources: [
      { kind: "pdf", typeLabel: "PDF · CẤP TIỂU HỌC", title: "Hướng dẫn sử dụng Website cho cấp Tiểu học", url: "https://drive.google.com/file/d/1sxVD0rt2He387DoVeGirUl55f1d69QS5/view?usp=sharing" },
      { kind: "pdf", typeLabel: "PDF · CẤP THCS – THPT", title: "Hướng dẫn sử dụng Website cho cấp THCS – THPT", url: "https://drive.google.com/file/d/1O9hCepX8U3Yn1AFMRSMOf39dezvpR-Ej/view?usp=sharing" },
      { kind: "pdf", typeLabel: "PDF · CẤP MẦM NON", title: "Hướng dẫn sử dụng Website cho cấp Mầm non", url: "https://drive.google.com/file/d/1I7AsGu1PPVO-XJL8cz26R4I8lM4J3apB/view?usp=sharing" },
    ],
    faqs: [
      ["Website có cần cài đặt phần mềm riêng lên máy tính không?", "Không. Cổng quản lý vận hành trực tiếp trên trình duyệt web máy tính, thuận tiện truy cập tại trường hoặc từ xa theo phân quyền."],
      ["Dữ liệu trên Website có đồng bộ với ứng dụng phụ huynh không?", "Có. Thông tin được kết nối với HDSchool, H2School hoặc MiniApp tùy gói triển khai."],
      ["Nhà trường có được tập huấn trước khi sử dụng không?", "Có. Đội ngũ TITKUL hướng dẫn các thao tác thực tế cùng nhà trường."],
    ],
  },
  miniapp: {
    benefits: [
      ["Tỷ lệ sử dụng cao", "Phụ huynh có thể mở tiện ích ngay trong Zalo đang dùng."],
      ["Không tốn bộ nhớ", "Không cần cài đặt hoặc cập nhật thêm một ứng dụng riêng."],
      ["Thông tin minh bạch", "Theo dõi trạng thái ăn sáng, bán trú, thực đơn và sức khỏe của bé."],
      ["Triển khai gọn nhẹ", "Phụ huynh quét mã QR tại trường để mở và kết nối."],
    ],
    workflow: [
      ["Kết nối Zalo OA", "Liên kết MiniApp với kênh thông tin chính thức của nhà trường."],
      ["Tạo mã QR truy cập", "Đặt mã QR tại cổng trường hoặc bảng tin để phụ huynh quét mở nhanh."],
      ["Phụ huynh xác nhận", "Chọn Quan tâm OA và kết nối hồ sơ học sinh đang theo học."],
      ["Tra cứu mỗi ngày", "Xem thực đơn, điểm danh, sổ bé ngoan và biểu đồ BMI."],
    ],
    guides: ["Cách quét QR mở MiniApp và bấm Quan tâm OA nhà trường", "Hướng dẫn xem thực đơn tuần & sổ bé ngoan trên Zalo", "Cách theo dõi biểu đồ tăng trưởng & gửi đơn nghỉ phép"],
    resources: [
      { kind: "pdf", typeLabel: "PDF · DÀNH CHO GIÁO VIÊN", title: "Hướng dẫn sử dụng MiniApp dành cho Giáo viên", url: "https://drive.google.com/file/d/1FX3pPAriobw-nlCSolNa7yVRO59dbDPD/view?usp=sharing" },
      { kind: "pdf", typeLabel: "PDF · DÀNH CHO PHỤ HUYNH", title: "Hướng dẫn sử dụng MiniApp dành cho Phụ huynh", url: "https://drive.google.com/file/d/1eIxK6CDKpaxJwQgQkdaeJBqACRjfvGkK/view?usp=sharing" },
      { kind: "video", typeLabel: "VIDEO HƯỚNG DẪN · GOOGLE DRIVE", title: "Video hướng dẫn MiniApp cho Giáo viên và Phụ huynh", url: "https://drive.google.com/file/d/1AOO1RarCxX9apXDsepRLPQIJLPSNkvxn/view?usp=sharing" },
    ],
    faqs: [
      ["Phụ huynh có phải tải thêm ứng dụng từ cửa hàng không?", "Không. MiniApp mở trực tiếp trong Zalo khi phụ huynh quét mã QR hoặc bấm đường dẫn từ Zalo OA của trường."],
      ["MiniApp hiển thị được những tiện ích nào?", "MiniApp hỗ trợ Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí, Cân AI, Quản lý bán trú và Nhắc thuốc."],
      ["Dữ liệu thực đơn và sổ bé ngoan lấy từ đâu?", "Dữ liệu được đồng bộ từ hệ thống Website Quản Lý Trường Học do nhà trường và giáo viên cập nhật."],
    ],
  },
};

export type ProductCard = {
  key: string;
  title: string;
  badge: string;
  description: string;
  href: string;
  images: string[];
  product?: PublicProduct;
};

export function cleanProductText(value?: string): string {
  let text = value ?? "";
  const namedEntities: Record<string, string> = {
    amp: "&",
    apos: "'",
    gt: ">",
    lt: "<",
    nbsp: " ",
    quot: "\"",
  };
  for (let pass = 0; pass < 3; pass += 1) {
    text = text.replace(/&(#x[\da-f]+|#\d+|[a-z]+);/gi, (entity, code: string) => {
      if (code[0] === "#") {
        const point = code[1]?.toLowerCase() === "x" ? Number.parseInt(code.slice(2), 16) : Number.parseInt(code.slice(1), 10);
        return Number.isFinite(point) && point > 0 && point <= 0x10ffff ? String.fromCodePoint(point) : " ";
      }
      return namedEntities[code.toLowerCase()] ?? entity;
    });
  }
  return text
    .replace(/<\s*script\b[^>]*>[\s\S]*?<\s*\/\s*script\s*>/gi, " ")
    .replace(/<\s*style\b[^>]*>[\s\S]*?<\s*\/\s*style\s*>/gi, " ")
    .replace(/<\s*br\s*\/?\s*>/gi, " ")
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function productKeyFor(value: string): ProductPreset["key"] | null {
  const key = value.toLowerCase();
  if (key.includes("h2school")) return "h2school";
  if (key.includes("hdschool") || key.includes("hd-school")) return "hdschool";
  if (key.includes("miniapp") || key.includes("mini-app") || key.includes("zalo")) return "miniapp";
  if (key.includes("website") || key.includes("web-quan-ly") || key.includes("quản lý trường")) return "website";
  return null;
}

export function buildProductCards(products: PublicProduct[]): ProductCard[] {
  const used = new Set<number>();
  const cards: ProductCard[] = productPresets.map((preset) => {
    const index = products.findIndex((product, productIndex) => {
      const identity = `${product.title} ${product.slug_vi}`.toLowerCase();
      const matches = productKeyFor(identity) === preset.key;
      return matches && !used.has(productIndex);
    });
    const product = index >= 0 ? products[index] : undefined;
    if (index >= 0) used.add(index);
    return {
      ...preset,
      title: product?.title || preset.title,
      description: cleanProductText(product?.summary) || preset.description,
      href: product?.slug_vi ? `/${product.slug_vi}` : preset.href,
      images: [...preset.images],
      product,
    };
  });

  products.forEach((product, index) => {
    if (used.has(index)) return;
    cards.push({
      key: `backend-${product.id}`,
      title: product.title,
      badge: "Giải pháp TITKUL",
      description: cleanProductText(product.summary),
      href: product.slug_vi ? `/${product.slug_vi}` : "/san-pham",
      images: product.photo ? [product.photo] : [],
      product,
    });
  });
  return cards;
}

export const websiteProductCopy = {
  overview: "Một cổng quản trị tập trung cho toàn bộ nhịp vận hành hàng ngày",
  description: "Trung tâm điều hành dành cho Ban Giám Hiệu, giáo viên và bộ phận bếp: phân tích dinh dưỡng BMI, thực đơn bán trú, sổ bé ngoan điện tử và điểm danh giáo viên – học sinh.",
  body: [
    "Website Quản Lý Trường Học tập hợp các phân hệ cốt lõi vào một giao diện rõ ràng trên máy tính: từ màn hình đăng nhập phân quyền, bảng điều khiển tổng hợp chỉ số dinh dưỡng BMI, tiến độ hoàn thành sổ bé ngoan theo lớp, quản lý thực đơn bán trú cho đến nhật ký đơn xin nghỉ phép và điểm danh.",
    "Tất cả dữ liệu được cập nhật trên cùng một hệ thống giúp giảm thao tác nhập liệu lặp lại và hỗ trợ kết nối đồng bộ với các ứng dụng di động HDSchool, H2School và Zalo MiniApp.",
  ],
  capabilities: [
    "Dashboard tổng quan",
    "Thực đơn & bán trú",
    "Sổ bé ngoan điện tử",
    "Điểm danh giáo viên và học sinh",
  ],
};
