# -*- coding: utf-8 -*-
"""patch v35: طبقة الطوارئ للوش/السحائي/الرجفة + ترتيب الحمل + وسوم الجلطة.

السبب: رفع project.zip الثنائي من صفحة GitHub بيرجع 400، فالكوميتات النصية بس هي
اللي بتوصل. السكربت ده بيطبّق نفس التغييرات على الشجرة بعد فك الـzip وقت البناء.
لو شكل الكود مش زي المتوقع، السكربت بيفشل (exit 1) عشان البناء يفشل بصوت عالي
بدل ما ينشر بوت ناقص.

التشغيل: python3 deploy_v35.py /app
"""
import io
import json
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/app"

PATTERNS = '''    r"(avale|bu|ingere) (du poison|de l'eau de javel|un pesticide)|pris trop de (cachets|medicaments)",
    # ---- نص الوش مش بيتحرك: «نص وشي مش بيتحرك» كان بيرجع شلل بيل من غير كارت طوارئ (أسوأ رد في البوت)
    r"(نص|نصف|شقي|شمال|يمين) ?(وشي|وش|الوش|وجهي|الوجه).{0,30}(مش|ما|مب(قاش|قتش|قي)|بطل|وقف|مابقاش).{0,20}(بيتحرك|يتحرك|بتتحرك|تتحرك|حاسس|بيتحس|بينمل|قادر ا?حرك)",
    r"(وشي|الوش|وجهي|الوجه) .{0,12}نص(ه)?.{0,12}(مش|ما).{0,12}(بيتحرك|يتحرك|حاسس|بينمل)",
    r"(شقي|نصي) (مش|ما|بطل) (بيتحرك|بتتحرك|حاسس بيه|بيتحس)",
    r"(وشي|فمي|نص وشي) (نازل|نازله|بينزل|سايب|سايبه)",
    # ---- رقبة متيبسة أو مش قادرة تتحرك (سحائي): «سخونية وصداع ورقبتي مش قادر أحركها» مكانش بياخد كارت
    r"(رقبتي|رقبه|الرقبه) .{0,20}(مش|ما) (قادر|قادره|عارف|عرفه|بقدر|عرف) (ا?حرك|ا?لف|ا?نزل)",
    r"(مش|ما) (قادر|قادره|عارف) (ا?حرك|ا?لف) (رقبتي|رقبتى)",
    r"(رقبتي|رقبه|الرقبه) (مت(يبه|يبس|يبسه)|ناشفه|متيبسه)",
    r"مش قادر احط دقني علي صدري",
    r"فقدت (ال)?وعي|غبت عن الوعي|(اغمي|اغمى|اغم) عليا",
    r"(half|one side of) (my )?face.{0,25}(won'?t|doesn'?t|can'?t|not) (move|moving|work)",
    # ---- v36: جلطة — الكلام، نص الجسم، الحركة، النظر (كل واحدة كانت بترجع درس عادي بدل الكارت)
    r"(مش|ما|مبقاش|مبقتش) (قادر|قادره|عارف|عرفه|بقدر) (ا?تكلم|اطلع كلمه)",
    r"كلامي (متلخبط|ملخبط|بايظ|مش مفهوم|مش مظبوط)",
    r"(نص|نصف|شقي) (جسمي|بدني).{0,20}(مش حاسس|مش بيتحرك|بطل|وقف|مش قادر)",
    r"تنميل (في |ف )?(نص|نصف|شقي) (جسمي|بدني)",
    r"(ايدي|رجلي|دراعي|صوابعي) (بطلت|بطل|وقفت|وقف) (تتحرك|يتحرك|تشيل|شغلها)",
    r"رويه (مزدوجه|مضاعفه)|بشوف (حاجتين|دبل|صورتين)",
    r"(فقدت|راح|اختفى|اختفا) (ال)?نظر|(عيني|عينى) (فجاه|فجأه) (مش شايفه|بقت مش شايفه)|(عيني|عينى) (مش شايفه|بقت مش شايفه) (خالص|حاجه|تماما)",
    r"دوخه (شديده|رهيبه|جامده).{0,30}(مش قادر|مش عارف|مش قادره) (امشي|اقف|اتوازن)",
    # ---- v36: دم في الكحة أو في البراز
    r"(بكح|بتكح|كحيت|بسعل) (دم|دماء|بدم)|دم (في|مع) (ال)?براز|(ال)?براز فيه دم",
    # ---- v36: حساسية مفرطة — ورم الوش/اللسان/الحلق، وقفل الحلق
    r"(وشي|وجهي|لساني|حلقي|زوري) (ورم|وارم|متورم|رامي|منفوخ|انتفخ|بيورم)",
    r"(حلقي|زوري|الحلق|الزور) (بيتقفل|بيقفل|بينقفل|قافل|مقفول)",
    # ---- v36: نزيف مش بيوقف
    r"نزيف.{0,15}(مش|ما) (بيوقف|بيقف|بيتوقف|وقف|بيخف)",
    # ---- v36: تشنج بالعامية
    r"(جالي|جاتني|جت لي|حصل لي|عملت) (تشنج|تشنجات)|(اغمي|وقعت) (و)?(اتشنجت|بيتشنج)",
    # ---- v36: حمل — نزيف، وجع شديد، الجنين مش بيتحرك
    r"(حامل|حمل).{0,40}(نزيف|(وجع|الم|مغص).{0,20}(شديد|فجاه|مش محتمل))",
    r"(نزيف|(وجع|الم|مغص).{0,20}(شديد|فجاه)).{0,30}(حامل|في الحمل)",
    r"(مش حاسه|مفيش|وقفت) (ب)?(حركه|حركة) (ال)?جنين|(ال)?جنين (مش بيتحرك|وقفت حركته)|حركه الجنين (قلت|وقفت|بقت اقل)",
    # ---- v36: جفاف الرضيع
    r"(طفلي|ابني|بنتي|الطفل|الرضيع|رضيع).{0,40}(مش بيرضع|رفض الرضاعه|مش بيتبول|مش بيعمل حمام|مش بيصحى|جسمه ساقع)",
    # ---- v36: تسمم
    r"(شربت|بلعت|ابتلعت|اخدت|خدت|اكلت) (كلور|ميه نار|فنيك|بنزين|كيروسين|سولار|ماده سامه|مبيد|سم|منظف)",
    r"(اخدت|خدت|اكلت|بلعت) (حبوب|اقراص|برشام|دوا) كتير|(اخدت|خدت) (جرعه|جرعات) (كبيره|زياده|كتير)",
    # ---- v36: وجع خصية مفاجئ
    r"(وجع|الم) (شديد|رهيب|مش محتمل) (في |ف )?(ال)?خصيه|(ال)?خصيه (وجعها شديد|بتوجعني).{0,25}(فجاه|شديد|مش محتمل|مش قادر اقف)",
]'''

