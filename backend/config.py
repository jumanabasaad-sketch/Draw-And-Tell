"""config.py - الإعدادات في مكان واحد: المشاعر، الحاجات، عناصر الرسمة، المسارات."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # مجلد المشروع
SPLITS = ROOT / "data" / "splits"                # الحوارات: train / val / test
MODELS = ROOT / "models"                         # النماذج المدرَّبة
DB_PATH = ROOT / "draw_and_tell.db"              # قاعدة البيانات
MODELS.mkdir(exist_ok=True)

EMOTIONS = ["سعادة", "حزن"]                      # نموذج أولي: مثل KIDO
NEEDS = ["مساعدة", "مكان هادئ", "اللعب", "الابتعاد", "لا أعرف"]
KIDO_LABELS = {"happiness": "سعادة", "sadness": "حزن"}   # أسماء مجلدات KIDO بالعربية

# عناصر الرسمة: العربية (للعرض) والإنجليزية (يفهمها CLIP)
ELEMENTS = {
    "طفل": "a child", "شخص بالغ": "an adult person", "مدرسة": "a school",
    "منزل": "a house", "حديقة": "a garden", "حيوان": "an animal",
    "سيارة": "a car", "كرة": "a ball", "مكان هادئ": "a quiet peaceful place",
}

# حفظ جلسات الأطفال: معطَّل افتراضياً حتى توافق الجامعة وتُجمع موافقات الأهل
STORE_SESSIONS = os.environ.get("STORE_SESSIONS") == "1"
KIDO_DIR = Path(r"C:\Users\Lenovo\Downloads\NLP\pythonProjectNLP\data\Dataset\Images\Emotion")
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")            # فارغ = لوحة المشرف معطّلة

REQUIRE_SPECIALIST_APPROVAL = os.environ.get('REQUIRE_SPECIALIST_APPROVAL') == '1'
