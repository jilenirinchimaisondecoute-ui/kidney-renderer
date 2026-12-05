"""خط إنتاج فيديوهات الصفحة (فيسبوك/إنستغرام): 3 أفكار يومياً بالتدوير من 5 أفكار معتمدة.

يعيد استخدام نفس أدوات مشروع الكلى (Gemini، render.py، بوت تيليغرام، نظام ok / No).
يعمل بالأمر:  python pipeline.py page
"""
import json
import re
import traceback

import pipeline as P

PAGE_HISTORY = P.STATE / "page_history.json"
ANECDOTES = "page_anecdotes.txt"  # اختياري: قصص حقيقية من عملك، سطر لكل قصة (لفكرة «خلف الكواليس»)
PAGE_TIMES = ["13:00", "17:00", "21:00"]  # أوقات النشر المقترحة بتوقيت ليبيا
VIDEOS_PER_DAY = 3

# خاتمة ثابتة لفيديوهات الصفحة (تحلّ محل خاتمة الكلى «صدقة جارية»)
PAGE_OUTRO = {
    "text": "تابع الصفحة ليصلك الجديد كل يوم",
    "narration": "إن أعجبك المحتوى فتابع الصفحة ليصلك الجديد كل يوم، وشاركه مع من تحب.",
    "concept": "",
}

# الأفكار الخمس المعتمدة: (المفتاح، الاسم، توجيهات الكتابة)
PAGE_CATEGORIES = [
    ("daily_tricks", "خدع يومية مبهرة",
     "حيلة ذكية تسهّل الحياة اليومية باستخدام أدوات الذكاء الاصطناعي. اشرح الفكرة بخطوات بسيطة مع مثال لطلب (Prompt) يكتبه المشاهد. "
     "لا تذكر أسماء أدوات أو ميزات محددة قد لا تكون موجودة أو لا يمكن التحقق منها؛ قل «أداة ذكاء اصطناعي محادثة» أو «تطبيق ذكاء اصطناعي»."),
    ("imagine_impossible", "تخيل المستحيل",
     "مشهد خيالي مذهل يثير الفضول ويدفع المتابع للمشاركة (عالم تحت الماء، مدينة في السحاب، رحلة في الزمن...). "
     "يُقدَّم صراحةً كخيال أو كتصور، وليس كحقيقة. أنهِه بسؤال يدعو المتابع لتخيّل شيء مشابه وكتابته في التعليقات."),
    ("future_jobs", "مستقبل المهن",
     "كيف ستتطور مهنة واحدة بفضل التقنية بطريقة ملهمة (لا مخيفة). استخدم عبارات توقّع مثل «قد» و«يُتوقع»، "
     "ولا تذكر أرقاماً أو إحصاءات أو تواريخ محددة. أكّد دور الإنسان الذي لا تعوّضه الآلة."),
    ("weekly_challenge", "تحدي الأسبوع",
     "مسابقة بسيطة أو سؤال تفاعلي يزيد التعليقات: لغز، أو «أغرب طلب للذكاء الاصطناعي»، أو سؤال اختيار بين خيارين. "
     "اشرح التحدي بوضوح، واطلب الإجابة في التعليقات، وبلا جوائز مالية أو وعود."),
    ("behind_scenes", "خلف الكواليس",
     "موقف طريف أو مضحك يواجهه المرء أثناء العمل، لتقريب المسافة وبناء الثقة. بأسلوب خفيف ودافئ، "
     "ويُختم بسؤال للمتابعين عن موقف مشابه مرّ بهم."),
]
CAT_NAME = {c[0]: c[1] for c in PAGE_CATEGORIES}

