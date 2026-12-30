#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
report_html.py — يبني results/units/REPORT.html من results/units/REPORT.md.

أمر واحد:
    python3 results/units/scripts/report_html.py

المحوّل هو نفسه اللي بيستخدمه scripts/words_report.py (الدالة md_to_html)،
ومستورد منها مش منسوخ، عشان يبقى في المستودع محوّل واحد بدل نسخة تالتة.
السكربت بيقرا REPORT.md وبيحوّله HTML بس؛ مفيش سطر ولا رقم في REPORT.md بيتغيّر،
ومفيش أي ملف تاني بيتكتب.
"""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / "prepared").is_dir())
MD = ROOT / "results" / "units" / "REPORT.md"
OUT = ROOT / "results" / "units" / "REPORT.html"
TITLE = "تثبيت وحدة الرمز — التقرير النهائي"


def load_md_to_html():
    """محمّل المحوّل من scripts/words_report.py من غير تشغيل main() ولا قراءة أي مدخل."""
    spec = importlib.util.spec_from_file_location(
        "words_report", ROOT / "scripts" / "words_report.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.md_to_html


def main():
    md = MD.read_text(encoding="utf-8")
    html = load_md_to_html()(md, title=TITLE)
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(html)} bytes) from {MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
