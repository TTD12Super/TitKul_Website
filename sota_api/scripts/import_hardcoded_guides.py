"""Import the HDSD documents that used to be hard-coded in the websites into Sota.

Creates rows in the per-website guide collections (guide-main / guide-mamnon /
guide-phothong). Idempotent: a document already present (same type + link) is skipped.

Run: cd sota_api && .venv/bin/python scripts/import_hardcoded_guides.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as sota_app  # noqa: E402

DRIVE = "https://drive.google.com/file/d/{}/view?usp=sharing"
WEB_PRIMARY = ("website", "Tài liệu chung", "Hướng dẫn sử dụng Website cho cấp Tiểu học", DRIVE.format("1sxVD0rt2He387DoVeGirUl55f1d69QS5"))
WEB_SECONDARY = ("website", "Tài liệu chung", "Hướng dẫn sử dụng Website cho cấp THCS – THPT", DRIVE.format("1O9hCepX8U3Yn1AFMRSMOf39dezvpR-Ej"))
WEB_PRESCHOOL = ("website", "Tài liệu chung", "Hướng dẫn sử dụng Website cho cấp Mầm non", DRIVE.format("1I7AsGu1PPVO-XJL8cz26R4I8lM4J3apB"))
MINI_TEACHER = ("miniapp", "Giáo viên", "Hướng dẫn sử dụng MiniApp dành cho Giáo viên", DRIVE.format("1FX3pPAriobw-nlCSolNa7yVRO59dbDPD"))
MINI_PARENT = ("miniapp", "Phụ huynh", "Hướng dẫn sử dụng MiniApp dành cho Phụ huynh", DRIVE.format("1eIxK6CDKpaxJwQgQkdaeJBqACRjfvGkK"))
MINI_VIDEO = ("miniapp", "Giáo viên & Phụ huynh", "Video hướng dẫn MiniApp cho Giáo viên và Phụ huynh", DRIVE.format("1AOO1RarCxX9apXDsepRLPQIJLPSNkvxn"))

PLAN: dict[str, list[tuple[str, str, str, str]]] = {
    # Exactly what each website showed from its hard-coded list.
    "guide-main": [WEB_PRIMARY, WEB_SECONDARY, WEB_PRESCHOOL, MINI_TEACHER, MINI_PARENT, MINI_VIDEO],
    "guide-mamnon": [WEB_PRESCHOOL, MINI_TEACHER, MINI_PARENT, MINI_VIDEO],
    "guide-phothong": [WEB_PRIMARY, WEB_SECONDARY],
}


def existing_links(guide_type: str) -> set[str]:
    with sota_app.connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT link FROM `{sota_app.table_name('news')}` WHERE type=%s", (guide_type,))
        return {str(row["link"] or "").strip() for row in cur.fetchall()}


def main() -> None:
    created = skipped = 0
    for guide_type, docs in PLAN.items():
        present = existing_links(guide_type)
        for order, (product, audience, title, link) in enumerate(docs, start=1):
            if link in present:
                skipped += 1
                print(f"skip   {guide_type:15} {title}")
                continue
            payload = sota_app.ContentSavePayload(data={
                "tenvi": title, "diachi": product, "nghenghiep": audience,
                "link": link, "video": "", "stt": order, "hienthi": 1,
            })
            result = sota_app.save_content_row("news", guide_type, payload)
            created += 1
            print(f"create {guide_type:15} #{result['id']} {title}")
    print(f"done: {created} created, {skipped} already present")


if __name__ == "__main__":
    main()
