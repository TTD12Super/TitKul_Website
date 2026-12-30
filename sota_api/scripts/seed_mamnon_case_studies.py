"""Idempotently seed 4 authentic `case-study-mamnon` stories into Sota (`table_news` + `table_gallery`)
sourced strictly from verified preschool (`mầm non`) news articles & photos already present in TITKUL's DB.

Run:
    cd /Users/trantrungdung/Documents/ChatGPT/Titkul/sota_api && .venv/bin/python scripts/seed_mamnon_case_studies.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_API = Path(__file__).resolve().parents[1]
if str(ROOT_API) not in sys.path:
    sys.path.insert(0, str(ROOT_API))

import app as sota_app  # noqa: E402

CASE_TYPE = "case-study-mamnon"

MAMNON_CASE_STUDIES = [
    {
        "stt": 1,
        "slug": "cs-mam-non-tap-huan-giao-vien-he-thong-h2school-va-zalo-mini-app",
        "title": "Tập huấn trực tiếp giáo viên mầm non vận hành Web & Zalo Mini App",
        "address": "Trường Mầm non · TP.HCM",
        "role": "Tập huấn trực tiếp tại trường",
        "summary": (
            "Đội ngũ TITKUL trực tiếp đến trường hướng dẫn các cô giáo mầm non thực hành Điểm danh thông minh, "
            "Sổ Bé Ngoan, Nhắc thuốc, Cân AI – BMI và kết nối phụ huynh qua Zalo Mini App."
        ),
        "photo": "178849206823720662728242083551313762556599233633440dc782cf5b4e3579714e4ea422e155536-1602.jpg",
        "body": (
            "<p>Trong buổi tập huấn thực tế tại trường mầm non, đội ngũ kỹ thuật và triển khai TITKUL trực tiếp cầm tay chỉ việc, "
            "cùng các cô giáo thao tác từng nghiệp vụ chăm sóc và kết nối Nhà trường – Giáo viên – Phụ huynh trên nền tảng số.</p>"
            "<p>Các phân hệ mầm non trọng tâm được thực hành ngay tại lớp gồm: Quản lý hồ sơ trẻ, Điểm danh thông minh, Sổ Bé Ngoan điện tử, "
            "Nhắc thuốc hằng ngày, Cân AI – theo dõi chỉ số BMI, Quản lý bán trú, Quản lý học phí và Truy xuất nguồn gốc thực phẩm.</p>"
            "<p>Bên cạnh hệ thống quản trị trên Web dành cho Ban Giám hiệu và văn phòng, các cô giáo được thực hành trực tiếp trên "
            "<strong>Zalo Mini App</strong> để cập nhật hoạt động của bé nhanh gọn ngay trên điện thoại và giải đáp toàn bộ vướng mắc phát sinh trong giờ đón – trả trẻ.</p>"
        ),
        "stats": [
            ("Nền tảng đồng bộ", "Web & Mini App"),
            ("Phân hệ mầm non", "9 nghiệp vụ"),
            ("Hình thức đào tạo", "Trực tiếp tại lớp"),
        ],
        "quote": (
            "Buổi tập huấn giúp các cô giáo mầm non trực tiếp thực hành trên thiết bị thật, tự tin thao tác từ điểm danh sáng đến cập nhật Sổ Bé Ngoan cho phụ huynh.",
            "Đội ngũ triển khai TITKUL Mầm non",
        ),
        "gallery": [
            ("1788492068122206627282420835513137625565992336334404165cb6b6b59a8dfb77dbb3e2df046ae-4262.jpg", "Hướng dẫn giáo viên mầm non thao tác trực tiếp trên hệ thống"),
            ("1788492068186206627282420835513137625565992336334402e130eeb141a9b054fcdbfbc14bb47ee-9816.jpg", "Các cô giáo thực hành cập nhật thông tin chăm sóc trẻ"),
            ("178849206821520662728242083551313762556599233633440d7966535d8b951b15000a076ded5240c-9657.jpg", "Trao đổi nghiệp vụ quản lý lớp mầm non và bán trú"),
            ("178849206827820662728242083551313762556599233633440c22a4b8fcc800cc684b54b6ae1c37206-2305.jpg", "Thực hành kết nối phụ huynh qua Zalo Mini App"),
        ],
    },
    {
        "stt": 2,
        "slug": "cs-mam-non-giai-phap-so-quan-ly-va-ket-noi-phu-huynh-hang-ngay",
        "title": "Số hóa quy trình quản lý lớp, bán trú và kết nối phụ huynh tại trường mầm non",
        "address": "Khối Trường Mầm non",
        "role": "Triển khai vận hành hằng ngày",
        "summary": (
            "Đưa các công việc hằng ngày tại trường mầm non từ quản lý trẻ, điểm danh, chăm sóc sức khỏe, "
            "thực đơn bán trú đến học phí lên cùng một nền tảng tập trung, dễ thao tác."
        ),
        "photo": "17894835644358904065970932823302g70630589876995503542250422ec13dd89c4718c9134f6c295b-3250.jpg",
        "body": (
            "<p>Tại trường mầm non, mỗi ngày đều có rất nhiều đầu việc cần theo dõi sát sao: từ đón – trả trẻ, điểm danh đầu giờ, "
            "theo dõi sức khỏe, nhắc thuốc đến thông tin thực đơn bán trú, học phí và nhật ký hoạt động của từng lớp.</p>"
            "<p>Thông qua các buổi khảo sát và làm việc trực tiếp cùng Ban Giám hiệu, TITKUL triển khai hệ thống phần mềm quản lý mầm non tập trung, "
            "giúp nhà trường theo dõi dữ liệu tức thời và giảm đáng kể sổ sách thủ công cho giáo viên đứng lớp.</p>"
            "<p>Khi dữ liệu chăm sóc trẻ được chuẩn hóa trên nền tảng số, mọi thông báo giữa nhà trường, cô giáo và gia đình đều được kết nối liền mạch, "
            "mang lại sự an tâm cho phụ huynh trong suốt ngày bé ở trường.</p>"
        ),
        "stats": [
            ("Kết nối xuyên suốt", "Trường – Cô – Phụ huynh"),
            ("Nghiệp vụ cốt lõi", "Đón trẻ · Bán trú · Sức khỏe"),
            ("Vận hành dữ liệu", "Tập trung 1 nền tảng"),
        ],
        "quote": (
            "Khi các hoạt động chăm sóc trẻ được đưa lên nền tảng số, thông tin của từng bé được kết nối thuận tiện và minh bạch hơn giữa cô giáo và phụ huynh.",
            "Buổi làm việc triển khai tại trường mầm non",
        ),
        "gallery": [
            ("17894835647368904065970932823302g7063058987699550354c108bb9d0002dbb7bc194e4cdbafb3db-4283.jpg", "Làm việc trực tiếp cùng Ban Giám hiệu và giáo viên mầm non"),
            ("17894835645828904065970932823302g706305898769955035489a3b82a555678ab97eba9642251aeb2-2385.jpg", "Hướng dẫn quy trình quản lý trẻ và hoạt động lớp hằng ngày"),
            ("17894835645668904065970932823302g7063058987699550354795c6fe1ba8ed7c8a4dabe502a71c4c8-3696.jpg", "Thực hành theo dõi bán trú, học phí và chăm sóc sức khỏe"),
            ("17894835646608904065970932823302g70630589876995503549642ef522b126e759a71a7fd2690a058-7880.jpg", "Trao đổi thực tế cùng đội ngũ giáo viên tại trường"),
        ],
    },
    {
        "stt": 3,
        "slug": "cs-mam-non-boi-duong-chuyen-mon-nuoi-duong-cham-soc-tre-mam-non-doc-lap",
        "title": "Đồng hành chuyên đề nuôi dưỡng, chăm sóc trẻ tại cơ sở giáo dục mầm non độc lập",
        "address": "Sở GD&ĐT TP.HCM · 16/07/2026",
        "role": "Bồi dưỡng chuyên môn Mầm non",
        "summary": (
            "Tham gia và chia sẻ giải pháp công nghệ quản lý, nuôi dưỡng, chăm sóc trẻ tại buổi bồi dưỡng chuyên môn "
            "dành cho các cơ sở giáo dục mầm non độc lập do Sở Giáo dục và Đào tạo TP.HCM tổ chức."
        ),
        "photo": "694b5570-a53e-49bb-aa0f-27d71414f7ed-9583.png",
        "body": (
            "<p>Ngày 16/07/2026, Công ty Cổ phần TITKUL vinh dự tham gia buổi bồi dưỡng chuyên môn chuyên đề "
            "“Công tác nuôi dưỡng, chăm sóc cho trẻ tại cơ sở giáo dục mầm non độc lập” do Sở Giáo dục và Đào tạo TP. Hồ Chí Minh tổ chức.</p>"
            "<p>Tại chương trình, đại diện TITKUL đã trình bày và trao đổi trực tiếp cùng quý Thầy Cô, chủ nhóm lớp và quản lý mầm non về cách ứng dụng công nghệ "
            "để chuẩn hóa khẩu phần dinh dưỡng, kiểm soát an toàn bữa ăn bán trú và theo dõi sức khỏe trẻ khoa học, nhẹ nhàng hơn.</p>"
            "<p>Mỗi cuộc trao đổi trực tiếp với các cơ sở mầm non độc lập giúp TITKUL lắng nghe sát thực tế vận hành, từ đó tối ưu giao diện đơn giản, "
            "dễ áp dụng ngay cho cả trường quy mô lớn lẫn nhóm trẻ độc lập.</p>"
        ),
        "stats": [
            ("Thời gian tổ chức", "16/07/2026"),
            ("Đơn vị tổ chức", "Sở GD&ĐT TP.HCM"),
            ("Trọng tâm chuyên đề", "Nuôi dưỡng & Chăm sóc trẻ"),
        ],
        "quote": (
            "Chuyển đổi số không chỉ là đưa công nghệ vào nhà trường, mà phải xuất phát từ nhu cầu thực tế, hỗ trợ đúng người, đúng việc cho giáo viên và trẻ em.",
            "Chia sẻ tại buổi bồi dưỡng chuyên môn Mầm non TP.HCM",
        ),
        "gallery": [
            ("694b5570-a53e-49bb-aa0f-27d71414f7ed-2920.png", "Đại diện TITKUL chia sẻ tại buổi bồi dưỡng chuyên môn Mầm non"),
            ("0eff6a08-8040-465e-bbea-5b9af9f071ba-5840.png", "Quý Thầy Cô và cán bộ quản lý cơ sở giáo dục mầm non độc lập tham dự"),
            ("a1ba6eb2-6b21-41c8-9abd-40e1530579f7-4465.png", "Trao đổi giải pháp nâng cao chất lượng nuôi dưỡng và chăm sóc trẻ"),
            ("b1067b3e-3981-42f4-ae88-ecd2c370f29c-8176.png", "Không gian kết nối chuyên môn Giáo dục Mầm non TP.HCM"),
        ],
    },
    {
        "stt": 4,
        "slug": "cs-mam-non-hoi-nghi-giao-duc-mam-non-va-he-sinh-thai-ai-dinh-duong",
        "title": "Hệ sinh thái Giáo dục Mầm non số & AI Dinh dưỡng tại Hội nghị Giáo dục Mầm non TP.HCM",
        "address": "TP. Hồ Chí Minh · Năm học 2026–2027",
        "role": "Hội nghị & Hệ sinh thái Mầm non",
        "summary": (
            "Giới thiệu hệ sinh thái chuyển đổi số toàn diện lấy trẻ làm trung tâm: Sổ Bé Ngoan điện tử, AI Dinh dưỡng (phối hợp chuyên môn HCDC), "
            "Điểm danh AI, Tick Xanh an toàn thực phẩm số và Hồ sơ sức khỏe học đường."
        ),
        "photo": "96ptb2-246-8792.jpg",
        "body": (
            "<p>Đồng hành cùng Hội thảo đánh giá công tác chuyển đổi số cấp học Giáo dục Mầm non (24/06/2026) và Hội nghị Tổng kết năm học, "
            "triển khai nhiệm vụ Giáo dục Mầm non năm học 2026 – 2027 (05/08/2026), TITKUL giới thiệu hệ sinh thái công nghệ lấy trẻ làm trung tâm.</p>"
            "<p>Giải pháp kết nối đồng bộ các mảnh ghép thiết yếu của trường mầm non hiện đại: Quản lý trường học thông minh H2School, Sổ Bé Ngoan điện tử, "
            "Điểm danh thông minh AI, Học phí không tiền mặt, Tick Xanh truy xuất nguồn gốc thực phẩm bữa ăn bán trú và Hồ sơ sức khỏe học đường điện tử.</p>"
            "<p>Đặc biệt, phân hệ <strong>AI Dinh dưỡng mầm non</strong> (được nghiên cứu phối hợp chuyên môn cùng Trung tâm Kiểm soát bệnh tật TP.HCM – HCDC) "
            "hỗ trợ phân tích BMI, chiều cao, cân nặng để gợi ý thực đơn dinh dưỡng phù hợp với sự phát triển của từng bé.</p>"
        ),
        "stats": [
            ("Hệ sinh thái số", "Giáo dục · Dinh dưỡng · Y tế"),
            ("Phối hợp chuyên môn", "Sở GD&ĐT · HCDC TP.HCM"),
            ("Định hướng cốt lõi", "Lấy trẻ làm trung tâm"),
        ],
        "quote": (
            "Ươm mầm thế hệ tương lai bằng hệ sinh thái giáo dục – dinh dưỡng – an toàn thực phẩm số an toàn, minh bạch và lấy trẻ làm trung tâm.",
            "Hội nghị Giáo dục Mầm non TP.HCM",
        ),
        "gallery": [
            ("96ptb2-286-4194.jpg", "Không gian trưng bày giải pháp tại Hội nghị Giáo dục Mầm non"),
            ("96ptb2-71-6010.jpg", "Đại biểu và Ban Giám hiệu tham quan hệ sinh thái TITKUL Mầm non"),
            ("ce306c0c7e50970ece41-4926.jpg", "Hội thảo đánh giá công tác chuyển đổi số cấp học Giáo dục Mầm non"),
            ("titkul-ai-dinh-duong-mam-non-1-8199.jpg", "Làm việc chuyên môn cùng HCDC TP.HCM về AI Dinh dưỡng trẻ mầm non"),
        ],
    },
]


def main() -> None:
    now = int(time.time())
    upload_news = Path("/Users/trantrungdung/Documents/ChatGPT/Titkul/upload/news")
    with sota_app.connection() as conn, conn.cursor() as cur:
        t_news = sota_app.table_name("news")
        t_gal = sota_app.table_name("gallery")
        news_cols, _ = sota_app.table_columns(conn, t_news)
        gal_cols, _ = sota_app.table_columns(conn, t_gal)

        inserted = 0
        skipped = 0
        for entry in MAMNON_CASE_STUDIES:
            assert (upload_news / entry["photo"]).is_file(), f"Missing photo: {entry['photo']}"
            cur.execute(
                f"SELECT id FROM `{t_news}` WHERE type=%s AND tenkhongdauvi=%s LIMIT 1",
                (CASE_TYPE, entry["slug"]),
            )
            existing = cur.fetchone()
            if existing:
                skipped += 1
                continue

            row_data = {
                "type": CASE_TYPE,
                "tenvi": entry["title"],
                "tenkhongdauvi": entry["slug"],
                "motavi": entry["summary"],
                "noidungvi": entry["body"],
                "photo": entry["photo"],
                "diachi": entry["address"],
                "nghenghiep": entry["role"],
                "stt": entry["stt"],
                "hienthi": 1,
                "noibat": 1,
                "ngaytao": now - (4 - entry["stt"]) * 86400,
                "sites": "mamnon",
            }
            filtered = {k: v for k, v in row_data.items() if k in news_cols}
            keys = list(filtered.keys())
            cur.execute(
                f"INSERT INTO `{t_news}` ({','.join(f'`{k}`' for k in keys)}) VALUES ({','.join(['%s'] * len(keys))})",
                [filtered[k] for k in keys],
            )
            cs_id = int(cur.lastrowid)
            inserted += 1

            # Insert stats
            for idx, (label, val_text) in enumerate(entry["stats"], 1):
                g_row = {
                    "id_photo": cs_id,
                    "hash": "",
                    "com": "news",
                    "type": CASE_TYPE,
                    "kind": "man",
                    "val": "stats",
                    "tenvi": label,
                    "link_video": val_text,
                    "photo": "",
                    "stt": idx,
                    "hienthi": 1,
                    "ngaytao": now,
                }
                gf = {k: v for k, v in g_row.items() if k in gal_cols}
                gkeys = list(gf.keys())
                cur.execute(
                    f"INSERT INTO `{t_gal}` ({','.join(f'`{k}`' for k in gkeys)}) VALUES ({','.join(['%s'] * len(gkeys))})",
                    [gf[k] for k in gkeys],
                )

            # Insert quote
            quote_text, quote_author = entry["quote"]
            q_row = {
                "id_photo": cs_id,
                "hash": "",
                "com": "news",
                "type": CASE_TYPE,
                "kind": "man",
                "val": "quote",
                "tenvi": quote_text,
                "link_video": quote_author,
                "photo": "",
                "stt": 1,
                "hienthi": 1,
                "ngaytao": now,
            }
            qf = {k: v for k, v in q_row.items() if k in gal_cols}
            qkeys = list(qf.keys())
            cur.execute(
                f"INSERT INTO `{t_gal}` ({','.join(f'`{k}`' for k in qkeys)}) VALUES ({','.join(['%s'] * len(qkeys))})",
                [qf[k] for k in qkeys],
            )

            # Insert real preschool gallery photos
            for idx, (g_photo, g_caption) in enumerate(entry["gallery"], 1):
                if not (upload_news / g_photo).is_file():
                    continue
                p_row = {
                    "id_photo": cs_id,
                    "hash": "",
                    "com": "news",
                    "type": CASE_TYPE,
                    "kind": "man",
                    "val": "case-study",
                    "tenvi": g_caption,
                    "link_video": "",
                    "photo": g_photo,
                    "stt": idx,
                    "hienthi": 1,
                    "ngaytao": now,
                }
                pf = {k: v for k, v in p_row.items() if k in gal_cols}
                pkeys = list(pf.keys())
                cur.execute(
                    f"INSERT INTO `{t_gal}` ({','.join(f'`{k}`' for k in pkeys)}) VALUES ({','.join(['%s'] * len(pkeys))})",
                    [pf[k] for k in pkeys],
                )

        conn.commit()
        print(f"Done: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()