NEW_FN = '''def is_urgent_physical(text: str) -> bool:
    t = norm(text)
    for r in _URGENT_RE:
        for m in r.finditer(t):
            if any(w in m.group(0) for w in _NEG_WORDS):   # «كحة ناشفة من غير ضيق نفس»
                continue
            if not _negated_at(t, m.start()) and not _negated_after(t, m.end()):
                return True
    # عرضين مع بعض = خطر: حرارة + رقبة متيبسة (سحائي)، حرارة + رجفة/قشعريرة (عدوى في الدم)،
    # وحرارة + حساسية للضوء (سحائي كمان — v36)
    if _pair_with_fever(t, _NECK_W) or _pair_with_fever(t, _RIGOR_W) or _pair_with_fever(t, _LIGHT_W):
        return True
    return False


# ---------------------------------------------------------------- اجتماع عرضين = خطر (حرارة + علامة)
# تيبس الرقبة لوحده علامة خطر (موجود فوق في القائمة)، ومع حرارة يبقى سحائي.
# الرجفة/القشعريرة مع الحرارة علامة عدوى بكتيرية في الدم محتاجة طوارئ. «بردانه» لوحدها مش داخلة:
# في المصري «سخونية وبرد» وصف برد عادي، والقشعريرة/الرعشة هي اللي بتفرق.
_FEVER_W = re.compile(norm(r"سخونيه|سخونه|حراره|حمي|سخن|fever|temperature"))
_RIGOR_W = re.compile(norm(r"رجفه|رعشه|قشعريره|بتكسف|chills|rigors|shivering"))
_NECK_W = re.compile(norm(
    r"تيبس (في )?(ال)?رقبه|(رقبتي|رقبه|الرقبه) .{0,20}(مش|ما) (قادر|قادره|عارف|عرفه|بقدر|عرف) (ا?حرك|ا?لف|ا?نزل)|"
    r"(رقبتي|رقبه|الرقبه) (مت(يبه|يبس|يبسه)|ناشفه|متيبسه)|(مش|ما) (قادر|قادره|عارف) (ا?حرك|ا?لف) (رقبتي|رقبتى)|"
    r"مش قادر احط دقني علي صدري|stiff neck|neck (is )?stiff"))
_LIGHT_W = re.compile(norm(
    r"حساسيه (للضوء|من الضوء|علي الضوء)|الضوء بيوجعني|(مش قادر|مش قادره) (افتح|اطلع) عيني من الضوء|"
    r"light hurts|photophobia"))
_COMBO_WINDOW = 60      # أقصى مسافة بين الحرارة والعلامة التانية في نفس الرسالة


def _neg_before_strict(t: str, start: int, window: int = 14) -> bool:
    """نفي لازق بالكلمة اللي بعدها مباشرة، من غير استدراك: «حرارة بس من غير رجفة» نفي للرجفة."""
    return any(w in t[max(0, start - window):start] for w in _NEG_WORDS)


def _pair_with_fever(t: str, other) -> bool:
    """الحرارة + علامة تانية في نفس الرسالة، والاتنين مش منفيين."""
    f = _FEVER_W.search(t)
    if not f or _neg_before_strict(t, f.start()):
        return False
    for m in other.finditer(t):
        if any(w in m.group(0) for w in _NEG_WORDS):
            continue
        if _neg_before_strict(t, m.start()) or _negated_after(t, m.end()):
            continue
        if abs(m.start() - f.start()) <= _COMBO_WINDOW:
            return True
    return False'''

