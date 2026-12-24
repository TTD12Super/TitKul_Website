(() => {
  const PRODUCTS = {
    website: {
      badge: "01 · DESKTOP WEB PLATFORM",
      title: "Website Quản Lý Trường Học",
      shortTitle: "Website Quản Lý",
      desc: "Trung tâm điều hành dành cho Ban Giám Hiệu, giáo viên và bộ phận bếp: phân tích dinh dưỡng BMI, thực đơn bán trú, sổ bé ngoan điện tử và điểm danh giáo viên – học sinh.",
      device: "desktop",
      metaTags: ["Trình duyệt Desktop", "Ban Giám Hiệu · Giáo Viên · Bếp", "Liên thông Mobile App"],
      overviewTitle: "Một cổng quản trị tập trung cho toàn bộ nhịp vận hành hàng ngày",
      overviewText: "Website Quản Lý Trường Học tập hợp các phân hệ cốt lõi vào một giao diện rõ ràng trên máy tính: từ màn hình đăng nhập phân quyền, bảng điều khiển tổng hợp chỉ số dinh dưỡng BMI, tiến độ hoàn thành sổ bé ngoan theo lớp, quản lý thực đơn bán trú cho đến nhật ký đơn xin nghỉ phép và điểm danh.",
      overviewSub: "Tất cả dữ liệu được cập nhật trên cùng một hệ thống giúp giảm thao tác nhập liệu lặp lại và hỗ trợ kết nối đồng bộ với các ứng dụng di động HDSchool, H2School và Zalo MiniApp. (Nội dung trong ảnh minh họa chỉ dùng để tham khảo bố cục.)",
      audience: [
        { role: "Ban Giám Hiệu", note: "Theo dõi tổng quan sức khỏe, tiến độ sổ bé ngoan, nhật ký hoạt động và duyệt đơn nhanh." },
        { role: "Giáo viên phụ trách lớp", note: "Điểm danh học sinh, cập nhật sổ bé ngoan theo tháng và nắm bắt đơn xin nghỉ của lớp." },
        { role: "Bộ phận bếp & bán trú", note: "Cấu hình thực đơn hàng ngày, cân đối khẩu phần và hỗ trợ truy xuất nguồn gốc thực phẩm." }
      ],
      capabilities: [
        { icon: "📊", title: "Dashboard tổng quan", desc: "Biểu đồ phân bố BMI theo khối, tiến độ nhập sổ bé ngoan từng lớp và hoạt động gần đây." },
        { icon: "🍽", title: "Thực đơn & bán trú", desc: "Quản lý thực đơn hàng ngày, công cụ bếp và liên kết theo dõi khẩu phần dinh dưỡng." },
        { icon: "📘", title: "Sổ bé ngoan điện tử", desc: "Theo dõi trạng thái hoàn thành của từng lớp (Đạt / Đang nhập / Chưa nộp) trực quan." },
        { icon: "✓", title: "Điểm danh GV & HS", desc: "Tách riêng luồng điểm danh giáo viên và học sinh kèm danh sách đơn xin nghỉ phép chờ duyệt." }
      ],
      highlights: [
        "Giao diện đăng nhập bảo mật và phân quyền theo từng vai trò trong nhà trường",
        "Bảng tổng hợp phân bố BMI toàn trường và so sánh theo từng khối lớp",
        "Theo dõi nhật ký thao tác mới nhất giúp minh bạch quá trình cập nhật dữ liệu",
        "Danh sách sinh nhật học sinh lọc nhanh theo Tuần hoặc Tháng",
        "Liên kết trực tiếp từ thẻ Đơn xin nghỉ phép sang trang duyệt đơn và điểm danh",
        "Đồng bộ hai chiều với ứng dụng phụ huynh HDSchool, H2School và MiniApp"
      ],
      benefits: [
        { title: "Dễ nhìn tổng thể", desc: "Tất cả cảnh báo quan trọng đều xuất hiện ngay trên trang dashboard chính." },
        { title: "Giảm việc giấy tờ", desc: "Thay thế tổng hợp thủ công bằng danh sách lọc và theo dõi trạng thái rõ ràng." },
        { title: "Phối hợp liền mạch", desc: "Kết nối Ban Giám Hiệu, giáo viên và bộ phận bếp trên cùng luồng dữ liệu." },
        { title: "Sẵn sàng mở rộng", desc: "Dễ dàng ghép nối thêm các phân hệ ứng dụng di động cho phụ huynh." }
      ],
      workflow: [
        { step: "01", title: "Khảo sát & phân quyền", desc: "Thiết lập tài khoản cho Ban Giám Hiệu, giáo viên và bộ phận bếp." },
        { step: "02", title: "Cập nhật dữ liệu lớp", desc: "Nhập danh sách học sinh, thực đơn và cấu hình năm học." },
        { step: "03", title: "Tập huấn đội ngũ", desc: "TITKUL hướng dẫn trực tiếp từng nghiệp vụ tại phòng họp nhà trường." },
        { step: "04", title: "Vận hành & đồng bộ", desc: "Theo dõi tiến độ hàng ngày và kết nối thông tin tới phụ huynh." }
      ],
      guides: [
        { label: "Hướng dẫn đăng nhập & phân quyền tài khoản" },
        { label: "Cách đọc biểu đồ phân bố BMI & tiến độ sổ bé ngoan" },
        { label: "Quy trình cấu hình thực đơn & duyệt đơn xin nghỉ phép" }
      ],
      faqs: [
        { q: "Website có cần cài đặt phần mềm riêng lên máy tính không?", a: "Không. Cổng quản lý vận hành trực tiếp trên trình duyệt web máy tính, thuận tiện truy cập tại trường hoặc từ xa theo phân quyền." },
        { q: "Dữ liệu trên Website có đồng bộ với ứng dụng phụ huynh không?", a: "Có. Khi giáo viên hoặc bộ phận bếp cập nhật điểm danh, thực đơn hay sổ bé ngoan, thông tin sẽ đồng bộ sang HDSchool, H2School hoặc MiniApp tùy gói triển khai." },
        { q: "Nhà trường có được tập huấn trước khi sử dụng không?", a: "Có. Đội ngũ TITKUL tổ chức buổi tập huấn trực tiếp tại trường để thầy cô nắm vững từng thao tác thực tế." }
      ],
      screens: [
        { label: "Website · Giao diện 01", src: "../../assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg" },
        { label: "Website · Giao diện 02", src: "../../assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-02.webp" },
        { label: "Website · Giao diện 03", src: "../../assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-04.webp" },
        { label: "Website · Giao diện 04", src: "../../assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-05.webp" },
        { label: "Website · Giao diện 05", src: "../../assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-06.jpeg" }
      ]
    },
    hdschool: {
      badge: "02 · MOBILE APP (TIỂU HỌC → THPT)",
      title: "Ứng dụng HDSchool",
      shortTitle: "HDSchool",
      desc: "Cổng kết nối gia đình và nhà trường theo thời gian thực: xem điểm danh hàng ngày, nộp & duyệt đơn nghỉ phép, bảng điểm định kỳ và trung tâm thông báo phân loại.",
      device: "phone",
      metaTags: ["Ứng dụng di động", "Phụ huynh · Học sinh · Giáo viên", "Đồng bộ cổng quản lý"],
      overviewTitle: "Cầu nối thông tin hàng ngày giữa gia đình và nhà trường",
      overviewText: "HDSchool tập trung vào trải nghiệm di động gọn gàng, giúp phụ huynh và học sinh nhanh chóng xem các tiện ích thiết yếu ngay từ màn hình chính: Nộp đơn nghỉ phép, Điểm danh hàng ngày, Báo bài trong tuần, Thực đơn trong tuần và Bảng điểm đánh giá định kỳ.",
      overviewSub: "Thanh điều hướng dưới cùng gồm 5 mục rõ ràng (Trang chủ, Bảng tin, Thông báo, Chat, Tài khoản) giúp mọi thành viên trong gia đình dễ dàng làm quen ngay lần đầu mở ứng dụng.",
      audience: [
        { role: "Phụ huynh học sinh", note: "Nắm bắt chuyên cần, thực đơn, bảng điểm và gửi đơn xin nghỉ phép ngay trên điện thoại." },
        { role: "Học sinh", note: "Xem báo bài trong tuần, lịch học và các bảng tin sự kiện của trường." },
        { role: "Giáo viên chủ nhiệm", note: "Theo dõi điểm danh lớp học, duyệt đơn nghỉ phép và gửi thông báo kịp thời." }
      ],
      capabilities: [
        { icon: "📝", title: "Nộp & duyệt đơn nghỉ", desc: "Phụ huynh tạo đơn nhanh trên app, giáo viên theo dõi và duyệt ngay trong luồng tập trung." },
        { icon: "📍", title: "Điểm danh hàng ngày", desc: "Cập nhật trạng thái có mặt, đi trễ hoặc vắng mặt rõ ràng theo ngày học." },
        { icon: "🔔", title: "Trung tâm thông báo", desc: "Hiển thị số lượng thông báo chưa đọc ngay trên tab bar để không bỏ lỡ tin quan trọng." },
        { icon: "📈", title: "Bảng điểm & báo bài", desc: "Theo dõi kết quả đánh giá định kỳ, báo bài và thực đơn tuần liền mạch." }
      ],
      highlights: [
        "Trang chủ phụ huynh hiển thị rõ thông tin học sinh, lớp và tên trường đang theo dõi",
        "4 lối tắt thao tác nhanh: Nộp đơn, Điểm danh, Báo bài và Thực đơn",
        "Khối Bảng tin sự kiện trường học nổi bật ngay trên màn hình đầu tiên",
        "Tab Thông báo có badge đếm tin mới giúp phụ huynh kiểm tra kịp thời",
        "Kênh Chat và mục Tài khoản tích hợp ngay trên thanh điều hướng dưới",
        "Hỗ trợ luồng duyệt đơn nghỉ phép đồng bộ với cổng quản lý nhà trường"
      ],
      benefits: [
        { title: "Nhanh & dễ dùng", desc: "Các nút thao tác lớn, nhãn tiếng Việt rõ ràng phù hợp mọi phụ huynh." },
        { title: "Không trôi tin nhắn", desc: "Thông báo quan trọng được tách riêng khỏi các nhóm chat thông thường." },
        { title: "Theo sát mỗi ngày", desc: "Dễ dàng kiểm tra điểm danh và thực đơn tuần của con chỉ với một chạm." },
        { title: "Liên thông nhà trường", desc: "Giảm thời gian xác nhận đơn nghỉ phép thủ công giữa phụ huynh và giáo viên." }
      ],
      workflow: [
        { step: "01", title: "Kích hoạt trường học", desc: "Nhà trường đồng bộ danh sách lớp và tài khoản liên kết." },
        { step: "02", title: "Cài đặt ứng dụng", desc: "Phụ huynh và giáo viên đăng nhập theo tài khoản được cấp." },
        { step: "03", title: "Hướng dẫn nhanh", desc: "Chia sẻ tài liệu sử dụng ngắn gọn cho từng lớp." },
        { step: "04", title: "Kết nối hàng ngày", desc: "Cập nhật điểm danh, đơn nghỉ phép và thông báo xuyên suốt năm học." }
      ],
      guides: [
        { label: "Hướng dẫn đăng nhập & quản lý tài khoản phụ huynh" },
        { label: "Cách nộp đơn xin nghỉ phép và theo dõi trạng thái duyệt" },
        { label: "Xem điểm danh hàng ngày, báo bài và trung tâm thông báo" }
      ],
      faqs: [
        { q: "HDSchool có khác gì so với H2School?", a: "Có. HDSchool hướng đến kết nối phụ huynh – học sinh – nhà trường ở khối phổ thông (báo bài, bảng điểm, điểm danh, thông báo), trong khi H2School được thiết kế thân thiện cho đặc thù mầm non (tăng trưởng, duyệt đơn, điểm danh giáo viên)." },
        { q: "Phụ huynh có theo dõi được thông báo chưa đọc không?", a: "Có. Ứng dụng hiển thị số lượng thông báo mới ngay trên thanh điều hướng dưới cùng." },
        { q: "Đơn nghỉ phép trên app có đến được giáo viên nhanh không?", a: "Đơn nghỉ phép được đẩy trực tiếp vào luồng duyệt đơn của giáo viên và đồng bộ với cổng quản lý." }
      ],
      screens: [
        { label: "HDSchool · Giao diện 01", src: "../../assets/images/titkul/section-4/hd-school/hd-school-01.jpeg" },
        { label: "HDSchool · Giao diện 02", src: "../../assets/images/titkul/section-4/hd-school/hd-school-02.webp" },
        { label: "HDSchool · Giao diện 03", src: "../../assets/images/titkul/section-4/hd-school/hd-school-03.webp" },
        { label: "HDSchool · Giao diện 04", src: "../../assets/images/titkul/section-4/hd-school/hd-school-04.webp" }
      ]
    },
    h2school: {
      badge: "03 · MOBILE APP (MẦM NON)",
      title: "Ứng dụng H2School",
      shortTitle: "H2School",
      desc: "Thiết kế thân thiện cho khối mầm non: theo dõi chỉ số tăng trưởng của trẻ, duyệt đơn nghỉ phép nhanh chóng và điểm danh giáo viên trực quan.",
      device: "phone",
      metaTags: ["Ứng dụng di động", "Chuyên biệt khối Mầm non", "Tăng trưởng · Nghỉ phép · Điểm danh"],
      overviewTitle: "Trải nghiệm ấm áp, thân thiện dành riêng cho nhà trường mầm non",
      overviewText: "H2School mang ngôn ngữ hình ảnh tươi sáng, gần gũi với phụ huynh và cô giáo mầm non. Ứng dụng tách rõ luồng nghiệp vụ giữa màn hình phụ huynh (theo dõi hành trình phát triển của bé, gửi đơn nghỉ phép) và luồng quản lý giáo viên (duyệt đơn, điểm danh giáo viên).",
      overviewSub: "Tất cả thông tin gắn kết chặt chẽ với Website Quản Lý Trường Học để nhà trường theo dõi đồng bộ toàn bộ hoạt động chăm sóc và nuôi dưỡng trẻ.",
      audience: [
        { role: "Phụ huynh mầm non", note: "Yên tâm theo dõi chỉ số tăng trưởng của bé và chủ động gửi đơn xin nghỉ." },
        { role: "Giáo viên mầm non", note: "Thực hiện điểm danh và tiếp nhận duyệt đơn nghỉ phép thuận tiện ngay trên điện thoại." },
        { role: "Ban Giám Hiệu mầm non", note: "Nắm bắt nhịp chuyên cần giáo viên và phối hợp sát sao cùng gia đình." }
      ],
      capabilities: [
        { icon: "🌱", title: "Theo dõi tăng trưởng", desc: "Lưu trữ và hiển thị thông tin chiều cao, cân nặng và quá trình phát triển của bé." },
        { icon: "📨", title: "Duyệt đơn nghỉ phép", desc: "Quy trình nộp và xét duyệt đơn nghỉ rõ ràng, giúp cập nhật sĩ số lớp chính xác." },
        { icon: "👩‍🏫", title: "Điểm danh giáo viên", desc: "Hỗ trợ ghi nhận chuyên cần giáo viên thuận tiện ngay trên thiết bị di động." },
        { icon: "🎨", title: "Giao diện thân thiện", desc: "Phong cách minh họa vui tươi, dễ nhận diện riêng biệt với ứng dụng HDSchool." }
      ],
      highlights: [
        "Nhận diện thương hiệu H2School tươi sáng, gần gũi với môi trường mầm non",
        "Trang chủ phụ huynh bố trí trực quan các tiện ích chăm sóc bé hàng ngày",
        "Phân hệ theo dõi tăng trưởng giúp gia đình nhìn rõ sự thay đổi qua từng giai đoạn",
        "Luồng duyệt đơn nghỉ phép gọn nhẹ, giảm sai lệch sĩ số ăn bán trú",
        "Hỗ trợ điểm danh giáo viên trực tiếp trên ứng dụng di động",
        "Kết nối liền mạch với dữ liệu từ Website Quản Lý Trường Học"
      ],
      benefits: [
        { title: "Gần gũi phụ huynh", desc: "Ngôn ngữ hình ảnh thân thiện tạo cảm giác an tâm cho gia đình trẻ nhỏ." },
        { title: "Tiết kiệm thời gian", desc: "Cô giáo duyệt đơn và điểm danh ngay trên di động khi bận đón trả trẻ." },
        { title: "Lưu trữ xuyên suốt", desc: "Hồ sơ tăng trưởng của bé được ghi nhận đều đặn trên hệ thống số." },
        { title: "Tách biệt rõ vai trò", desc: "Mỗi nhóm người dùng chỉ thấy đúng chức năng cần thiết cho mình." }
      ],
      workflow: [
        { step: "01", title: "Thiết lập khối lớp", desc: "Khởi tạo nhóm Nhà trẻ, Mầm, Chồi, Lá theo cấu trúc trường." },
        { step: "02", title: "Kết nối phụ huynh", desc: "Gửi hướng dẫn đăng nhập và giới thiệu ứng dụng cho phụ huynh." },
        { step: "03", title: "Tập huấn giáo viên", desc: "Hướng dẫn trực tiếp thao tác duyệt đơn và điểm danh giáo viên." },
        { step: "04", title: "Đồng hành hàng tháng", desc: "Cập nhật tăng trưởng định kỳ và phối hợp chăm sóc trẻ." }
      ],
      guides: [
        { label: "Hướng dẫn phụ huynh theo dõi chỉ số tăng trưởng của bé" },
        { label: "Quy trình giáo viên duyệt đơn nghỉ phép trên H2School" },
        { label: "Hướng dẫn điểm danh giáo viên trên điện thoại" }
      ],
      faqs: [
        { q: "Trường mầm non có thể dùng song song H2School và Website Quản Lý không?", a: "Có. Đây là cặp giải pháp bổ trợ trực tiếp cho nhau: Website dành cho BGH/bếp/tổng hợp, còn H2School tối ưu thao tác nhanh trên điện thoại." },
        { q: "H2School có tách riêng khỏi HDSchool không?", a: "Có. Hai ứng dụng có bộ nhận diện, hình ảnh và luồng màn hình riêng biệt theo đúng đối tượng cấp học." },
        { q: "Có thể kết hợp thêm Zalo MiniApp cho phụ huynh không?", a: "Hoàn toàn được. Nhà trường có thể triển khai thêm MiniApp để phụ huynh tra cứu nhanh ngay trong Zalo." }
      ],
      screens: [
        { label: "Thương hiệu", src: "../../docs/antigravity-reference/all-user-images/H2School/01-brand-phone.png" },
        { label: "Trang chủ", src: "../../docs/antigravity-reference/all-user-images/H2School/02-parent-home.png" },
        { label: "Tăng trưởng", src: "../../docs/antigravity-reference/all-user-images/H2School/03-growth-tracking.png" },
        { label: "Nghỉ phép", src: "../../docs/antigravity-reference/all-user-images/H2School/04-leave-approval.png" },
        { label: "Điểm danh GV", src: "../../docs/antigravity-reference/all-user-images/H2School/05-teacher-attendance.png" }
      ]
    },
    miniapp: {
      badge: "04 · ZALO MINIAPP (ZERO INSTALL)",
      title: "TITKUL Zalo MiniApp",
      shortTitle: "MiniApp",
      desc: "Không cần cài đặt ứng dụng riêng — phụ huynh mở ngay trong Zalo để xem sổ bé ngoan, thực đơn tuần và biểu đồ tăng trưởng BMI của bé.",
      device: "phone",
      metaTags: ["Mở ngay trên Zalo", "Không cần cài thêm app", "Kết nối Zalo OA nhà trường"],
      overviewTitle: "Tiện ích học đường ngay trong ứng dụng Zalo quen thuộc",
      overviewText: "TITKUL MiniApp giúp xóa bỏ rào cản cài đặt ứng dụng mới đối với phụ huynh. Chỉ cần mở Zalo và bấm Quan tâm OA của nhà trường, gia đình đã có thể truy cập nhanh các chức năng: Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí, Cân AI, Quản lý bán trú và Nhắc thuốc.",
      overviewSub: "Tất cả thông tin hiển thị theo tên trường và hồ sơ học sinh đang theo dõi, đồng bộ với hệ thống quản lý của nhà trường.",
      audience: [
        { role: "Phụ huynh bận rộn", note: "Mở ngay trên Zalo sẵn có, không tốn dung lượng tải thêm ứng dụng riêng." },
        { role: "Nhà trường mầm non", note: "Tăng tỷ lệ phụ huynh tiếp cận thông báo thực đơn, sổ bé ngoan và điểm danh." },
        { role: "Bộ phận chăm sóc phụ huynh", note: "Kết hợp trực tiếp nút Quan tâm OA để gửi thông tin đồng bộ." }
      ],
      capabilities: [
        { icon: "⚡", title: "Lưới tiện ích 9 ô", desc: "Truy cập nhanh Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí..." },
        { icon: "🍽", title: "Thực đơn theo tuần", desc: "Phụ huynh xem trước món ăn của bé từng ngày rõ ràng, minh bạch." },
        { icon: "⭐", title: "Sổ bé ngoan số hóa", desc: "Xem nhận xét và đánh giá định kỳ của cô giáo ngay trên điện thoại." },
        { icon: "📐", title: "Biểu đồ tăng trưởng", desc: "Theo dõi trực quan các mốc cân nặng, chiều cao và chỉ số BMI của trẻ." }
      ],
      highlights: [
        "Không cần tải ứng dụng từ App Store hay Google Play — mở trực tiếp trong Zalo",
        "Hiển thị trạng thái bữa sáng và bán trú của bé ngay trên thẻ thông tin đầu trang",
        "Tích hợp nút Quan tâm OA giúp nhà trường xây dựng kênh thông báo chính thức",
        "Biểu tượng màu sắc rõ ràng cho từng chức năng: nghỉ phép, thực đơn, sổ bé ngoan, nhắc thuốc",
        "Xem trực quan Thực đơn tuần và Biểu đồ tăng trưởng ngay trong MiniApp",
        "Đồng bộ trực tiếp với Website Quản Lý Trường Học"
      ],
      benefits: [
        { title: "Tỷ lệ sử dụng cao", desc: "Hầu hết phụ huynh Việt Nam đều đã có sẵn Zalo trên điện thoại." },
        { title: "Không tốn bộ nhớ", desc: "Chạy nhẹ nhàng bên trong Zalo mà không cần cập nhật app thủ công." },
        { title: "Thông tin minh bạch", desc: "Hiển thị rõ trạng thái ăn sáng, bán trú, thực đơn và sức khỏe của bé." },
        { title: "Triển khai gọn nhẹ", desc: "Phụ huynh chỉ cần quét mã QR tại trường để mở và kết nối ngay." }
      ],
      workflow: [
        { step: "01", title: "Kết nối Zalo OA", desc: "Liên kết MiniApp với kênh thông tin chính thức của nhà trường." },
        { step: "02", title: "Tạo mã QR truy cập", desc: "Đặt mã QR tại cổng trường hoặc bảng tin để phụ huynh quét mở nhanh." },
        { step: "03", title: "Phụ huynh xác nhận", desc: "Chọn Quan tâm OA và kết nối hồ sơ học sinh đang theo học." },
        { step: "04", title: "Tra cứu mỗi ngày", desc: "Xem thực đơn, điểm danh, sổ bé ngoan và biểu đồ BMI bất cứ lúc nào." }
      ],
      guides: [
        { label: "Cách quét QR mở MiniApp và bấm Quan tâm OA nhà trường" },
        { label: "Hướng dẫn xem thực đơn tuần & sổ bé ngoan trên Zalo" },
        { label: "Cách theo dõi biểu đồ tăng trưởng & gửi đơn nghỉ phép" }
      ],
      faqs: [
        { q: "Phụ huynh có phải tải thêm ứng dụng từ cửa hàng không?", a: "Không. MiniApp mở trực tiếp ngay bên trong Zalo khi phụ huynh quét mã QR hoặc bấm đường dẫn từ Zalo OA của trường." },
        { q: "MiniApp hiển thị được những tiện ích nào?", a: "Theo giao diện thực tế, MiniApp hỗ trợ Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí, Cân AI, Quản lý bán trú và Nhắc thuốc." },
        { q: "Dữ liệu thực đơn và sổ bé ngoan lấy từ đâu?", a: "Dữ liệu được đồng bộ trực tiếp từ hệ thống Website Quản Lý Trường Học do nhà trường và giáo viên cập nhật." }
      ],
      screens: [
        { label: "MiniApp · Giao diện 01", src: "../../assets/images/titkul/section-4/miniapp/miniapp-new-01.webp" },
        { label: "MiniApp · Giao diện 02", src: "../../assets/images/titkul/section-4/miniapp/miniapp-new-02.png" },
        { label: "MiniApp · Giao diện 03", src: "../../assets/images/titkul/section-4/miniapp/miniapp-new-03.png" },
        { label: "MiniApp · Giao diện 04", src: "../../assets/images/titkul/section-4/miniapp/miniapp-new-04.png" }
      ]
    }
  };

  const COVERFLOW_SLIDES = [
    { tag: "Website Quản Lý", title: "Giao diện Website quản lý", desc: "Các màn hình quản trị trên Website TITKUL.", src: "../../assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg" },
    { tag: "HDSchool App", title: "Cổng Kết Nối Phụ Huynh", desc: "Điểm danh hàng ngày, bảng điểm và trung tâm thông báo.", src: "../../assets/images/titkul/section-4/hd-school/hd-school-01.jpeg" },
    { tag: "H2School App", title: "Theo Dõi Tăng Trưởng Mầm Non", desc: "Biểu đồ chiều cao, cân nặng và duyệt đơn nghỉ phép.", src: "../../docs/antigravity-reference/all-user-images/H2School/03-growth-tracking.png" },
    { tag: "Zalo MiniApp", title: "Tiện Ích Không Cần Cài Đặt", desc: "Mở ngay trên Zalo: sổ bé ngoan, thực đơn tuần.", src: "../../assets/images/titkul/section-4/miniapp/miniapp-new-01.webp" },
    { tag: "Offline Thực Tế", title: "Ngày Hội Chuyển Đổi Số · 10/10/2026", desc: "TITKUL tham gia và đồng hành tại Phường An Hội Tây, TP.HCM.", src: "../../assets/images/titkul/practical/digital-transformation-event.png" },
    { tag: "Offline Thực Tế", title: "Tập Huấn Giáo Viên Trực Tiếp", desc: "Hướng dẫn trực tiếp cùng tập thể thầy cô tại trường.", src: "../../assets/images/titkul/practical/school-training.png" }
  ];

  // =========================================================================
  // 1. VIEW SWITCHER & NAVIGATION
  // =========================================================================
  const views = document.querySelectorAll("[data-view]");
  const tabs = document.querySelectorAll("[data-view-target]");
  const links = document.querySelectorAll("[data-view-link]");
  const mobileDrawer = document.getElementById("mobileDrawer");
  const burgerBtn = document.getElementById("burgerBtn");
  const stage = document.getElementById("protoStage");

  function switchView(target) {
    views.forEach((v) => v.classList.toggle("is-active", v.dataset.view === target));
    tabs.forEach((t) => {
      const active = t.dataset.viewTarget === target;
      t.classList.toggle("bg-tk-blue", active);
      t.classList.toggle("text-white", active);
      t.classList.toggle("font-bold", active);
      t.classList.toggle("text-tk-muted", !active);
      t.classList.toggle("border", !active);
      t.classList.toggle("border-tk-line", !active);
    });
    if (mobileDrawer) mobileDrawer.classList.add("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
    setTimeout(observeReveals, 80);
  }

  tabs.forEach((b) => b.addEventListener("click", () => switchView(b.dataset.viewTarget)));
  links.forEach((a) => a.addEventListener("click", (e) => {
    const target = a.dataset.viewLink;
    if (!target) return;
    e.preventDefault();
    switchView(target);
  }));

  document.querySelectorAll("[data-product-jump]").forEach((btn) => {
    btn.addEventListener("click", () => {
      renderProductDetail(btn.dataset.productJump);
      switchView("product-detail");
    });
  });

  burgerBtn?.addEventListener("click", () => mobileDrawer?.classList.toggle("hidden"));

  // Viewport 390px simulator
  const btnViewport = document.getElementById("btnViewport");
  btnViewport?.addEventListener("click", () => {
    const isMob = stage.classList.toggle("is-mobile");
    btnViewport.classList.toggle("bg-tk-blue", isMob);
    btnViewport.classList.toggle("text-white", isMob);
    btnViewport.classList.toggle("border-tk-blue", isMob);
    btnViewport.textContent = isMob ? "Desktop 1440px" : "Mobile 390px";
  });

  // Empty State toggle
  const btnEmpty = document.getElementById("btnEmpty");
  btnEmpty?.addEventListener("click", () => {
    const empty = btnEmpty.classList.toggle("bg-tk-red");
    btnEmpty.classList.toggle("text-white", empty);
    btnEmpty.classList.toggle("border-tk-red", empty);
    document.querySelectorAll(".data-content").forEach((el) => el.classList.toggle("hidden", empty));
    document.querySelectorAll(".data-empty").forEach((el) => el.classList.toggle("hidden", !empty));
  });

  // =========================================================================
  // 2. PRODUCT DETAIL SWITCHER (ALL 4 PRODUCTS & 20 SCREENS)
  // =========================================================================
  const detailTabs = document.querySelectorAll("#detailProductTabs .detail-tab");
  function renderProductDetail(key) {
    const p = PRODUCTS[key] || PRODUCTS.website;
    detailTabs.forEach((t) => {
      const act = t.dataset.detailKey === key;
      t.classList.toggle("bg-tk-blue", act);
      t.classList.toggle("text-white", act);
      t.classList.toggle("bg-tk-mist", !act);
      t.classList.toggle("text-tk-navy", !act);
      t.classList.toggle("border", !act);
      t.classList.toggle("border-tk-line", !act);
    });
    const badgeEl = document.getElementById("detailBadge");
    const titleEl = document.getElementById("detailTitle");
    const descEl = document.getElementById("detailDesc");
    const heroMedia = document.getElementById("detailHeroMedia");
    const gal = document.getElementById("detailGallery");
    if (!badgeEl || !heroMedia || !gal) return;

    badgeEl.textContent = p.badge;
    titleEl.textContent = p.title;
    descEl.textContent = p.desc;

    if (p.device === "desktop") {
      heroMedia.innerHTML = `<div class="tk-beam-card w-full max-w-[540px] shadow-[0_24px_60px_rgba(7,27,67,0.12)]"><div class="rounded-[18px] overflow-hidden bg-white p-2"><div class="px-3 py-1.5 mb-2 bg-tk-mist rounded-lg flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-tk-red"></span><span class="w-2 h-2 rounded-full bg-amber-400"></span><span class="w-2 h-2 rounded-full bg-emerald-400"></span><span class="ml-2 text-[10px] font-semibold text-tk-muted">${p.title}</span></div><img src="${p.screens[0].src}" alt="${p.title}" class="w-full h-[270px] object-cover object-top rounded-xl"></div></div>`;
    } else {
      heroMedia.innerHTML = `<div class="flex items-center justify-center gap-4">
        <div class="p-1.5 rounded-[26px] bg-white border border-tk-line shadow-xl -rotate-3 hover:rotate-0 transition-transform duration-500"><img src="${p.screens[0].src}" alt="${p.title}" class="h-[310px] w-auto rounded-[20px]"></div>
        ${p.screens[1] ? `<div class="p-1.5 rounded-[26px] bg-white border border-tk-line shadow-xl rotate-3 hover:rotate-0 transition-transform duration-500 hidden sm:block"><img src="${p.screens[1].src}" alt="${p.title}" class="h-[280px] w-auto rounded-[20px]"></div>` : ""}
      </div>`;
    }

    // Meta tags
    const metaTagsEl = document.getElementById("detailMetaTags");
    if (metaTagsEl) {
      metaTagsEl.innerHTML = (p.metaTags || []).map((tag) =>
        `<span class="px-3 py-1 rounded-full bg-white border border-tk-line text-xs font-semibold text-tk-navy">${tag}</span>`
      ).join("");
    }

    // Overview & Audience
    const ovTitle = document.getElementById("detailOverviewTitle");
    const ovText = document.getElementById("detailOverviewText");
    const ovSub = document.getElementById("detailOverviewSub");
    const audEl = document.getElementById("detailAudience");
    if (ovTitle) ovTitle.textContent = p.overviewTitle || p.title;
    if (ovText) ovText.textContent = p.overviewText || p.desc;
    if (ovSub) ovSub.textContent = p.overviewSub || "";
    if (audEl) {
      audEl.innerHTML = (p.audience || []).map((a, idx) => `
        <div class="p-4 rounded-2xl bg-white border border-tk-line flex gap-3.5 items-start">
          <span class="w-8 h-8 shrink-0 rounded-full ${idx % 2 === 0 ? "bg-tk-blue-soft text-tk-blue" : "bg-tk-red-soft text-tk-red"} font-extrabold text-xs grid place-items-center">0${idx + 1}</span>
          <div><h3 class="text-sm font-extrabold text-tk-navy">${a.role}</h3><p class="text-xs text-tk-muted mt-0.5 leading-relaxed">${a.note}</p></div>
        </div>
      `).join("");
    }

    // Core Capabilities ($chucnang_items)
    const capEl = document.getElementById("detailCapabilities");
    if (capEl) {
      capEl.innerHTML = (p.capabilities || []).map((c, idx) => `
        <article class="group p-6 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-lg transition-all hover:-translate-y-1 flex flex-col">
          <div class="flex items-center justify-between mb-4">
            <span class="w-11 h-11 rounded-xl ${idx % 2 === 0 ? "bg-tk-blue-soft text-tk-blue" : "bg-tk-red-soft text-tk-red"} grid place-items-center text-xl group-hover:rotate-[360deg] transition-transform duration-700">${c.icon}</span>
            <span class="text-[11px] font-bold text-slate-400">0${idx + 1}</span>
          </div>
          <h3 class="text-base font-extrabold text-tk-navy mb-2">${c.title}</h3>
          <p class="text-xs text-tk-muted leading-relaxed">${c.desc}</p>
        </article>
      `).join("");
    }

    // Screen Gallery ($hinhanhsp / tk_site_demo_images)
    gal.innerHTML = p.screens.map((s, i) => `
      <figure data-lightbox="${s.src}" data-caption="${p.title} — ${s.label}" class="cursor-zoom-in rounded-2xl border border-tk-line bg-white overflow-hidden shadow-sm hover:shadow-xl transition group">
        <div class="h-64 bg-tk-mist p-4 flex items-center justify-center overflow-hidden">
          <img src="${s.src}" alt="${s.label}" class="h-full w-auto max-w-full object-contain rounded-lg shadow group-hover:scale-105 transition-transform duration-500">
        </div>
        <figcaption class="px-5 py-3.5 border-t border-tk-line flex items-center justify-between text-xs font-bold text-tk-navy">
          <span>${s.label}</span><span class="text-tk-blue">0${i + 1}</span>
        </figcaption>
      </figure>
    `).join("");

    // Highlights ($tinhnangsp_items)
    const hlHeading = document.getElementById("detailHighlightHeading");
    const hlEl = document.getElementById("detailHighlights");
    if (hlHeading) hlHeading.textContent = `${p.title}, theo cách tiện dụng`;
    if (hlEl) {
      hlEl.innerHTML = (p.highlights || []).map((h, i) => `
        <div class="flex items-start gap-4 py-5 border-b border-tk-line">
          <span class="text-xs font-extrabold ${i % 2 === 0 ? "text-tk-blue" : "text-tk-red"} pt-0.5 shrink-0">0${i + 1}</span>
          <strong class="text-sm font-bold text-tk-navy leading-relaxed">${h}</strong>
        </div>
      `).join("");
    }

    // Benefits ($loiich_items)
    const benEl = document.getElementById("detailBenefits");
    const benMedia = document.getElementById("detailBenefitMedia");
    if (benEl) {
      benEl.innerHTML = (p.benefits || []).map((b, i) => `
        <div class="p-5 rounded-2xl bg-white border border-tk-line space-y-1.5">
          <span class="text-[10px] font-bold uppercase tracking-widest ${i % 2 === 0 ? "text-tk-blue" : "text-tk-red"}">0${i + 1}</span>
          <h3 class="text-sm font-extrabold text-tk-navy">${b.title}</h3>
          <p class="text-xs text-tk-muted leading-relaxed">${b.desc}</p>
        </div>
      `).join("");
    }
    if (benMedia) {
      const featureScreen = p.screens[1] || p.screens[0];
      benMedia.innerHTML = `<div class="tk-beam-card shadow-lg ${p.device === "desktop" ? "w-full max-w-[520px]" : "max-w-[260px]"}">
        <div class="rounded-[18px] bg-white p-2.5 overflow-hidden">
          <img src="${featureScreen.src}" alt="${p.title} — ${featureScreen.label}" class="w-full ${p.device === "desktop" ? "h-[300px] object-cover object-top" : "h-[380px] object-contain bg-tk-mist"} rounded-xl">
        </div>
      </div>`;
    }

    // Workflow
    const wfEl = document.getElementById("detailWorkflow");
    if (wfEl) {
      wfEl.innerHTML = (p.workflow || []).map((w, i) => `
        <div class="p-6 rounded-2xl bg-white border border-tk-line space-y-3">
          <span class="w-10 h-10 rounded-full ${i % 2 === 0 ? "bg-tk-blue-soft text-tk-blue" : "bg-tk-red-soft text-tk-red"} font-extrabold text-xs grid place-items-center">${w.step}</span>
          <h3 class="text-base font-extrabold text-tk-navy">${w.title}</h3>
          <p class="text-xs text-tk-muted leading-relaxed">${w.desc}</p>
        </div>
      `).join("");
    }

    // Guides ($hdsd_article)
    const gEl = document.getElementById("detailGuides");
    if (gEl) {
      gEl.innerHTML = (p.guides || []).map((g, i) => `
        <a href="#news" data-view-link="news" class="group flex items-center gap-4 p-4 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-md transition">
          <span class="w-10 h-10 shrink-0 rounded-xl bg-tk-blue-soft text-tk-blue font-extrabold text-xs grid place-items-center">0${i + 1}</span>
          <span class="flex-1 min-w-0">
            <small class="block text-[10px] font-bold uppercase tracking-widest text-tk-muted">Hướng dẫn</small>
            <strong class="block text-sm font-bold text-tk-navy group-hover:text-tk-blue transition truncate">${g.label}</strong>
          </span>
          <span class="text-tk-red font-bold group-hover:translate-x-1 transition-transform">→</span>
        </a>
      `).join("");
      gEl.querySelectorAll("[data-view-link]").forEach((a) => a.addEventListener("click", (e) => {
        e.preventDefault();
        switchView(a.dataset.viewLink);
      }));
    }

    // Videos ($video_sp)
    const vEl = document.getElementById("detailVideos");
    if (vEl) {
      const vidScreens = p.screens.slice(0, 2);
      vEl.innerHTML = vidScreens.map((vs, i) => `
        <button type="button" data-video-title="Hướng dẫn ${p.shortTitle}: ${vs.label}" data-video-img="${vs.src}" class="tk-detail-vid text-left rounded-2xl overflow-hidden border border-tk-line bg-white hover:shadow-lg transition cursor-pointer group">
          <div class="relative aspect-video bg-tk-mist overflow-hidden">
            <img src="${vs.src}" alt="${vs.label}" class="w-full h-full object-cover object-top opacity-90 group-hover:scale-105 transition">
            <span class="absolute inset-0 grid place-items-center bg-black/15"><span class="w-11 h-11 rounded-full bg-tk-red text-white grid place-items-center shadow">▶</span></span>
          </div>
          <div class="p-3.5"><span class="text-[10px] font-bold uppercase text-tk-blue">Video 0${i + 1}</span><p class="text-xs font-extrabold text-tk-navy mt-0.5 truncate">${vs.label}</p></div>
        </button>
      `).join("");
      vEl.querySelectorAll(".tk-detail-vid").forEach((btn) => {
        btn.addEventListener("click", () => {
          vidImg.src = btn.dataset.videoImg;
          vidTitle.textContent = btn.dataset.videoTitle;
          vidModal.classList.remove("hidden");
          vidModal.classList.add("flex");
        });
      });
    }

    // FAQs Accordion
    const faqEl = document.getElementById("detailFaqs");
    if (faqEl) {
      faqEl.innerHTML = (p.faqs || []).map((f, i) => `
        <div class="rounded-2xl border border-tk-line bg-white overflow-hidden">
          <button type="button" class="tk-faq-btn w-full px-6 py-4 text-left flex items-center justify-between gap-4 cursor-pointer hover:bg-tk-mist/60 transition" aria-expanded="${i === 0 ? "true" : "false"}">
            <span class="text-sm font-extrabold text-tk-navy">${f.q}</span>
            <span class="tk-faq-icon shrink-0 w-7 h-7 rounded-full bg-tk-blue-soft text-tk-blue grid place-items-center text-sm font-bold transition-transform">${i === 0 ? "−" : "+"}</span>
          </button>
          <div class="tk-faq-body px-6 pb-5 text-sm text-tk-muted leading-relaxed ${i === 0 ? "" : "hidden"}">${f.a}</div>
        </div>
      `).join("");
      faqEl.querySelectorAll(".tk-faq-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const body = btn.nextElementSibling;
          const icon = btn.querySelector(".tk-faq-icon");
          const isOpen = !body.classList.contains("hidden");
          body.classList.toggle("hidden", isOpen);
          btn.setAttribute("aria-expanded", String(!isOpen));
          icon.textContent = isOpen ? "+" : "−";
        });
      });
    }

    // Related Products ($product)
    const relEl = document.getElementById("detailRelated");
    if (relEl) {
      const others = Object.keys(PRODUCTS).filter((k) => k !== key);
      relEl.innerHTML = others.map((ok) => {
        const op = PRODUCTS[ok];
        return `
          <button type="button" data-rel-key="${ok}" class="group text-left p-5 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-lg transition cursor-pointer flex flex-col">
            <div class="h-44 rounded-xl bg-tk-mist border border-slate-100 p-3 flex items-center justify-center mb-4 overflow-hidden">
              <img src="${op.screens[0].src}" alt="${op.title}" class="h-full w-auto object-contain rounded-lg group-hover:scale-105 transition-transform duration-500">
            </div>
            <span class="text-[10px] font-bold uppercase tracking-widest text-tk-blue">${op.badge.split("·")[1]?.trim() || "TITKUL"}</span>
            <h3 class="text-lg font-extrabold text-tk-navy mt-1">${op.title}</h3>
            <span class="mt-3 text-xs font-bold text-tk-blue group-hover:text-tk-red transition">Xem trang giới thiệu →</span>
          </button>
        `;
      }).join("");
      relEl.querySelectorAll("[data-rel-key]").forEach((b) => {
        b.addEventListener("click", () => {
          renderProductDetail(b.dataset.relKey);
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
      });
    }

    // CTA title
    const ctaTitle = document.getElementById("detailCtaTitle");
    if (ctaTitle) ctaTitle.textContent = `Trải nghiệm ${p.title} cùng đội ngũ TITKUL`;
  }
  detailTabs.forEach((t) => t.addEventListener("click", () => renderProductDetail(t.dataset.detailKey)));
  renderProductDetail("website");

  // =========================================================================
  // 3. 3D COVERFLOW CAROUSEL MODAL (Light White Card Style)
  // =========================================================================
  const cfOverlay = document.getElementById("tkFeatOverlay");
  const cfStage = document.getElementById("cfStage");
  const cfDots = document.getElementById("cfDots");
  let cfIndex = 0;

  if (cfStage && cfDots) {
    cfStage.innerHTML = COVERFLOW_SLIDES.map((s, i) => `
      <div class="tk-cf-slide rounded-3xl overflow-hidden bg-white border border-tk-line shadow-[0_24px_70px_rgba(7,27,67,0.22)]" data-cf-idx="${i}">
        <div class="px-5 py-3.5 flex items-center justify-between border-b border-tk-line">
          <span class="text-[11px] font-bold uppercase tracking-widest text-tk-blue">${s.tag}</span>
          <span class="text-xs font-bold text-tk-muted">0${i + 1} / 0${COVERFLOW_SLIDES.length}</span>
        </div>
        <div class="p-4 flex items-center justify-center bg-tk-mist h-[240px] sm:h-[280px]">
          <img src="${s.src}" alt="${s.title}" class="max-h-full w-auto max-w-full object-contain rounded-xl shadow">
        </div>
        <div class="p-4 sm:p-5 text-center">
          <h3 class="text-lg font-extrabold text-tk-navy">${s.title}</h3>
          <p class="text-xs text-tk-muted mt-1">${s.desc}</p>
        </div>
      </div>
    `).join("");

    cfDots.innerHTML = COVERFLOW_SLIDES.map((_, i) =>
      `<button type="button" data-cf-dot="${i}" class="w-2.5 h-2.5 rounded-full bg-white/50 transition-all cursor-pointer"></button>`
    ).join("");
  }

  function updateCoverflow(idx) {
    const total = COVERFLOW_SLIDES.length;
    cfIndex = (idx + total) % total;
    const prev = (cfIndex - 1 + total) % total;
    const next = (cfIndex + 1) % total;
    cfStage?.querySelectorAll(".tk-cf-slide").forEach((el, i) => {
      el.classList.remove("is-active", "is-prev", "is-next");
      if (i === cfIndex) el.classList.add("is-active");
      else if (i === prev) el.classList.add("is-prev");
      else if (i === next) el.classList.add("is-next");
    });
    cfDots?.querySelectorAll("button").forEach((dot, i) => {
      dot.className = "h-2.5 rounded-full transition-all cursor-pointer " +
        (i === cfIndex ? "w-8 bg-tk-red" : "w-2.5 bg-white/55 hover:bg-white");
    });
  }

  function openCoverflow(start = 0) {
    cfOverlay?.classList.remove("hidden");
    cfOverlay?.classList.add("flex");
    updateCoverflow(start);
  }
  function closeCoverflow() {
    cfOverlay?.classList.add("hidden");
    cfOverlay?.classList.remove("flex");
  }

  document.getElementById("btnOpenCoverflow")?.addEventListener("click", () => openCoverflow(0));
  document.getElementById("heroOpenCoverflow")?.addEventListener("click", () => openCoverflow(0));
  document.querySelectorAll("[data-open-cf]").forEach((b) =>
    b.addEventListener("click", () => openCoverflow(parseInt(b.dataset.openCf, 10) || 0))
  );
  document.getElementById("cfClose")?.addEventListener("click", closeCoverflow);
  document.getElementById("cfPrev")?.addEventListener("click", () => updateCoverflow(cfIndex - 1));
  document.getElementById("cfNext")?.addEventListener("click", () => updateCoverflow(cfIndex + 1));
  cfDots?.querySelectorAll("button").forEach((dot) =>
    dot.addEventListener("click", () => updateCoverflow(parseInt(dot.dataset.cfDot, 10)))
  );
  cfStage?.addEventListener("click", (e) => {
    const slide = e.target.closest(".tk-cf-slide");
    if (slide && (slide.classList.contains("is-prev") || slide.classList.contains("is-next"))) {
      updateCoverflow(parseInt(slide.dataset.cfIdx, 10));
    }
  });

  // =========================================================================
  // 4. OFFLINE PHOTO LIGHTBOX MODAL (Case Study / About / Product Gallery)
  // =========================================================================
  const photoModal = document.getElementById("tkPhotoModal");
  const photoImg = document.getElementById("photoImg");
  const photoCaption = document.getElementById("photoCaption");

  document.addEventListener("click", (e) => {
    const trigger = e.target.closest("[data-lightbox]");
    if (!trigger) return;
    photoImg.src = trigger.dataset.lightbox;
    photoImg.alt = trigger.dataset.caption || "Ảnh thực tế TITKUL";
    photoCaption.textContent = trigger.dataset.caption || "";
    photoModal.classList.remove("hidden");
    photoModal.classList.add("flex");
  });
  function closePhotoModal() {
    photoModal?.classList.add("hidden");
    photoModal?.classList.remove("flex");
  }
  document.getElementById("photoClose")?.addEventListener("click", closePhotoModal);
  photoModal?.addEventListener("click", (e) => { if (e.target === photoModal) closePhotoModal(); });

  // =========================================================================
  // 5. VIDEO LIGHTBOX MODAL
  // =========================================================================
  const vidModal = document.getElementById("tkVideoModal");
  const vidImg = document.getElementById("vidImg");
  const vidTitle = document.getElementById("vidTitle");
  document.querySelectorAll(".tk-video-trigger").forEach((btn) => {
    btn.addEventListener("click", () => {
      vidImg.src = btn.dataset.videoImg;
      vidTitle.textContent = btn.dataset.videoTitle;
      vidModal.classList.remove("hidden");
      vidModal.classList.add("flex");
    });
  });
  function closeVidModal() {
    vidModal?.classList.add("hidden");
    vidModal?.classList.remove("flex");
  }
  document.getElementById("vidClose")?.addEventListener("click", closeVidModal);
  vidModal?.addEventListener("click", (e) => { if (e.target === vidModal) closeVidModal(); });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeCoverflow();
      closePhotoModal();
      closeVidModal();
    } else if (!cfOverlay?.classList.contains("hidden")) {
      if (e.key === "ArrowLeft") updateCoverflow(cfIndex - 1);
      if (e.key === "ArrowRight") updateCoverflow(cfIndex + 1);
    }
  });

  // =========================================================================
  // 6. MOUSE-TRACKING 3D TILT, SCROLL PROGRESS BAR & REVEAL
  // =========================================================================
  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.querySelectorAll("[data-tilt]").forEach((card) => {
      card.addEventListener("mousemove", (e) => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width;
        const y = (e.clientY - r.top) / r.height;
        const rotY = (x - 0.5) * 7;
        const rotX = (0.5 - y) * 7;
        card.style.transform = `perspective(1000px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translateY(-3px)`;
        card.style.setProperty("--mx", `${(x * 100).toFixed(1)}%`);
        card.style.setProperty("--my", `${(y * 100).toFixed(1)}%`);
      });
      card.addEventListener("mouseleave", () => { card.style.transform = ""; });
    });
  }

  const scrollBar = document.getElementById("scrollBar");
  window.addEventListener("scroll", () => {
    if (!scrollBar) return;
    const h = document.documentElement;
    const pct = (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight)) * 100;
    scrollBar.style.width = `${Math.min(100, Math.max(0, pct))}%`;
  }, { passive: true });

  function observeReveals() {
    const els = document.querySelectorAll(".tk-reveal:not(.is-in)");
    if (!("IntersectionObserver" in window)) {
      els.forEach((el) => el.classList.add("is-in"));
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((en) => {
        if (en.isIntersecting) {
          en.target.classList.add("is-in");
          io.unobserve(en.target);
        }
      });
    }, { threshold: 0.08 });
    els.forEach((el) => io.observe(el));
  }
  observeReveals();

  // Contact form simulation
  const form = document.getElementById("contactForm");
  const msg = document.getElementById("contactFeedback");
  if (form && msg) {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const name = form.querySelector('[name="ten"]')?.value.trim();
      const phone = form.querySelector('[name="dienthoai"]')?.value.trim();
      msg.className = "p-3.5 rounded-xl text-xs font-bold border";
      if (!name || !phone) {
        msg.classList.add("bg-tk-red-soft", "text-tk-red", "border-tk-red/30");
        msg.textContent = "Vui lòng điền đầy đủ Họ và tên và Số điện thoại (*).";
      } else {
        msg.classList.add("bg-emerald-50", "text-emerald-700", "border-emerald-200");
        msg.textContent = "✓ Đã ghi nhận liên hệ (mô phỏng). Trong bản PHP thật, form POST trực tiếp tới sources/contact.php.";
        form.reset();
      }
    });
  }
})();
