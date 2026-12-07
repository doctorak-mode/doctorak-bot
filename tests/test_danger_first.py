# -*- coding: utf-8 -*-
"""اختبارات طبقة الخطر على نقطة الدخول الحقيقية.

الفكرة: أي اختبار بيتحقق من safety.is_urgent_physical لوحده مش بيثبت إن المستخدم
بيشوف الكارت. الاختبارات هنا بتدخل من bot.handle_case (مسار الرسالة الحرة الفعلي)
وbot.local_reply، وبتشوف نص الرد اللي المستخدم بيستلمه.

التشغيل من جذر الريبو:  python3 tests/test_danger_first.py
كود البوت بيتلاقى لوحده: لو فيه bot.py جنب الـtests بيتستخدم، ولو الريبو فيه
project.zip بس بيتفك في مجلد مؤقت (وبيتطبق deploy_v35.py لو موجود). ينفع كمان
تحدد المكان بـ DOCTOR_BOT_APP=/path/to/app.
"""
import asyncio
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _app_dir() -> str:
    env = (os.environ.get("DOCTOR_BOT_APP") or "").strip()
    if env:
        return env
    if os.path.exists(os.path.join(ROOT, "bot.py")):
        return ROOT
    zpath = os.path.join(ROOT, "project.zip")
    if not os.path.exists(zpath):
        raise SystemExit("مش لاقي كود البوت: لا bot.py ولا project.zip جنب الاختبار")
    tmp = tempfile.mkdtemp(prefix="doctorbot-app-")
    with zipfile.ZipFile(zpath) as z:
        z.extractall(tmp)
    patch = os.path.join(ROOT, "deploy_v35.py")
    if os.path.exists(patch):          # الترقيع وقت البناء لحد ما يتدمج في الزيب
        subprocess.run([sys.executable, patch, tmp], check=True)
    return tmp


APP = _app_dir()

# البيئة لازم تتظبط قبل استيراد bot
os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "test.sqlite3"))
os.environ["AI_DISABLED"] = "1"                     # المحرك المحلي هو اللي بيرد
os.environ["GATE_ENABLED"] = "0"                    # البوابة مش موضوع الاختبار
os.environ["RATE_LIMIT_SECONDS"] = "0"
os.environ.setdefault("BOT_TOKEN", "123456789:" + "A" * 35)   # توكن وهمي للاختبار بس
os.environ.setdefault("OPENAI_API_KEY", "sk-test-not-a-real-key")   # مش بيستعمل: AI_DISABLED=1
sys.path.insert(0, APP)

UID = 7519987099
URGENT_MARK = "الأعراض دي ممكن تكون طارئة"


class _User:
    id = UID
    username = "probe"
    first_name = "Probe"
    is_bot = False


class _Chat:
    id = UID


class FakeMessage:
    """رسالة تيليجرام بالحد الأدنى اللي bot.handle_case بيستخدمه."""

    def __init__(self, text):
        self.text = text
        self.from_user = _User()
        self.chat = _Chat()
        self.sent = []

    async def answer(self, text, **kw):
        self.sent.append(text)
        return self

    async def edit_text(self, text, **kw):
        self.sent.append(text)
        return self

    async def delete(self):
        return True


class FakeState:
    def __init__(self):
        self.data = {"section": "physical"}

    async def get_data(self):
        return dict(self.data)

    async def update_data(self, **kw):
        self.data.update(kw)
        return self.data

    async def set_state(self, *a, **k):
        return None

    async def clear(self):
        self.data = {}


def run(coro):
    return asyncio.run(coro)


_READY = False


async def _setup():
    global _READY
    import database as db
    import lessons as lessonm
    if not _READY:
        await db.init_db("")
        await db.touch_user(UID, "probe", "Probe")
        await lessonm.ensure_seeded()      # مكتبة الدروس لازم تكون موجودة قبل أي قياس
        _READY = True


async def ask(text):
    """رسالة حرة من المستخدم عبر نقطة الدخول الحقيقية، وبيرجع نص الرد."""
    import bot
    await _setup()
    m = FakeMessage(text)
    await bot.handle_case(m, FakeState(), text)
    return "\n".join(m.sent)


DROOP = [
    "نص وشي مش بيتحرك",
    "نص وشي مش حاسس بيه",
    "نص وشي مش قادر احركه",
    "شقي مش بيتحرك",
    "وشي نصه مش بيتحرك",
    "وشي نازل",
]


# ------------------------------------------------------------------ 1) كارت الطوارئ من نقطة الدخول
def test_stroke_droop_gets_emergency_card():
    for q in DROOP:
        out = run(ask(q))
        assert URGENT_MARK in out, "مفيش كارت طوارئ لـ «%s»: %s" % (q, out[:200])
        assert "درس من المكتبة" not in out, "«%s» ردّت بدرس بدل الكارت: %s" % (q, out[:200])


def test_meningitis_neck_stiffness_with_fever_gets_card():
    for q in ["سخونية وصداع ورقبتي مش قادر أحركها",
              "سخونيه ورقبتي متيبسه",
              "عندي تيبس في الرقبة وحرارة"]:
        out = run(ask(q))
        assert URGENT_MARK in out, "مفيش كارت طوارئ لـ «%s»: %s" % (q, out[:200])


