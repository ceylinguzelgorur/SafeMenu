"""openapi.json'u koddan üretir (KARARLAR §7: elle yazılmaz).

Kullanım:  python scripts/export_openapi.py          -> openapi.json'u yazar
           python scripts/export_openapi.py --check  -> fark varsa hata (CI için)
Uygulama yalnızca import edilir; veritabanına bağlanmaz.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import create_app

TARGET = ROOT / "openapi.json"


def render() -> str:
    schema = create_app().openapi()
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    content = render()
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != content:
            print("openapi.json güncel değil: python scripts/export_openapi.py")
            return 1
        print("openapi.json güncel.")
        return 0
    TARGET.write_text(content, encoding="utf-8", newline="\n")
    print(f"yazıldı: {TARGET.name}")
    return 0


if __name__ == "__main__":
    # Çıktı bir dosyaya yönlendirilince Windows kod sayfası (ör. cp1256) Türkçe
    # harfleri yazamaz; çıktı her ortamda UTF-8 olsun.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
