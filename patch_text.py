"""يزيل عبارة «غير متأكد، راجعي بعناية» بجانب نسبة كلام الطفل في صفحة التأكيد."""
import pathlib
p = pathlib.Path("frontend/src/App.jsx")
s = p.read_text(encoding="utf-8")
old = '{unsure && " — غير متأكد، راجعي بعناية"}'
if old not in s:
    print("App.jsx ← لا توجد العبارة (معدَّل سابقاً)")
else:
    p.write_text(s.replace(old, ""), encoding="utf-8")
    print("App.jsx ← تم التعديل")
