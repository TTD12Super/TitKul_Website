import type { PublicStaticPage } from "@/lib/publicApi";
import { cleanProductText } from "@/lib/productCatalog";
import { mediaUrl } from "@/lib/publicApi";

type AboutItem = PublicStaticPage["item"] | null;

export const OFFICIAL_TITKUL_INTRO_PARAGRAPHS = [
  "Công ty Cổ Phần Titkul được thành lập năm 2020, chức năng kinh doanh chính là chuyên về nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo, đáp ứng nhu cầu chuyển đổi số cho các cơ quan, ban ngành và đặc biệt phát triển phần mềm hệ thống quản lý trường học thông minh phục vụ ngành Giáo dục có kết nối vào cơ sở dữ liệu dùng chung của Sở GD & ĐT Tp.HCM.",
  "Titkul đã và đang phát triển phần mềm/ứng dụng phục vụ Quản lý trường học từ cấp Mầm Non, Tiểu học đến THPT, với nhiều tính năng hữu ích, thông minh, tự động, kết nối dữ liệu ngành giáo dục, phù hợp với định hướng chuyển đổi số trường học trong tương lai.",
  "Titkul cũng xây dựng hệ sinh thái với nhiều đối tác chiến lược cung cấp nhiều phân hệ học tập, giảng dạy tăng cường phục vụ công cuộc chuyển đổi số trường học và doanh nghiệp.",
] as const;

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
  ["Chức năng chính", "Phần mềm ứng dụng AI", "Cơ quan, ban ngành · Giáo dục · Doanh nghiệp"],
  ["Trụ sở", "572/14B Âu Cơ", "Phường Bảy Hiền, TP. Hồ Chí Minh"],
  ["Liên hệ", "(028) 7778.7972", "kinhdoanh@titkul.com"],
];

const milestones = [
  [
    "2020",
    "Thành lập Công ty Cổ Phần Titkul",
    "Chuyên nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo, đáp ứng nhu cầu chuyển đổi số cho các cơ quan, ban ngành và ngành Giáo dục.",
  ],
  [
    "Giáo dục",
    "Quản lý trường học thông minh Mầm Non – THPT",
    "Phát triển hệ thống phần mềm/ứng dụng thông minh, tự động từ Mầm Non, Tiểu học đến THPT, có kết nối vào cơ sở dữ liệu dùng chung của Sở GD & ĐT Tp.HCM.",
  ],
  [
    "Hệ sinh thái",
    "Liên kết đối tác chiến lược",
    "Xây dựng hệ sinh thái cùng nhiều đối tác chiến lược, cung cấp các phân hệ học tập và giảng dạy tăng cường cho trường học và doanh nghiệp.",
  ],
];

const capabilities = [
  [
    "✦",
    "Phần mềm ứng dụng AI",
    "Nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo phục vụ chuyển đổi số cho các cơ quan, ban ngành, trường học và doanh nghiệp.",
  ],
  [
    "⌘",
    "Quản lý trường học thông minh",
    "Phát triển phần mềm/ứng dụng quản lý trường học từ cấp Mầm Non, Tiểu học đến THPT với nhiều tính năng thông minh, tự động.",
  ],
  [
    "◎",
    "Kết nối CSDL ngành Giáo dục",
    "Hệ thống quản lý trường học kết nối trực tiếp vào cơ sở dữ liệu dùng chung của Sở GD & ĐT Tp.HCM, đồng bộ định hướng chuyển đổi số tương lai.",
  ],
  [
    "♡",
    "Hệ sinh thái đối tác chiến lược",
    "Hợp tác cùng nhiều đối tác chiến lược cung cấp đa dạng phân hệ học tập, giảng dạy tăng cường cho nhà trường và doanh nghiệp.",
  ],
];

