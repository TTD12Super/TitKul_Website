import type { PublicStaticPage } from "@/lib/publicApi";
import { cleanProductText } from "@/lib/productCatalog";
import { mediaUrl } from "@/lib/publicApi";

type AboutItem = PublicStaticPage["item"] | null;

function paragraphs(value?: string): string[] {
  return (value ?? "")
    .replace(/<\s*br\s*\/?\s*>/gi, "\n")
    .replace(/<\s*\/(?:p|div|li|h[1-6]|section)\s*>/gi, "\n")
    .replace(/<\s*(?:p|div|li|h[1-6]|section)\b[^>]*>/gi, "\n")
    .replace(/<[^>]*>/g, " ")
    .split(/\n+/)
    .map(cleanProductText)
    .filter(Boolean);
}

const facts = [
  ["Năm thành lập", "2020", "TP. Hồ Chí Minh, Việt Nam"],
  ["Lĩnh vực", "Phần mềm · AI · AIoT", "Giáo dục và doanh nghiệp"],
  ["Trụ sở", "572/14B Âu Cơ", "TP. Hồ Chí Minh"],
  ["Liên hệ", "(028) 7778.7972", "kinhdoanh@titkul.com"],
];

const milestones = [
  ["2020", "Khởi đầu tại TP. Hồ Chí Minh", "Thành lập Công ty Cổ phần TITKUL với định hướng phát triển phần mềm phục vụ chuyển đổi số cho trường học và doanh nghiệp."],
  ["Hệ sinh thái", "Mở rộng Web, Mobile App và MiniApp", "Phát triển cổng quản trị nhà trường, ứng dụng HDSchool, H2School và tiện ích Zalo MiniApp."],
  ["Đồng hành", "Kết nối cùng cộng đồng giáo dục", "Tập huấn trực tiếp tại trường, tham gia các ngày hội chuyển đổi số và tiếp nhận phản hồi từ đơn vị sử dụng."],
];

const capabilities = [
  ["⌘", "Phần mềm giáo dục", "Website và ứng dụng kết nối hoạt động nhà trường, giúp giáo viên, phụ huynh và học sinh trao đổi thông tin từ mầm non đến THPT."],
  ["✦", "Ứng dụng AI", "Nghiên cứu công cụ hỗ trợ điểm danh, theo dõi dinh dưỡng và đưa ra cảnh báo kịp thời."],
  ["◎", "Thiết bị AIoT", "Thẻ thông minh TITKUL kết nối xe buýt và căn tin, hỗ trợ học sinh trong các hoạt động hằng ngày."],
  ["♡", "Đồng hành vận hành", "Khảo sát tại trường, tập huấn trực tiếp và hỗ trợ nhà trường trong quá trình vận hành."],
];

const directions = [
  {
    label: "Tầm nhìn",
    title: "Phần mềm giá trị thực tiễn cao",
    description: "Cung cấp sản phẩm chuyển đổi số thiết thực, đồng hành bền vững cùng nhà trường và doanh nghiệp tại Việt Nam.",
  },
  {
    label: "Sứ mệnh",
    title: "Phục vụ chuyển đổi số giáo dục",
    description: "Đổi mới để giảm thao tác thủ công, giúp giáo viên và nhà trường tập trung vào những giá trị giáo dục cốt lõi.",
  },
  {
    label: "Giá trị cốt lõi",
    title: "Năng động · Chuyên nghiệp · Thực tiễn",
    description: "Sáng tạo, đổi mới và bám sát nhu cầu sử dụng trong môi trường giáo dục.",
  },
];

const culturePhotos = [
  { src: "/assets/images/titkul/practical/school-solution-demo.png", alt: "TITKUL trình diễn giải pháp cùng giáo viên" },
  { src: "/assets/images/titkul/dangky-side.webp", alt: "Gian hàng triển lãm của TITKUL" },
];