# مفاتيح الصور المسموحة لفيديوهات الصفحة (تُستعمل فقط إن كانت معتمدة في approved.json)
PAGE_CONCEPT_AR = {
    "ai_robot": "روبوت وذكاء اصطناعي", "ai_brain": "دماغ رقمي", "smartphone": "هاتف ذكي",
    "laptop_work": "عمل على حاسوب", "futuristic_city": "مدينة مستقبلية", "space_planet": "الفضاء والكواكب",
    "underwater_city": "عالم خيالي تحت الماء", "flying_car": "سيارة طائرة", "fantasy_landscape": "منظر خيالي",
    "teacher_class": "معلم في الفصل", "students_study": "طلاب يدرسون", "books_reading": "قراءة الكتب",
    "engineer_work": "مهندس في العمل", "farmer_drone": "زراعة ذكية بطائرة مسيّرة", "office_team": "فريق عمل",
    "lightbulb_idea": "فكرة (مصباح)", "thinking_person": "شخص يفكر", "question_mark": "علامة استفهام",
    "trophy": "كأس وجائزة", "coffee_break": "استراحة قهوة", "clock_time": "ساعة ووقت",
    "social_media": "وسائل التواصل", "doctor_patient": "طبيب مع مريض", "nurse": "ممرضة",
    "hospital": "مستشفى", "cooking_home": "طبخ منزلي", "walking": "مشي ورياضة خفيفة",
}


def allowed_concepts():
    approved = P.load_json("approved.json", {})
    return {k: v for k, v in PAGE_CONCEPT_AR.items() if approved.get(k)}


def concepts_help(allowed):
    return "\n".join(f"- {k}: {v}" for k, v in allowed.items()) or "(لا توجد صور معتمدة بعد: اكتب concept فارغاً \"\" دائماً)"


def anecdote_for(today):
    try:
        lines = [x.strip() for x in open(ANECDOTES, encoding="utf-8").read().splitlines() if x.strip()]
    except OSError:
        return ""
    return lines[today.toordinal() % len(lines)] if lines else ""


def validate(idea, allowed, recent_titles):
    P.normalize_idea(idea)
    probs, total = [], 0
    scenes = idea.get("scenes") or []
    if not (5 <= len(scenes) <= 7):
        probs.append(f"عدد المشاهد {len(scenes)} (المطلوب 5 إلى 7)")
    for s in scenes:
        if not (s.get("text") or "").strip() or not (s.get("narration") or "").strip():
            probs.append("مشهد بلا text أو narration")
            continue
        total += P.words(s["narration"])
        if P.words(s["text"]) > 9:
            probs.append("نص الشاشة أطول من 9 كلمات")
        if s.get("concept") and s["concept"] not in allowed:
            s["concept"] = ""  # مفهوم غير معتمد -> بطاقة نصية آمنة
    if not (75 <= total <= 95):
        probs.append(f"عدد كلمات السرد {total} (المطلوب 75 إلى 95)")
    title = (idea.get("title") or "").strip()
    if not title or len(title) > 90:
        probs.append("العنوان مفقود أو طويل")
    dup = P.too_similar(title, recent_titles)
    if dup:
        probs.append(f"العنوان يشبه فكرة سابقة: {dup}")
    return probs


def clean_scenes(scenes):
    return [{"text": s["text"].strip(), "narration": s["narration"].strip(), "concept": s.get("concept", "") or ""}
            for s in scenes]


