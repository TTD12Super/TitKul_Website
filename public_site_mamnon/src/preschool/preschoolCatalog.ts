/**
 * Verified preschool product & stakeholder benefit data derived strictly from
 * TITKUL's existing productCatalog (`website`, `miniapp`, `h2school`).
 * Zero unverified metrics, zero fabricated school counts or testimonials (Section 10.2 & 16).
 */

export const PRESCHOOL_PRODUCTS = [
  {
    key: "website",
    badge: "Sản phẩm 01 · Dành cho Ban Giám Hiệu, Giáo viên & Bếp",
    title: "Website Quản Lý Trường Mầm Non",
    subtitle: "Ngôi trường số thông minh trên trình duyệt máy tính",
    description:
      "Cổng điều hành tập trung giúp Ban Giám Hiệu, giáo viên và bộ phận bếp bán trú phối hợp nhịp nhàng mỗi ngày: từ biểu đồ phân bố dinh dưỡng BMI, thực đơn bán trú, sổ bé ngoan điện tử đến điểm danh và duyệt đơn xin nghỉ phép.",
    href: "/san-pham?detail=website",
    accent: "ocean" as const,
    mascot: "bear" as const,
    images: ["/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg"],
    highlights: [
      "Bảng tổng hợp chỉ số dinh dưỡng BMI theo từng khối lớp mầm non",
      "Theo dõi tiến độ hoàn thành Sổ bé ngoan điện tử trực quan theo lớp",
      "Quản lý thực đơn bán trú hằng ngày & công cụ phối hợp bộ phận bếp",
      "Điểm danh giáo viên – học sinh, lọc sinh nhật bé trong tuần/tháng & duyệt đơn nghỉ phép",
      "Kết nối dữ liệu đồng bộ hai chiều với Zalo MiniApp và ứng dụng H2School",
    ],
  },
  {
    key: "miniapp",
    badge: "Sản phẩm 02 · Mở ngay trên Zalo (Không cần cài đặt)",
    title: "TITKUL Zalo MiniApp Mầm Non",
    subtitle: "Cầu nối yêu thương mỗi ngày giữa Gia đình & Nhà trường",
    description:
      "Phụ huynh mở trực tiếp ngay trong ứng dụng Zalo quen thuộc bằng mã QR tại trường mà không tốn bộ nhớ cài đặt thêm ứng dụng riêng — xem nhanh thực đơn tuần, điểm danh, sổ bé ngoan, biểu đồ tăng trưởng BMI và gửi lời nhắn nhắc thuốc.",
    href: "/san-pham?detail=miniapp",
    accent: "mango" as const,
    mascot: "rabbit" as const,
    images: [
      "/assets/images/titkul/section-4/miniapp/miniapp-new-01.webp",
      "/assets/images/titkul/section-4/miniapp/miniapp-new-02.png",
      "/assets/images/titkul/section-4/miniapp/miniapp-new-03.png",
      "/assets/images/titkul/section-4/miniapp/miniapp-new-04.png",
    ],
    highlights: [
      "Mở tức thì ngay trên Zalo — không cần tải hay cập nhật ứng dụng riêng",
      "Xem Thực đơn ngày/tuần, Quản lý bán trú và Sổ bé ngoan của bé",
      "Theo dõi chỉ số BMI, Cân AI và lịch sử tăng trưởng sức khỏe trực quan",
      "Gửi Đơn xin nghỉ phép, Nhắc thuốc và xem Biểu phí thuận tiện",
    ],
  },
  {
    key: "h2school",
    badge: "Sản phẩm mở rộng · Ứng dụng Di động Chuyên biệt Mầm non",
    title: "Ứng dụng H2School Mầm Non",
    subtitle: "Ứng dụng di động chuyên biệt cho khối trường mầm non",
    description:
      "Ứng dụng di động thiết kế thân thiện riêng cho bậc Mầm non với luồng theo dõi biểu đồ tăng trưởng của trẻ, điểm danh giáo viên – học sinh, thực đơn và duyệt đơn nghỉ phép.",
    href: "/san-pham?detail=h2school",
    accent: "green" as const,
    mascot: "giraffe" as const,
    images: [
      "/assets/images/titkul/section-4/h2school/h2school-landing-01.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-02.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-03.png",
      "/assets/images/titkul/section-4/h2school/h2school-landing-04.png",
    ],
    highlights: [
      "Giao diện ấm áp thiết kế riêng cho lứa tuổi Mầm non",
      "Theo dõi tăng trưởng chiều cao – cân nặng và sinh hoạt hằng ngày của bé",
      "Hỗ trợ điểm danh giáo viên, duyệt đơn xin nghỉ và thông báo nhà trường",
    ],
  },
] as const;

export const PRESCHOOL_STAKEHOLDER_BENEFITS = [
  {
    key: "school",
    audience: "Nhà trường & Ban Giám Hiệu",
    title: "Điều hành nhẹ nhàng, nắm bắt toàn trường",
    colorHex: "#209CEE",
    bgSoft: "#E6F7FF",
    borderHex: "#5BC4FF",
    mascot: "bear" as const,
    productHref: "/san-pham?detail=website",
    productLabel: "Xem Website Mầm non",
    points: [
      "Theo dõi tổng quan điểm danh, đơn nghỉ phép và tiến độ sổ bé ngoan ngay trên một màn hình Dashboard.",
      "Quản lý thực đơn bán trú và biểu đồ phân bố dinh dưỡng BMI minh bạch theo từng khối lớp.",
      "Kết nối vào cơ sở dữ liệu dùng chung ngành Giáo dục và giảm tải tổng hợp sổ sách thủ công.",
    ],
  },
  {
    key: "teacher",
    audience: "Giáo viên & Bộ phận Bán trú",
    title: "Giảm việc giấy tờ, thêm giờ yêu thương trẻ",
    colorHex: "#E87A0C",
    bgSoft: "#FFF4DF",
    borderHex: "#FFB347",
    mascot: "rabbit" as const,
    productHref: "/san-pham?detail=website",
    productLabel: "Xem công cụ lớp học",
    points: [
      "Điểm danh học sinh, tiếp nhận đơn xin nghỉ phép và ghi chú nhắc thuốc từ phụ huynh rõ ràng.",
      "Cập nhật Sổ bé ngoan điện tử và danh sách sinh nhật học sinh theo tuần, theo tháng nhanh gọn.",
      "Phối hợp thực đơn hằng ngày liền mạch giữa bếp bán trú, giáo viên đứng lớp và gia đình.",
    ],
  },
  {
    key: "parent",
    audience: "Phụ huynh & Gia đình",
    title: "An tâm đồng hành cùng con mỗi ngày tại trường",
    colorHex: "#2EA358",
    bgSoft: "#E9FBE9",
    borderHex: "#6AD68B",
    mascot: "elephant" as const,
    productHref: "/san-pham?detail=miniapp",
    productLabel: "Xem Zalo MiniApp",
    points: [
      "Mở ngay trên Zalo bằng mã QR tại trường mà không cần cài đặt thêm ứng dụng mới.",
      "Xem thực đơn bán trú, trạng thái điểm danh, sổ bé ngoan và chỉ số sức khỏe BMI của bé mọi lúc.",
      "Gửi đơn xin nghỉ phép và dặn dò nhắc thuốc trực tiếp tới nhà trường chỉ trong vài chạm.",
    ],
  },
] as const;