const directions = [
  {
    label: "Tầm nhìn",
    title: "Hệ sinh thái chuyển đổi số thông minh",
    description:
      "Tiên phong nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo thực tiễn, phù hợp định hướng chuyển đổi số trường học, cơ quan và doanh nghiệp trong tương lai.",
  },
  {
    label: "Sứ mệnh",
    title: "Đồng hành chuyển đổi số ngành Giáo dục",
    description:
      "Cung cấp hệ thống quản lý trường học thông minh, tự động từ Mầm Non đến THPT, kết nối đồng bộ dữ liệu ngành giáo dục và giảm tải vận hành thủ công.",
  },
  {
    label: "Giá trị cốt lõi",
    title: "Thông minh · Kết nối · Bền vững",
    description:
      "Đổi mới công nghệ AI gắn liền thực tiễn, mở rộng hệ sinh thái đối tác chiến lược vì hiệu quả giảng dạy, học tập và quản trị.",
  },
];

const culturePhotos = [
  { src: "/assets/images/titkul/practical/school-solution-demo.png", alt: "TITKUL trình diễn giải pháp cùng giáo viên" },
  { src: "/assets/images/titkul/dangky-side.webp", alt: "Gian hàng triển lãm của TITKUL" },
];

export function CompanyStoryHomeSection({ about }: { about: AboutItem }) {
  const rawTitle = cleanProductText(about?.title);
  const title =
    !rawTitle || rawTitle === "Giới thiệu"
      ? "Giới thiệu Công ty Cổ Phần Titkul"
      : rawTitle;

  const dbBodyParagraphs = paragraphs(about?.body);
  const dbSummary = cleanProductText(about?.summary);

  let introParagraphs: string[];
  if (dbBodyParagraphs.length > 0) {
    introParagraphs =
      dbSummary && !dbBodyParagraphs.some((p) => p === dbSummary)
        ? [dbSummary, ...dbBodyParagraphs]
        : dbBodyParagraphs;
  } else if (dbSummary) {
    introParagraphs = [dbSummary, ...OFFICIAL_TITKUL_INTRO_PARAGRAPHS.slice(1)];
  } else {
    introParagraphs = [...OFFICIAL_TITKUL_INTRO_PARAGRAPHS];
  }

  const image = about?.photo
    ? mediaUrl(about.photo)
    : "/assets/images/titkul/practical/titkul-solutions-booth.png";

  return (
    <>
      <section
        id="ve-titkul"
        className="scroll-mt-28 bg-white border-t border-tk-line py-20 sm:py-24"
      >
        <div className="max-w-7xl mx-auto px-6">
          <div className="grid lg:grid-cols-12 gap-10 lg:gap-14 items-center">
            <div className="lg:col-span-6 space-y-5">
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue flex items-center gap-2">
                <span className="w-5 h-[2px] bg-tk-red" />
                Về TITKUL
              </p>
              <h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy tracking-tight">
                {title}
              </h2>
              <div className="space-y-4 text-base text-tk-muted leading-relaxed">
                {introParagraphs.map((paragraph, index) => (
                  <p key={`${index}-${paragraph.slice(0, 18)}`}>{paragraph}</p>
                ))}
              </div>
              <div className="flex flex-wrap gap-3 pt-1">
                <a
                  href="#hanh-trinh-titkul"
                  className="px-5 py-3 rounded-full bg-tk-blue text-white text-sm font-bold hover:bg-tk-blue-dark transition"
                >
                  Năng lực &amp; Hệ sinh thái ↓
                </a>
                <a
                  href="/van-ban-phap-ly"
                  className="px-5 py-3 rounded-full border border-tk-line text-tk-navy text-sm font-bold hover:border-tk-red transition"
                >
                  Văn bản pháp lý
                </a>
              </div>
            </div>
            <div className="lg:col-span-6 relative">
              <div className="tk-beam-card rounded-3xl overflow-hidden border border-tk-line bg-white p-2 shadow-[0_24px_60px_rgba(7,27,67,0.12)]">
                <img
                  src={image}
                  alt="TITKUL đồng hành chuyển đổi số cùng ngành Giáo dục"
                  className="w-full h-[280px] sm:h-[360px] object-cover rounded-[18px]"
                  loading="lazy"
                />
              </div>
              <div className="absolute -bottom-5 left-5 sm:left-8 rounded-2xl bg-white border border-tk-line shadow-lg px-5 py-3">
                <span className="block text-[10px] font-bold uppercase tracking-widest text-tk-red">
                  Thành lập
                </span>
                <strong className="text-xl font-extrabold text-tk-navy">
                  2020 · TP. Hồ Chí Minh
                </strong>
              </div>
            </div>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-16">
            {facts.map(([label, value, detail], index) => (
              <article
                key={label}
                className="rounded-2xl border border-tk-line bg-tk-mist/60 p-5 sm:p-6"
              >
                <span
                  className={`text-[10px] font-bold uppercase tracking-widest ${
                    index % 2 ? "text-tk-red" : "text-tk-blue"
                  }`}
                >
                  {label}
                </span>
                <p className="mt-1 text-lg font-extrabold leading-snug text-tk-navy">
                  {value}
                </p>
                <p className="mt-1 text-xs text-tk-muted">{detail}</p>
              </article>
            ))}
          </div>

          <details
            open
            className="group mt-8 overflow-hidden rounded-3xl border border-tk-line bg-tk-mist/60"
          >
            <summary className="flex cursor-pointer list-none items-center justify-between gap-5 px-5 py-5 sm:px-7">
              <span className="min-w-0">
                <span className="block text-[10px] font-bold uppercase tracking-[0.16em] text-tk-red">
                  Định hướng TITKUL
                </span>
                <strong className="mt-1 block text-base font-extrabold text-tk-navy sm:text-lg">
                  Định hướng phát triển &amp; hệ sinh thái chuyển đổi số
                </strong>
                <span className="mt-1 block text-xs leading-relaxed text-tk-muted">
                  Tầm nhìn, sứ mệnh, giá trị cốt lõi, kết nối dữ liệu ngành Giáo dục và hợp tác chiến lược.
                </span>
              </span>
              <span
                className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-tk-line bg-white text-xl font-bold text-tk-blue transition-transform group-open:rotate-45"
                aria-hidden="true"
              >
                +
              </span>
            </summary>
            <div className="border-t border-tk-line bg-white p-5 sm:p-7">
              <div>
                <header className="mb-5 max-w-2xl">
                  <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-tk-blue">
                    Điều định hướng
                  </p>
                  <h3 className="mt-1 text-xl font-extrabold text-tk-navy sm:text-2xl">
                    Tầm nhìn, sứ mệnh và giá trị cốt lõi
                  </h3>
                </header>
                <div className="grid gap-4 lg:grid-cols-3">
                  {directions.map((item, index) => (
                    <article
                      key={item.label}
                      className="rounded-2xl border border-tk-line bg-tk-mist/60 p-5"
                    >
                      <span
                        className={`inline-flex rounded-full px-3 py-1 text-[10px] font-bold uppercase tracking-widest ${
                          index === 1
                            ? "bg-tk-red-soft text-tk-red"
                            : "bg-tk-blue-soft text-tk-blue"
                        }`}
                      >
                        {item.label}
                      </span>
                      <h4 className="mt-3 text-base font-extrabold leading-snug text-tk-navy">
                        {item.title}
                      </h4>
                      <p className="mt-2 text-sm leading-relaxed text-tk-muted">
                        {item.description}
                      </p>
                    </article>
                  ))}
                </div>
              </div>

              <div className="mt-7 grid gap-4 lg:grid-cols-2">
                <article className="rounded-2xl border border-tk-line bg-white p-5 sm:p-6">
                  <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-tk-red">
                    Trọng tâm công nghệ
                  </p>
                  <h3 className="mt-2 text-lg font-extrabold leading-snug text-tk-navy">
                    Quản lý trường học thông minh &amp; kết nối dữ liệu ngành
                  </h3>
                  <div className="mt-3 space-y-3 text-sm leading-relaxed text-tk-muted">
                    <p>
                      Hệ thống phần mềm và ứng dụng của Titkul phục vụ xuyên suốt từ cấp Mầm Non, Tiểu học đến THPT với các tính năng thông minh, tự động, có kết nối vào cơ sở dữ liệu dùng chung của Sở GD &amp; ĐT Tp.HCM.
                    </p>
                    <p>
                      Bên cạnh lĩnh vực giáo dục, các giải pháp phần mềm ứng dụng trí tuệ nhân tạo của Titkul đáp ứng hiệu quả nhu cầu chuyển đổi số cho các cơ quan, ban ngành và doanh nghiệp.
                    </p>
                  </div>
                </article>
                <article className="rounded-2xl border border-tk-line bg-white p-5 sm:p-6">
                  <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-tk-blue">
                    Hệ sinh thái &amp; Đối tác
                  </p>
                  <h3 className="mt-2 text-lg font-extrabold leading-snug text-tk-navy">
                    Mở rộng phân hệ học tập, giảng dạy tăng cường
                  </h3>
                  <p className="mt-3 text-sm leading-relaxed text-tk-muted">
                    Titkul xây dựng hệ sinh thái gắn kết với nhiều đối tác chiến lược nhằm cung cấp đồng bộ các phân hệ học tập, giảng dạy tăng cường, đồng hành trực tiếp trong công cuộc chuyển đổi số trường học và doanh nghiệp.
                  </p>
                  <div className="mt-4 grid grid-cols-2 gap-3">
                    {culturePhotos.map((photo) => (
                      <img
                        key={photo.src}
                        src={photo.src}
                        alt={photo.alt}
                        loading="lazy"
                        className="h-28 w-full rounded-xl border border-tk-line object-cover sm:h-36"
                      />
                    ))}
                  </div>
                </article>
              </div>
            </div>
          </details>
        </div>
      </section>

      <section
        id="hanh-trinh-titkul"
        className="scroll-mt-28 bg-tk-mist border-y border-tk-line py-20 sm:py-24"
      >
        <div className="max-w-7xl mx-auto px-6">
          <header className="max-w-2xl mb-10">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">
              Dấu ấn &amp; Định hướng
            </p>
            <h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">
              Chuyển đổi số giáo dục, cơ quan &amp; doanh nghiệp
            </h2>
          </header>
          <div className="grid lg:grid-cols-3 gap-5">
            {milestones.map(([year, heading, description], index) => (
              <article
                key={year}
                className="rounded-2xl bg-white border border-tk-line p-6 sm:p-7"
              >
                <span
                  className={`inline-grid place-items-center min-w-12 h-12 px-3 rounded-full border-2 font-extrabold text-xs ${
                    index === 1
                      ? "border-tk-red text-tk-red"
                      : "border-tk-blue text-tk-blue"
                  }`}
                >
                  {year}
                </span>
                <h3 className="mt-5 text-lg font-extrabold text-tk-navy">
                  {heading}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-tk-muted">
                  {description}
                </p>
              </article>
            ))}
          </div>
          <div className="mt-16">
            <header className="max-w-2xl mb-8">
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">
                Năng lực cốt lõi
              </p>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">
                Các lĩnh vực TITKUL tập trung phát triển
              </h2>
            </header>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {capabilities.map(([symbol, heading, description], index) => (
                <article
                  key={heading}
                  className="rounded-2xl bg-white border border-tk-line p-6"
                >
                  <span
                    className={`w-11 h-11 rounded-xl ${
                      index % 2
                        ? "bg-tk-red-soft text-tk-red"
                        : "bg-tk-blue-soft text-tk-blue"
                    } grid place-items-center text-lg`}
                    aria-hidden="true"
                  >
                    {symbol}
                  </span>
                  <h3 className="mt-4 text-base font-extrabold text-tk-navy">
                    {heading}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-tk-muted">
                    {description}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
