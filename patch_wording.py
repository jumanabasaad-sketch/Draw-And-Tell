"""يحذف جملة (تختلف عن كلام الطفل...) من App.jsx."""
import pathlib
p = pathlib.Path("frontend/src/App.jsx"); s = p.read_text(encoding="utf-8")
old = '            {differs && " — تختلف عن كلام الطفل؛ كلام الطفل هو الأهم"}'
if old not in s:
    print("مطبّق سابقاً أو النص مختلف")
else:
    p.write_text(s.replace(old + "\n", "").replace(old, ""), encoding="utf-8"); print("تم")
