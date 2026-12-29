const schoolWorkflows = [
  {
    number: "01",
    label: "Vận hành",
    title: "Quản lý hoạt động nhà trường",
    description: "Hỗ trợ số hóa thông tin trường học, lớp học, nhân sự và học sinh; theo dõi chuyên cần, học tập, bán trú và học phí theo chức năng của từng giải pháp.",
  },
  {
    number: "02",
    label: "Kết nối",
    title: "Trao đổi thông tin với gia đình",
    description: "Nhà trường và giáo viên có thể cập nhật thông tin, gửi thông báo và trao đổi với phụ huynh qua ứng dụng, MiniApp cùng các kênh hỗ trợ.",
  },
  {
    number: "03",
    label: "Theo dõi",
    title: "Thông tin học tập và chăm sóc",
    description: "Hỗ trợ theo dõi tình hình học tập, chuyên cần, hoạt động bán trú và các thông tin chăm sóc học sinh được cung cấp trong từng sản phẩm.",
  },
  {
    number: "04",
    label: "Giải pháp số",
    title: "Công nghệ trong môi trường học đường",
    description: "Hệ sinh thái giới thiệu các giải pháp như truy xuất nguồn gốc thực phẩm, căn tin số, điểm danh AI và dịch vụ số dành cho trường học.",
  },
];

const audiences = [
  {
    label: "Nhà trường",
    title: "Giáo viên và Ban Giám Hiệu",
    description: "Hỗ trợ công việc quản lý học sinh, giảng dạy, cập nhật thông tin và tương tác với phụ huynh.",
    tone: "blue",
  },
  {
    label: "Gia đình",
    title: "Học sinh và phụ huynh",
    description: "Hỗ trợ theo dõi tình hình học tập, điểm danh, thực đơn, sức khỏe và thông báo từ nhà trường.",
    tone: "red",
  },
  {
    label: "Quản lý giáo dục",
    title: "Sở Giáo dục và Đào tạo",
    description: "Hỗ trợ kết nối và tổng hợp thông tin giáo dục theo phạm vi dữ liệu được chia sẻ.",
    tone: "blue",
  },
];

export function SchoolWorkflowHomeSection() {
  return <>
    <section id="cong-viec-truong-hoc" className="scroll-mt-28 border-t border-tk-line bg-tk-mist py-20 sm:py-24">
      <div className="mx-auto max-w-7xl px-6">
        <header className="mb-10 max-w-3xl">
          <p className="mb-2 flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue"><span className="h-[2px] w-5 bg-tk-red" />Hoạt động tại trường học</p>
          <h2 className="tk-sec-title text-3xl font-extrabold tracking-tight text-tk-navy sm:text-4xl">Công nghệ đồng hành cùng công việc mỗi ngày</h2>
          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-tk-muted sm:text-base">TITKUL nghiên cứu và phát triển phần mềm, ứng dụng AI cùng các giải pháp chuyển đổi số phục vụ giáo dục. Các công cụ hướng đến việc hỗ trợ nhà trường quản lý hoạt động, kết nối với gia đình và cung cấp thông tin thuận tiện hơn trong quá trình vận hành.</p>
        </header>
        <div className="grid gap-4 sm:grid-cols-2">
          {schoolWorkflows.map((item, index) => <article key={item.number} className="rounded-2xl border border-tk-line bg-white p-5 shadow-sm transition hover:-translate-y-1 hover:shadow-lg sm:p-6">
            <div className="flex items-start gap-4">
              <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl text-xs font-extrabold ${index % 2 ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"}`}>{item.number}</span>
              <div>
                <span className="text-[10px] font-bold uppercase tracking-[0.15em] text-tk-muted">{item.label}</span>
                <h3 className="mt-1 text-lg font-extrabold leading-snug text-tk-navy">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-tk-muted">{item.description}</p>
              </div>
            </div>
          </article>)}
        </div>
      </div>
    </section>

    <section id="doi-tuong-su-dung" className="scroll-mt-28 border-t border-tk-line bg-white py-20 sm:py-24">
      <div className="mx-auto max-w-7xl px-6">
        <header className="mb-10 max-w-3xl">
          <p className="mb-2 flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red"><span className="h-[2px] w-5 bg-tk-blue" />Cộng đồng giáo dục</p>
          <h2 className="tk-sec-title text-3xl font-extrabold tracking-tight text-tk-navy sm:text-4xl">Một hệ sinh thái dành cho nhiều vai trò</h2>
          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-tk-muted sm:text-base">Mỗi nhóm sử dụng tiếp cận những thông tin và công cụ phù hợp với công việc của mình, trong phạm vi được nhà trường và hệ thống chia sẻ.</p>
        </header>
        <div className="grid gap-5 md:grid-cols-3">
          {audiences.map((item) => <article key={item.title} className="rounded-2xl border border-tk-line bg-tk-mist/60 p-6 sm:p-7">
            <span className={`inline-flex rounded-full px-3 py-1 text-[10px] font-bold uppercase tracking-widest ${item.tone === "red" ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"}`}>{item.label}</span>
            <h3 className="mt-4 text-xl font-extrabold leading-snug text-tk-navy">{item.title}</h3>
            <p className="mt-3 text-sm leading-relaxed text-tk-muted">{item.description}</p>
          </article>)}
        </div>
      </div>
    </section>
  </>;
}
