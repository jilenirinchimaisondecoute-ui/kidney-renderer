"""يقرر ما الذي يجب تشغيله الآن. لا يحتاج أي مكتبة خارجية، فيعمل قبل تثبيت الأدوات.

المبدأ: GitHub قد يؤخّر أي موعد مجدول أو يُسقطه، لذلك لا نربط المهمة بموعد معيّن.
كل تشغيل تلقائي يسأل: هل حان وقت فيديوهات اليوم ولم تُسلَّم بعد؟
"""
import datetime
import json
import pathlib

STATE = pathlib.Path("state")
# (الوضع، ملف السجل، وقت الاستحقاق بتوقيت ليبيا، عدد الفيديوهات يومياً)
TASKS = [
    ("daily", "history.json", datetime.time(5, 0), 2),
    ("page", "page_history.json", datetime.time(11, 0), 3),
]
MAX_ATTEMPTS = 3  # أقصى عدد محاولات فاشلة في اليوم قبل التوقف

# أوضاع موقوفة مؤقتاً بطلب صاحب المشروع: لا تُشغَّل تلقائياً ولا تُعاد محاولاتها.
# لإعادة التشغيل احذف "page" من هذه المجموعة (التشغيل اليدوي من Actions يبقى يعمل دائماً).
PAUSED_MODES = {"page"}


def is_paused_job(job):
    mode = "page" if (job.get("kind") == "page" or "-P" in str(job.get("id", ""))) else "daily"
    return mode in PAUSED_MODES


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def undelivered(today):
    """مهام اليوم التي كُتبت لكن لم يصل فيديوها إلى تيليغرام (فشل صناعة أو إرسال)."""
    jobs = [load(p, {}) for p in sorted((STATE / "jobs").glob(f"{today:%Y%m%d}-*.json"))]
    return [j for j in jobs if j and not j.get("msg_ids") and j.get("retries", 0) < MAX_ATTEMPTS
            and not is_paused_job(j)]


def due(now):
    modes = ["retry"] if undelivered(now.date()) else []
    for mode, history, start, per_day in TASKS:
        if mode in PAUSED_MODES or now.time() < start:
            continue
        today = [h for h in load(STATE / history, []) if h.get("date") == str(now.date())]
        # "مُسلَّم" = وصل فيديو واحد على الأقل إلى تيليغرام (ملف المهمة فيه msg_ids)
        delivered = any(load(STATE / "jobs" / f"{h.get('id')}.json", {}).get("msg_ids") for h in today)
        if not delivered and len(today) < per_day * MAX_ATTEMPTS:
            modes.append(mode)
    return modes


if __name__ == "__main__":
    libya = datetime.timezone(datetime.timedelta(hours=2))
    print(" ".join(due(datetime.datetime.now(libya))))