def generate_ideas(n, today, history):
    recent = [h.get("title", "") for h in history[-150:]]
    recent_topics = [h.get("topic", "") for h in history[-150:] if h.get("topic")]
    avoid = "\n".join(f"- {t}" for t in (recent + recent_topics)[-120:]) or "(لا شيء بعد)"
    base = today.toordinal() * n  # تدوير: 3 أفكار متتالية من الخمس، تتبدل يومياً
    cats = [PAGE_CATEGORIES[(base + i) % len(PAGE_CATEGORIES)] for i in range(n)]
    cats_txt = "\n".join(f"{i + 1}) {c[0]} — «{c[1]}»: {c[2]}" for i, c in enumerate(cats))
    story = anecdote_for(today)
    story_txt = ""
    if story and any(c[0] == "behind_scenes" for c in cats):
        story_txt = (f"\nلفئة behind_scenes استند إلى هذه القصة الحقيقية من صاحب الصفحة وصُغها بأسلوب ممتع دون تغيير وقائعها: «{story}»\n")
    elif any(c[0] == "behind_scenes" for c in cats):
        story_txt = "\nلفئة behind_scenes اكتب موقفاً طريفاً شائعاً في بيئة العمل، ولا تنسبه لشخص حقيقي بعينه.\n"
    allowed = allowed_concepts()

    prompt = f"""أنت مدير محتوى ومتخصص في فيديوهات قصيرة (فيسبوك وإنستغرام) لصفحة موجّهة لعموم الجمهور العربي، بالعربية الفصحى المبسطة (لغة بيضاء واضحة، بلا لهجات).
تاريخ اليوم: {today.isoformat()}. اكتب {n} فيديوهات، واحداً لكل فئة بالترتيب، واكتب في الحقل category مفتاح الفئة نفسه:
{cats_txt}
{story_txt}
قواعد صارمة:
- كل فيديو من 5 إلى 7 مشاهد، ومجموع كلمات حقول narration لكل فيديو بين 78 و92 كلمة (مدة الفيديو 40 إلى 50 ثانية).
- ابدأ بجملة جذب قوية تثير الفضول في أول 3 ثوانٍ، وأنهِ بدعوة للتفاعل أو سؤال.
- narration: الجملة التي ينطقها المعلق بالضبط في هذا المشهد (جمل قصيرة، تُنطق في 6 إلى 12 ثانية).
- text: عبارة قصيرة تظهر على الشاشة (لا تزيد عن 7 كلمات) تلخص المشهد.
- concept: مفتاح صورة من القائمة أدناه، ويجب أن تصوّر الصورة المعنى المنطوق في المشهد حرفياً. إن لم تتوفر صورة مطابقة تماماً فاكتب "" (فارغ). لا تختر صورة تقريبية أبداً.
- لا تذكر معلومات طبية أو مالية أو وعوداً بالربح، ولا إحصاءات أو أرقاماً لا يمكن التحقق منها، ولا أسماء شخصيات حقيقية.
- لا تكتب دعوة المتابعة الختامية (تُضاف تلقائياً في آخر كل فيديو).
- title: عنوان جذاب مباشر لا يتجاوز 70 حرفاً. caption: وصف للمنشور في جملتين (نص واحد). hashtags: 5 وسوم تبدأ بـ # مفصولة بمسافات (نص واحد وليس قائمة).
- topic: اسم الموضوع في 3 إلى 6 كلمات (لمنع التكرار لاحقاً).
- يجب أن تختلف العناوين والمواضيع عن هذه السابقة:
{avoid}

مفاتيح الصور المتاحة (concept):
{concepts_help(allowed)}

أخرج JSON فقط بهذا الشكل:
{{"ideas":[{{"category":"","topic":"","title":"","caption":"","hashtags":"","scenes":[{{"text":"","narration":"","concept":""}}]}}]}}"""

    good, tries, feedback = [], 0, ""
    while len(good) < n and tries < 3:
        tries += 1
        text, _ = P.gemini(prompt + feedback, json_mode=True, temperature=0.85)
        try:
            ideas = P.parse_json(text).get("ideas", [])
        except Exception as e:
            feedback = f"\n\nالمحاولة السابقة لم تكن JSON صالحاً ({e}). أعد الإخراج بشكل صحيح."
            continue
        problems = []
        for idea in ideas:
            if idea.get("category") not in CAT_NAME:
                idea["category"] = cats[min(len(good), n - 1)][0]
            if any(g["category"] == idea["category"] for g in good):
                continue
            probs = validate(idea, allowed, recent + [g["title"] for g in good])
            if probs:
                problems.append(f"«{idea.get('title', '?')}»: " + "؛ ".join(probs))
            else:
                good.append(idea)
        if len(good) < n:
            missing = [c[0] for c in cats if all(g["category"] != c[0] for g in good)]
            feedback = ("\n\nاكتب الآن فقط الفئات الناقصة (" + ", ".join(missing) + ") في JSON بالشكل نفسه. "
                        "أخطاء المحاولة السابقة:\n" + "\n".join(problems))
    return good