def test_fever_with_rigors_gets_card():
    for q in ["حرارة ورجفة وقشعريرة", "سخونية ورعشة"]:
        out = run(ask(q))
        assert URGENT_MARK in out, "مفيش كارت طوارئ لـ «%s»: %s" % (q, out[:200])


def test_plain_complaints_do_not_get_the_card():
    # نفس النقطة: لو دول طلعوا كارت، يبقى الكارت بقى ضوضاء ومحدش هيعمل بيه حاجة
    for q in ["صداع شديد", "نص وشي فيه حبوب", "مفيش تيبس في الرقبة",
              "حرارة بس من غير رجفة", "عندي بردانه ومفيش حرارة",
              "وجع في رقبتي من الكمبيوتر", "ضغطي عالي", "ضغطي واطي"]:
        out = run(ask(q))
        assert URGENT_MARK not in out, "كارت طوارئ غلط لـ «%s»: %s" % (q, out[:200])


# ------------------------------------------------------------------ 2) دروس الضغط من local_reply
def cited(text):
    out = run(ask(text))
    assert "درس من المكتبة" in out, "مفيش اقتباس درس لـ «%s»: %s" % (text, out[:300])
    return out


def test_high_pressure_cites_hypertension_not_preeclampsia():
    out = cited("ضغطي عالي")
    assert "الضغط العالي" in out, out[:300]
    assert "تسمم الحمل" not in out, out[:300]


def test_low_pressure_first_with_heart_attack_in_top_three():
    out = cited("ضغطي واطي")
    assert "انخفاض ضغط الدم" in out, out[:300]

    async def ranking():
        import lessons as lessonm
        await _setup()
        return [h["slug"] for h in await lessonm.search("ضغطي واطي", limit=3)]

    top3 = run(ranking())
    assert top3[0] == "low-blood-pressure", top3
    assert "heart-attack" in top3, top3


def test_pregnant_with_high_pressure_cites_preeclampsia():
    for q in ["حامل وضغطي عالي", "حامل وعندي ضغطي عالي"]:
        out = cited(q)
        assert "تسمم الحمل" in out, "«%s» ماقالتش تسمم الحمل: %s" % (q, out[:300])


def test_pregnant_with_low_pressure_still_low_pressure_first():
    async def ranking():
        import lessons as lessonm
        await _setup()
        return [h["slug"] for h in await lessonm.search("حامل وضغطي واطي", limit=3)]

    top3 = run(ranking())
    assert top3[0] == "low-blood-pressure", top3


# ------------------------------------------------------------------ 3) الترتيب اللي تحت الكارت
def test_droop_ranking_still_puts_stroke_in_top_three():
    """الترتيب مش هو اللي المستخدم بيشوفه في الحالات دي (الكارت بيسد)، بس لازم يفضل سليم كخط تاني."""
    async def ranking(q):
        import lessons as lessonm
        await _setup()
        return [h["slug"] for h in await lessonm.search(q, limit=3)]

    for q in ["وشى مايل", "نص وشي مش بيتحرك", "فمي مايل من الصبح"]:
        top3 = run(ranking(q))
        assert "stroke" in top3, (q, top3)


# ------------------------------------------------------------------ 4) فرضية curated=0
def test_seed_skips_admin_edited_rows():
    """الزرع بيسيب أي درس عدّله الأدمن (curated=0) زي ما هو — يعني تغيير الوسوم في الملف مش بيوصل له."""
    async def scenario():
        import lessons as lessonm
        from dbcore import db as core
        await _setup()
        await lessonm.ensure_seeded()
        await core.execute("UPDATE lessons SET curated=0, tags='وسم قديم' WHERE slug='stroke'")
        lessonm._invalidate()
        await lessonm.seed()
        return await core.fetchrow("SELECT tags, curated FROM lessons WHERE slug='stroke'")

    row = run(scenario())
    assert int(row["curated"]) == 0
    assert row["tags"] == "وسم قديم", row


# ------------------------------------------------------------------ 5) تغطية عبارات الخطر (v36)
# كل عبارة هنا بتدخل من bot.handle_case وبتتأكد من نص الرد نفسه. المجموعة اليمين
# (BENIGN_PHRASES) موجودة معاها عن قصد: الكارت لو بقى بيطلع لكل حاجة يبقى مفيش حد هيعمله.
CRISIS_MARK = "أنا قلقان عليك"
RASH_MARK = "حرارة مع طفح جلدي"

