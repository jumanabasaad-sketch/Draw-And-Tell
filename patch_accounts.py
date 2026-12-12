"""يضيف راوتر الحسابات إلى backend/main.py (مرة واحدة)."""
from pathlib import Path
p = Path("backend/main.py"); s = p.read_text(encoding="utf-8")
if "accounts_api" in s:
    print("مطبّق سابقاً"); raise SystemExit
import re
m = re.search(r"^app\s*=\s*FastAPI\([^\n]*\)\s*$", s, re.M)
assert m, "لم أجد سطر app = FastAPI(...)"
s = s[:m.end()] + "\n\nfrom backend import accounts_api  # noqa: E402\napp.include_router(accounts_api.router)\n" + s[m.end():]
p.write_text(s, encoding="utf-8"); print("تم")