OLD_FN = '''def is_urgent_physical(text: str) -> bool:
    t = norm(text)
    for r in _URGENT_RE:
        for m in r.finditer(t):
            if any(w in m.group(0) for w in _NEG_WORDS):   # «كحة ناشفة من غير ضيق نفس»
                continue
            if not _negated_at(t, m.start()) and not _negated_after(t, m.end()):
                return True
    return False'''

PREG_BLOCK = '''        if sc >= 40:
            scored.append((sc, r, pre))

    # الحامل اللي بتسأل: الدرس الخاص بالحمل هو الصح لو قريب من الأول.
    # «حامل وضغطي عالي» كانت بتطلع «الضغط العالي» بفرق نقطتين عن «تسمم الحمل»،
    # و«حامل وعندي ضغطي عالي» بتطلع تسمم الحمل — الفرق كان في كلمة زيادة بس.
    # الفرق المسموح صغير (8) عن قصد: «حامل وضغطي واطي» لازم تفضل «انخفاض الضغط» الأول.
    if preg_ok and scored:
        best = max(item[0] for item in scored)
        for i, (sc, r, pre) in enumerate(scored):
            if pre.get("pregnancy_only") and best - 8 <= sc < best:
                scored[i] = (best + 1.0, r, pre)
'''


def _v36_block() -> str:
    """إضافات v36 واخدة من نفس PATTERNS (من غير تكرار)، عشان الشجرة المتطبّق عليها v35 تتطوّر مش تتستبدل."""
    return PATTERNS[PATTERNS.index("    # ---- v36:"):PATTERNS.rindex("\n]")]


_TAIL_V35 = '    r"(half|one side of) (my )?face.{0,25}(won\'?t|doesn\'?t|can\'?t|not) (move|moving|work)",\n]'
_IF_V35 = ("    # عرضين مع بعض = خطر: حرارة + رقبة متيبسة (سحائي)، حرارة + رجفة/قشعريرة (عدوى في الدم)\n"
           "    if _pair_with_fever(t, _NECK_W) or _pair_with_fever(t, _RIGOR_W):\n        return True")