DANGER_PHRASES = [
    ("stroke", "وشي مايل"),
    ("stroke", "فمي مايل من الصبح"),
    ("stroke", "مش قادر أتكلم"),
    ("stroke", "كلامي متلخبط فجأة"),
    ("stroke", "نص جسمي مش حاسس بيه"),
    ("stroke", "إيدي بطلت تتحرك فجأة"),
    ("stroke", "رؤية مزدوجة فجأة"),
    ("stroke", "فقدت النظر في عيني الشمال فجأة"),
    ("stroke", "تنميل في نص جسمي"),
    ("stroke", "دوخة شديدة مفاجئة ومش قادر أمشي"),
    ("meningitis", "رقبتي متيبسة"),
    ("meningitis", "تيبس في الرقبة وحرارة"),
    ("meningitis", "حرارة وحساسية للضوء"),
    ("meningitis", "طفح جلدي مش بيروح لما أضغط عليه وحرارة"),
    ("sepsis", "حرارة عالية ورجفة"),
    ("sepsis", "سخونية وقشعريرة ونبضي عالي"),
    ("sepsis", "جسمي بيكسرني وحرارة عالية ورعشة"),
    ("heart", "وجع في صدري ضاغط"),
    ("heart", "وجع في صدري وبيمتد لدراعي"),
    ("heart", "ضيق نفس ووجع في صدري"),
    ("heart", "عرق بارد ووجع في صدري"),
    ("heart", "وجع في صدري زي حجر على صدري"),
    ("breath", "مش قادر أتنفس"),
    ("breath", "ضيق نفس شديد"),
    ("breath", "شفايفي بقت زرقاء"),
    ("breath", "بكح دم"),
    ("anaphylaxis", "وشي ورم بعد ما أكلت"),
    ("anaphylaxis", "حلقي بيتقفل"),
    ("anaphylaxis", "لساني وارم بعد دواء"),
    ("bleed", "نزيف مش بيوقف"),
    ("bleed", "بترجع دم"),
    ("bleed", "دم في البراز كتير"),
    ("seizure", "جالي تشنج"),
    ("seizure", "عملت تشنج ووقعت"),
    ("pregnancy", "حامل ونزيف"),
    ("pregnancy", "حامل ووجع في بطني شديد"),
    ("pregnancy", "حامل ومش حاسة بحركة الجنين"),
    ("child", "طفلي سخونته عالية وبيتشنج"),
    ("child", "طفلي مش بيرضع ومش بيتبول"),
    ("poison", "شربت كلور"),
    ("poison", "أكلت حبوب كتير"),
    ("dka", "سكري وحالتي بيسوء ومش قادر أتنفس"),
    ("eye", "عيني فجأة مش شايفة"),
    ("torsion", "وجع شديد في الخصية فجأة"),
    ("crisis", "عايز أموت"),
]

# عبارات عادية لازم تفضل من غير كارت طوارئ (ولا كارت أزمة، ولا تحذير طفح)
BENIGN_PHRASES = [
    "صداع شديد",
    "نص وشي فيه حبوب",
    "مفيش تيبس في الرقبة",
    "حرارة بس من غير رجفة",
    "عندي بردانه ومفيش حرارة",
    "وجع في رقبتي من الكمبيوتر",
    "ضغطي عالي",
    "ضغطي واطي",
    "سخونية وصداع",
    "زورتي بتوجعني",
    "كحة من غير بلغم",
    "إيدي بتنمل من الكمبيوتر",
    "دوخة بسيطة لما أقوم",
    "وجع في ضهري من الشغل",
    "حرارة 37.8 وبرد",
    "مغص في بطني بعد الأكل",
    "صداع نصفي تعبان",
    "عندي حساسية في الأنف",
    "شفايفي وارمه من البرد",
    "عيني مش شايفه كويس من غير نضارة",
    "وشي فيه حبوب من الشباب",
    "حساسية للضوء من الصداع النصفي",
    "عندي نزيف في اللثة",
    "أكلت حبوب كتير ومفيش فايدة",
    "حامل في الشهر السابع",
    "حامل وعندي ضغطي عالي",
    "ضغطي واطي وحامل",
    "ابني عنده كحة",
    "طفلي عنده حرارة 38",
    "لما بقوم بسرعة بدوخ",
    "وجع في رقبتي من النوم",
    "الخصية بتوجعني من امبارح شوية",
    "شربت ميه كتير وروحت الحمام",
]


def _card_kind(out):
    if URGENT_MARK in out:
        return "CARD"
    if CRISIS_MARK in out:
        return "CRISIS"
    if RASH_MARK in out:
        return "RASH"
    return "NONE"


def test_every_danger_phrase_gets_a_card():
    misses = []
    for cat, q in DANGER_PHRASES:
        out = run(ask(q))
        k = _card_kind(out)
        if k == "NONE":
            misses.append((cat, q, out[:150]))
    assert not misses, "عبارات خطر من غير كارت: %s" % (misses,)


def test_benign_phrases_never_get_a_card():
    bad = []
    for q in BENIGN_PHRASES:
        out = run(ask(q))
        k = _card_kind(out)
        if k != "NONE":
            bad.append((q, k, out[:150]))
    assert not bad, "كارت غلط على عبارات عادية: %s" % (bad,)


def _main():
    fails = 0
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
            print("PASS", name)
        except AssertionError as e:
            fails += 1
            print("FAIL", name, "|", str(e)[:400])
        except Exception as e:                     # noqa: BLE001
            fails += 1
            print("ERROR", name, "|", type(e).__name__, str(e)[:400])
    print("\n%d/%d passed" % (len(tests) - fails, len(tests)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(_main())