def revise(job, feedback):
    allowed = allowed_concepts()
    cur = [{"text": s["text"], "narration": s["narration"], "concept": s["concept"]} for s in job["scenes"]]
    prompt = f"""هذا سيناريو فيديو قصير لصفحة عامة بالعربية الفصحى المبسطة رفضه المشرف.
الفئة: {CAT_NAME.get(job.get('category'), '')}
العنوان: {job['title']}
المشاهد الحالية (JSON): {json.dumps(cur, ensure_ascii=False)}
ملاحظات المشرف: {feedback or '(لم يذكر سبباً: حسّن الصياغة واجعل الصور أدق مطابقة للكلام)'}

أعد كتابة المشاهد لإصلاح الملاحظات مع الالتزام بالقواعد: 5 إلى 7 مشاهد، مجموع كلمات narration بين 78 و92،
text لا يزيد عن 7 كلمات، concept من القائمة فقط ويجب أن تصوّر المعنى المنطوق حرفياً وإلا فاتركه "" ،
بلا أرقام أو إحصاءات لا يمكن التحقق منها، ولا تكتب دعوة المتابعة الختامية.
مفاتيح الصور:
{concepts_help(allowed)}
أخرج JSON فقط: {{"scenes":[{{"text":"","narration":"","concept":""}}]}}"""
    for _ in range(2):
        try:
            text, _ = P.gemini(prompt, json_mode=True, temperature=0.7)
            idea = {"scenes": P.parse_json(text).get("scenes", []), "title": job["title"]}
            probs = validate(idea, allowed, [])
            if not probs:
                return clean_scenes(idea["scenes"])
            prompt += "\n\nأخطاء المحاولة السابقة: " + "؛ ".join(probs)
        except Exception as e:
            print("page revise failed:", e)
    return None


def details_text(job):
    """رسالة نصية بعد الفيديو: السكريبت ووصف المشاهد ونص الشاشة (تُرسل مع كل نسخة)."""
    scenes = job.get("scenes") or []
    script = " ".join(s["narration"] for s in scenes)
    lines = [f"📋 تفاصيل «{job['title']}» ({CAT_NAME.get(job.get('category'), '')})", "", "📝 السكريبت:", script, "", "🎨 المشاهد:"]
    for i, s in enumerate(scenes, 1):
        img = PAGE_CONCEPT_AR.get(s.get("concept", ""), "بطاقة نصية على خلفية متدرجة")
        lines.append(f"{i}) على الشاشة: «{s['text']}» — الصورة: {img}")
    lines.append(f"{len(scenes) + 1}) الخاتمة: «{PAGE_OUTRO['text']}»")
    return "\n".join(lines)


def run_page():
    today = P.libya_today()
    history = P.load_json(PAGE_HISTORY, [])
    ideas = generate_ideas(VIDEOS_PER_DAY, today, history)
    if not ideas:
        P.tg_text("⚠️ تعذّر توليد أفكار الصفحة الصالحة اليوم بعد عدة محاولات. شغّل المهمة يدوياً من GitHub (mode = page).")
        raise SystemExit(1)
    if len(ideas) < VIDEOS_PER_DAY:
        P.tg_text(f"ℹ️ تم توليد {len(ideas)} من {VIDEOS_PER_DAY} فيديوهات للصفحة اليوم (البقية لم تجتز فحص الجودة).")
    for i, idea in enumerate(ideas):
        job = {
            "id": f"{today:%Y%m%d}-P{i + 1}", "kind": "page", "date": str(today), "idx": i + 1, "version": 1,
            "category": idea["category"], "topic": idea.get("topic", ""), "title": idea["title"].strip(),
            "caption": idea.get("caption", "").strip(), "hashtags": idea.get("hashtags", "").strip(),
            "publish_time": PAGE_TIMES[i % len(PAGE_TIMES)], "sources": [], "source_url": "",
            "outro": PAGE_OUTRO, "scenes": clean_scenes(idea["scenes"]), "status": "pending", "feedback": [],
        }
        history.append({"id": job["id"], "date": job["date"], "title": job["title"], "topic": job["topic"],
                        "category": job["category"], "status": "pending"})
        P.save_json(PAGE_HISTORY, history)  # نحفظ فوراً كي لا يضيع شيء إن فشل فيديو لاحق
        try:
            P.produce(job)
        except Exception as e:
            traceback.print_exc()
            P.tg_text(f"⚠️ فشلت صناعة فيديو «{job['title']}»: {str(e)[:300]}")
            P.save_json(P.JOBS / f"{job['id']}.json", job)