export function CompanyStoryHomeSection({ about }: { about: AboutItem }) {
  const title = cleanProductText(about?.title) || "Câu chuyện và năng lực TITKUL";
  const summary = cleanProductText(about?.summary) || "TITKUL phát triển phần mềm, AI và AIoT để hỗ trợ chuyển đổi số trong giáo dục, kết nối hoạt động của nhà trường với gia đình.";
  const body = paragraphs(about?.body);
  const image = about?.photo ? mediaUrl(about.photo) : "/assets/images/titkul/practical/titkul-solutions-booth.png";

  return <>
    <section id="ve-titkul" className="scroll-mt-28 bg-white border-t border-tk-line py-20 sm:py-24">
      <div className="max-w-7xl mx-auto px-6">
        <div className="grid lg:grid-cols-12 gap-10 lg:gap-14 items-center">
          <div className="lg:col-span-6 space-y-5">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-red" />Về TITKUL</p>
            <h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy tracking-tight">{title}</h2>
            <p className="text-base text-tk-muted leading-relaxed">{summary}</p>
            {body.length > 0 && <div className="space-y-3 text-sm text-tk-muted leading-relaxed">{body.map((paragraph, index) => <p key={`${index}-${paragraph.slice(0, 18)}`}>{paragraph}</p>)}</div>}
            <div className="flex flex-wrap gap-3 pt-1">
              <a href="#hanh-trinh-titkul" className="px-5 py-3 rounded-full bg-tk-blue text-white text-sm font-bold hover:bg-tk-blue-dark transition">Hành trình TITKUL ↓</a>
              <a href="/van-ban-phap-ly" className="px-5 py-3 rounded-full border border-tk-line text-tk-navy text-sm font-bold hover:border-tk-red transition">Văn bản pháp lý</a>
            </div>
          </div>
          <div className="lg:col-span-6 relative">
            <div className="tk-beam-card rounded-3xl overflow-hidden border border-tk-line bg-white p-2 shadow-[0_24px_60px_rgba(7,27,67,0.12)]">
              <img src={image} alt="TITKUL đồng hành cùng các đơn vị giáo dục" className="w-full h-[280px] sm:h-[360px] object-cover rounded-[18px]" loading="lazy" />
            </div>
            <div className="absolute -bottom-5 left-5 sm:left-8 rounded-2xl bg-white border border-tk-line shadow-lg px-5 py-3">
              <span className="block text-[10px] font-bold uppercase tracking-widest text-tk-red">Thành lập</span>
              <strong className="text-xl font-extrabold text-tk-navy">2020 · TP. Hồ Chí Minh</strong>
            </div>
          </div>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-16">
          {facts.map(([label, value, detail], index) => <article key={label} className="rounded-2xl border border-tk-line bg-tk-mist/60 p-5 sm:p-6">
            <span className={`text-[10px] font-bold uppercase tracking-widest ${index % 2 ? "text-tk-red" : "text-tk-blue"}`}>{label}</span>
            <p className="mt-1 text-lg font-extrabold leading-snug text-tk-navy">{value}</p>
            <p className="mt-1 text-xs text-tk-muted">{detail}</p>
          </article>)}
        </div>
        <details open className="group mt-8 overflow-hidden rounded-3xl border border-tk-line bg-tk-mist/60">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-5 px-5 py-5 sm:px-7">
            <span className="min-w-0">
              <span className="block text-[10px] font-bold uppercase tracking-[0.16em] text-tk-red">Định hướng TITKUL</span>
              <strong className="mt-1 block text-base font-extrabold text-tk-navy sm:text-lg">Định hướng và cách TITKUL đồng hành</strong>
              <span className="mt-1 block text-xs leading-relaxed text-tk-muted">Tầm nhìn, sứ mệnh, giá trị cốt lõi, triết lý phát triển và văn hóa làm việc.</span>
            </span>
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-tk-line bg-white text-xl font-bold text-tk-blue transition-transform group-open:rotate-45" aria-hidden="true">+</span>
          </summary>
          <div className="border-t border-tk-line bg-white p-5 sm:p-7">
            <div>
              <header className="mb-5 max-w-2xl">
                <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-tk-blue">Điều định hướng</p>
                <h3 className="mt-1 text-xl font-extrabold text-tk-navy sm:text-2xl">Tầm nhìn, sứ mệnh và giá trị cốt lõi</h3>
              </header>
              <div className="grid gap-4 lg:grid-cols-3">
                {directions.map((item, index) => <article key={item.label} className="rounded-2xl border border-tk-line bg-tk-mist/60 p-5">
                  <span className={`inline-flex rounded-full px-3 py-1 text-[10px] font-bold uppercase tracking-widest ${index === 1 ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"}`}>{item.label}</span>
                  <h4 className="mt-3 text-base font-extrabold leading-snug text-tk-navy">{item.title}</h4>
                  <p className="mt-2 text-sm leading-relaxed text-tk-muted">{item.description}</p>
                </article>)}
              </div>
            </div>

            <div className="mt-7 grid gap-4 lg:grid-cols-2">
              <article className="rounded-2xl border border-tk-line bg-white p-5 sm:p-6">
                <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-tk-red">Triết lý phát triển</p>
                <h3 className="mt-2 text-lg font-extrabold leading-snug text-tk-navy">Xây dựng từ thực tế lớp học</h3>
                <div className="mt-3 space-y-3 text-sm leading-relaxed text-tk-muted">
                  <p>Chuyển đổi số trong giáo dục cần giúp Ban Giám Hiệu nắm thông tin gọn gàng hơn, giáo viên giảm áp lực tổng hợp cuối ngày, bộ phận bếp quản lý thực đơn thuận tiện và phụ huynh theo sát hành trình của con.</p>
                  <p>TITKUL phát triển hệ sinh thái linh hoạt, với giao diện tiếng Việt rõ ràng và luồng thao tác sát nghiệp vụ. Đội ngũ tiếp nhận phản hồi qua tập huấn, hội thảo và các chuyến khảo sát tại trường.</p>
                </div>
              </article>
              <article className="rounded-2xl border border-tk-line bg-white p-5 sm:p-6">
                <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-tk-blue">Con người và văn hóa</p>
                <h3 className="mt-2 text-lg font-extrabold leading-snug text-tk-navy">Làm công nghệ nhưng luôn giữ sự gần gũi</h3>
                <p className="mt-3 text-sm leading-relaxed text-tk-muted">TITKUL lắng nghe nhịp vận hành tại từng trường, trao đổi với Ban Giám Hiệu, giáo viên và bộ phận bán trú để hiểu nhu cầu. Từ đó, đội ngũ cùng nhà trường lựa chọn, triển khai và cải tiến công cụ số phù hợp.</p>
                <div className="mt-4 grid grid-cols-2 gap-3">
                  {culturePhotos.map((photo) => <img key={photo.src} src={photo.src} alt={photo.alt} loading="lazy" className="h-28 w-full rounded-xl border border-tk-line object-cover sm:h-36" />)}
                </div>
              </article>
            </div>
          </div>
        </details>
      </div>
    </section>

    <section id="hanh-trinh-titkul" className="scroll-mt-28 bg-tk-mist border-y border-tk-line py-20 sm:py-24">
      <div className="max-w-7xl mx-auto px-6">
        <header className="max-w-2xl mb-10">
          <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Hành trình phát triển</p>
          <h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Công nghệ đi cùng thực tế trường học</h2>
        </header>
        <div className="grid lg:grid-cols-3 gap-5">
          {milestones.map(([year, heading, description], index) => <article key={year} className="rounded-2xl bg-white border border-tk-line p-6 sm:p-7">
            <span className={`inline-grid place-items-center min-w-12 h-12 px-3 rounded-full border-2 font-extrabold text-xs ${index === 1 ? "border-tk-red text-tk-red" : "border-tk-blue text-tk-blue"}`}>{year}</span>
            <h3 className="mt-5 text-lg font-extrabold text-tk-navy">{heading}</h3>
            <p className="mt-2 text-sm leading-relaxed text-tk-muted">{description}</p>
          </article>)}
        </div>
        <div className="mt-16">
          <header className="max-w-2xl mb-8">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Năng lực cốt lõi</p>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">Các lĩnh vực TITKUL tập trung phát triển</h2>
          </header>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {capabilities.map(([symbol, heading, description], index) => <article key={heading} className="rounded-2xl bg-white border border-tk-line p-6">
              <span className={`w-11 h-11 rounded-xl ${index % 2 ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"} grid place-items-center text-lg`} aria-hidden="true">{symbol}</span>
              <h3 className="mt-4 text-base font-extrabold text-tk-navy">{heading}</h3>
              <p className="mt-2 text-sm leading-relaxed text-tk-muted">{description}</p>
            </article>)}
          </div>
        </div>
      </div>
    </section>
  </>;
}
