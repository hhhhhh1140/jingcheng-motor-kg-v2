"""Export self-contained interactive HTML viewer by injecting unified_kg_v2.json into template.html."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
KG_PATH = ROOT / "data" / "unified_kg_v2.json"
TPL_PATH = ROOT / "viewer" / "template.html"
OUT_PATH = ROOT / "viewer" / "index.html"


def main():
    kg = json.loads(KG_PATH.read_text(encoding="utf-8"))
    tpl = TPL_PATH.read_text(encoding="utf-8")
    payload = json.dumps(kg, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("/*__KG_DATA__*/null", payload)
    OUT_PATH.write_text(html, encoding="utf-8")
    print(f"EXPORTED VIEWER | {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