_IF_V36 = ("    # عرضين مع بعض = خطر: حرارة + رقبة متيبسة (سحائي)، حرارة + رجفة/قشعريرة (عدوى في الدم)،\n"
           "    # وحرارة + حساسية للضوء (سحائي كمان — v36)\n"
           "    if _pair_with_fever(t, _NECK_W) or _pair_with_fever(t, _RIGOR_W) or _pair_with_fever(t, _LIGHT_W):\n        return True")
_COMBO_V35 = "_COMBO_WINDOW = 60      # أقصى مسافة بين الحرارة والعلامة التانية في نفس الرسالة"
_LIGHT_DEF = ('_LIGHT_W = re.compile(norm(\n'
              '    r"حساسيه (للضوء|من الضوء|علي الضوء)|الضوء بيوجعني|(مش قادر|مش قادره) (افتح|اطلع) عيني من الضوء|"\n'
              '    r"light hurts|photophobia"))\n' + _COMBO_V35)


def patch_safety():
    p = ROOT + "/safety.py"
    s = io.open(p, encoding="utf-8").read()
    if "_pair_with_fever" in s:
        if "_LIGHT_W" in s:
            print("safety.py: already patched")
            return
        # شجرة متطبّق عليها v35 بس: نزوّد إضافات v36 فوق اللي موجود، ومش بنلمس القديم
        assert _TAIL_V35 in s, "safety.py: v35 tail anchor missing"
        s = s.replace(_TAIL_V35, _TAIL_V35[:-2] + "\n" + _v36_block() + "\n]", 1)
        assert _IF_V35 in s, "safety.py: v35 combo anchor missing"
        s = s.replace(_IF_V35, _IF_V36, 1)
        assert _COMBO_V35 in s, "safety.py: v35 combo window anchor missing"
        s = s.replace(_COMBO_V35, _LIGHT_DEF, 1)
        assert "_LIGHT_W" in s and "v36: جلطة" in s
        io.open(p, "w", encoding="utf-8").write(s)
        print("safety.py: v36 extension applied")
        return
    anchor1 = '    r"(avale|bu|ingere) (du poison|de l\'eau de javel|un pesticide)|pris trop de (cachets|medicaments)",\n]'
    assert anchor1 in s, "safety.py: urgent-pattern anchor missing"
    s = s.replace(anchor1, PATTERNS, 1)
    assert OLD_FN in s, "safety.py: is_urgent_physical anchor missing"
    s = s.replace(OLD_FN, NEW_FN, 1)
    assert "_pair_with_fever" in s and "_LIGHT_W" in s and "v36: جلطة" in s
    io.open(p, "w", encoding="utf-8").write(s)
    print("safety.py: patched")


def patch_lessons():
    p = ROOT + "/lessons.py"
    s = io.open(p, encoding="utf-8").read()
    if "pregnancy_only\") and best - 8" in s:
        print("lessons.py: already patched")
        return
    anchor = """        if sc >= 40:
            scored.append((sc, r, pre))
"""
    assert anchor in s, "lessons.py: score anchor missing"
    s = s.replace(anchor, PREG_BLOCK, 1)
    assert "pregnancy_only\") and best - 8" in s
    io.open(p, "w", encoding="utf-8").write(s)
    print("lessons.py: patched")


def patch_tags():
    p = ROOT + "/data/lessons.json"
    d = json.load(io.open(p, encoding="utf-8"))
    rows = d if isinstance(d, list) else (d.get("records") or d.get("lessons"))
    extra = ["نص وشي", "نص الوش", "نص وجهي", "نص وشي مش بيتحرك",
             "وشي نصه مش بيتحرك", "شقي مش بيتحرك", "مش بيتحرك"]
    target = [r for r in rows if r.get("slug") == "stroke"]
    assert target, "lessons.json: stroke entry missing"
    row = target[0]
    tags = (row.get("tags") or "").strip()
    have = [x for x in extra if x not in tags]
    if not have:
        print("lessons.json: already patched")
        return
    row["tags"] = (tags + " " + " ".join(have)).strip()
    io.open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
    print("lessons.json: stroke tags patched")


patch_safety()
patch_lessons()
patch_tags()
print("v35 patch done")
