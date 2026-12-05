# مشروع مجلس النماذج المتكامل (LLM Council v2)

يجمع هذا الإصدار كافة التحسينات الهندسية لتقليل استهلاك التوكنز ورفع كفاءة المخرجات:
1. **التوجيه الذكي التلقائي (`auto`):** يصنّف تعقيد الطلب تلقائياً ويختار بين المسار السريع (`fast`)، المتسلسل (`chain`)، أو المتوازي (`parallel`).
2. **ذاكرة تخزين مؤقت وأرشفة (`SQLite`):** يحفظ الجلسات والنتائج في قاعدة بيانات محلية لتفادي تكرار استهلاك التوكنز للطلبات المتطابقة (مع دعم `--fresh`).
3. **أوضاع التخصصات (`Profiles`):** دعم `--code` و `--infra` و `--write` لتخصيص تعليمات النماذج بدقة.
4. **حقن الملفات المحلية (`@file`):** إمكانية تمرير مسار ملف محلي ليقرأه المجلس ويحلله مباشرة.
5. **لوحة تحكم ويب خفيفة (`dashboard.py`):** لاستعراض إحصائيات التوكنز والبحث في السجل.

---

## ١. هيكل الملفات المحدث

```text
~/.hermes/
├── council.db                   # قاعدة بيانات SQLite للكاش والأرشفة والإحصائيات
├── scripts/
│   ├── council.py               # المحرك الرئيسي (v2)
│   └── dashboard.py             # لوحة التحكم المحلية (بدون مكتبات خارجية معقدة)
└── skills/
    └── council/
        └── SKILL.md             # مهارة Hermes المحدثة
```

---

## ٢. الكود التنفيذي للمحرك الرئيسي (`~/.hermes/scripts/council.py`)

```python
import sys
import re
import json
import hashlib
import sqlite3
import asyncio
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field
from openai import AsyncOpenAI

client = AsyncOpenAI(
    base_url="http://127.0.0.1:20128/v1",
    api_key="omniroute"
)

PROMPT_MODEL = "combo-gpt-fast"
GPT_MODEL = "combo-gpt"
CLAUDE_MODEL = "combo-claude"
GEMINI_MODEL = "combo-gemini"

DB_PATH = Path.home() / ".hermes" / "council.db"

PROFILES = {
    "default": {
        "worker": "أجب بدقة واختصار عالٍ، ركّز على النقاط الجوهرية وتجنب المقدمات.",
        "reviewer": "راجع النسخة للتأكد من استيفاء كل شروط الطلب وخلوها من الأخطاء، وقدم النتيجة النهائية.",
    },
    "code": {
        "worker": "أنت مهندس برمجيات خبير. اكتب كوداً نظيفاً وآمناً وجاهزاً للإنتاج بأقل شرح نظري ممكن.",
        "reviewer": "اختبر الكود ذهنياً ضد الحالات الحدية (Edge Cases) والثغرات الأمنية، وقدّم النسخة النهائية المصححة.",
    },
    "infra": {
        "worker": "أنت مهندس بنية تحتية وشبكات. ركّز على التوافقية، الاعتمادية، خطوات التنفيذ العملية، وتجنب التعقيد غير الضروري.",
        "reviewer": "تحقق من سلامة الربط والتوافقية التشغيلية، وقدّم الخطة النهائية المختصرة.",
    },
    "write": {
        "worker": "أنت محرر محترف. قدّم نصاً واضحاً، بليغاً، مرتباً، وخالياً تماماً من الحشو والتكرار.",
        "reviewer": "صقل الأسلوب والوضوح اللغوي وقدّم النص النهائي الجاهز للنشر.",
    },
}


@dataclass
class StepUsage:
    step_name: str
    model: str
    prompt_tokens: int
    completion_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class TokenTracker:
    steps: list[StepUsage] = field(default_factory=list)

    def record(self, step_name: str, model: str, usage) -> None:
        p_tokens = getattr(usage, "prompt_tokens", 0) or 0
        c_tokens = getattr(usage, "completion_tokens", 0) or 0
        self.steps.append(StepUsage(step_name, model, p_tokens, c_tokens))

    @property
    def total_in(self) -> int:
        return sum(s.prompt_tokens for s in self.steps)

    @property
    def total_out(self) -> int:
        return sum(s.completion_tokens for s in self.steps)

    @property
    def total_all(self) -> int:
        return self.total_in + self.total_out

    def report(self) -> str:
        lines = [
            "### تقرير استهلاك التوكنز",
            "| الخطوة | النموذج / Combo | إدخال (In) | إخراج (Out) | المجموع |",
            "| :--- | :--- | :---: | :---: | :---: |",
        ]
        for s in self.steps:
            lines.append(
                f"| {s.step_name} | `{s.model}` | {s.prompt_tokens} | {s.completion_tokens} | {s.total_tokens} |"
            )
        lines.append(
            f"| **الإجمالي الكلي** | — | **{self.total_in}** | **{self.total_out}** | **{self.total_all}** |"
        )
        return "\n".join(lines)


def init_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cache_key TEXT,
            created_at TEXT,
            mode TEXT,
            profile TEXT,
            raw_idea TEXT,
            engineered_prompt TEXT,
            final_output TEXT,
            tokens_in INTEGER,
            tokens_out INTEGER,
            tokens_total INTEGER
        )
    """)
    conn.commit()
    return conn


def get_cached(conn: sqlite3.Connection, cache_key: str) -> str | None:
    row = conn.execute(
        "SELECT final_output, tokens_total FROM sessions WHERE cache_key = ? ORDER BY id DESC LIMIT 1",
        (cache_key,),
    ).fetchone()
    if row:
        return f"{row[0]}\n\n> *تم الاسترجاع من الذاكرة المؤقتة (0 توكن مستهلك — وفّرت {row[1]} توكن)*"
    return None


def save_session(
    conn: sqlite3.Connection,
    cache_key: str,
    mode: str,
    profile: str,
    raw_idea: str,
    engineered_prompt: str,
    final_output: str,
    tracker: TokenTracker,
) -> None:
    conn.execute(
        """
        INSERT INTO sessions (cache_key, created_at, mode, profile, raw_idea, engineered_prompt, final_output, tokens_in, tokens_out, tokens_total)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cache_key,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            mode,
            profile,
            raw_idea,
            engineered_prompt,
            final_output,
            tracker.total_in,
            tracker.total_out,
            tracker.total_all,
        ),
    )
    conn.commit()


def inject_local_files(text: str) -> str:
    # يبحث عن أي نمط @path/to/file ويدمج محتواه المضغوط
    def replacer(match):
        file_path = Path(match.group(1)).expanduser()
        if file_path.is_file():
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            # تقليل الأسطر الفارغة الزائدة لتوفير التوكنز
            compact = "\n".join(line.rstrip() for line in content.splitlines() if line.strip())
            return f"\n--- محتوى الملف ({file_path.name}) ---\n{compact[:12000]}\n--- نهاية الملف ---\n"
        return match.group(0)

    return re.sub(r"@([^\s]+)", replacer, text)


async def ask(
    tracker: TokenTracker,
    step_name: str,
    model: str,
    system: str,
    prompt: str,
    max_tokens: int = 1200,
) -> str:
    res = await client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        temperature=0.3,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )
    tracker.record(step_name, model, res.usage)
    return (res.choices[0].message.content or "").strip()


async def classify_and_build_prompt(tracker: TokenTracker, raw_idea: str, requested_mode: str) -> tuple[str, str]:
    sys_msg = (
        "أنت موجّه ومهندس برومبتات. حلل طلب المستخدم وأرجع كائن JSON فقط بدون أي نص إضافي بالصيغة:\n"
        '{"mode": "fast|chain|parallel", "prompt": "البرومبت الهندسي المختصر والدقيق"}\n'
        "قواعد اختيار mode:\n"
        "- fast: للأسئلة البسيطة أو الترجمة أو الشرح المباشر.\n"
        "- chain: لكتابة الأكواد، السكربتات، أو المهام الهندسية المحددة.\n"
        "- parallel: للقرارات الاستراتيجية، المعماريات المعقدة، أو المقارنات العميقة."
    )
    raw_json = await ask(
        tracker=tracker,
        step_name="1. التوجيه وصياغة البرومبت (GPT-Fast)",
        model=PROMPT_MODEL,
        system=sys_msg,
        prompt=raw_idea,
        max_tokens=400,
    )
    try:
        cleaned = re.sub(r"^```json|```$", "", raw_json.strip(), flags=re.MULTILINE).strip()
        data = json.loads(cleaned)
        chosen_mode = data.get("mode", "chain") if requested_mode == "auto" else requested_mode
        if chosen_mode not in ("fast", "chain", "parallel"):
            chosen_mode = "chain"
        return chosen_mode, data.get("prompt", raw_idea).strip()
    except Exception:
        fallback_mode = "chain" if requested_mode == "auto" else requested_mode
        return fallback_mode, raw_json


async def run_fast(tracker: TokenTracker, prompt: str, profile_cfg: dict) -> str:
    out = await ask(
        tracker,
        "2. التنفيذ السريع الموفر (Gemini)",
        GEMINI_MODEL,
        profile_cfg["worker"],
        prompt,
        max_tokens=1000,
    )
    return f"### البرومبت\n{prompt}\n\n### النتيجة السريعة (Fast)\n{out}"


async def run_chain(tracker: TokenTracker, prompt: str, profile_cfg: dict) -> str:
    gemini_out = await ask(
        tracker,
        "2. التأسيس الشامل (Gemini)",
        GEMINI_MODEL,
        profile_cfg["worker"],
        prompt,
        max_tokens=1100,
    )
    claude_out = await ask(
        tracker,
        "3. التحسين العميق (Claude)",
        CLAUDE_MODEL,
        "أعد صياغة المسودة لرفع الدقة التقنية وجودة التنظيم، واحذف أي حشو.",
        f"الطلب: {prompt}\nالمسودة:\n{gemini_out}",
        max_tokens=1200,
    )
    gpt_out = await ask(
        tracker,
        "4. التدقيق النهائي (GPT)",
        GPT_MODEL,
        profile_cfg["reviewer"],
        f"الطلب: {prompt}\nالنسخة المحسّنة:\n{claude_out}",
        max_tokens=1300,
    )
    return f"### البرومبت\n{prompt}\n\n### النتيجة النهائية (Chain)\n{gpt_out}"


async def run_parallel(tracker: TokenTracker, prompt: str, profile_cfg: dict) -> str:
    worker_sys = profile_cfg["worker"]
    gpt_ans, claude_ans, gemini_ans = await asyncio.gather(
        ask(tracker, "2أ. تنفيذ (GPT)", GPT_MODEL, worker_sys, prompt, max_tokens=900),
        ask(tracker, "2ب. تنفيذ (Claude)", CLAUDE_MODEL, worker_sys, prompt, max_tokens=900),
        ask(tracker, "2ج. تنفيذ (Gemini)", GEMINI_MODEL, worker_sys, prompt, max_tokens=900),
    )

    merged = await ask(
        tracker,
        "3. الدمج والتحكيم (Claude)",
        CLAUDE_MODEL,
        f"أنت الحكم والمراجع النهائي. {profile_cfg['reviewer']} قارن الإجابات الثلاث، صحّح أي تعارض أو نقص، وادمج أفضل ما فيها في إجابة واحدة متماسكة ومباشرة دون تكرار.",
        f"الطلب: {prompt}\n\n[GPT]\n{gpt_ans}\n\n[Claude]\n{claude_ans}\n\n[Gemini]\n{gemini_ans}",
        max_tokens=1400,
    )
    return f"### البرومبت\n{prompt}\n\n### النتيجة النهائية (تحكيم Claude)\n{merged}"


async def main():
    args = sys.argv[1:]
    mode = "auto"
    profile = "default"
    fresh = False
    clean_args = []

    for arg in args:
        if arg in ("auto", "fast", "chain", "parallel"):
            mode = arg
        elif arg in ("--code", "--infra", "--write"):
            profile = arg.lstrip("-")
        elif arg == "--fresh":
            fresh = True
        else:
            clean_args.append(arg)

    raw_input = " ".join(clean_args).strip()
    if not raw_input:
        print('الاستخدام: python3 council.py [auto|fast|chain|parallel] [--code|--infra|--write] [--fresh] "الفكرة أو @file"')
        return

    enriched_idea = inject_local_files(raw_input)
    cache_key = hashlib.sha256(f"{mode}:{profile}:{enriched_idea}".encode("utf-8")).hexdigest()

    conn = init_db()
    if not fresh:
        cached_res = get_cached(conn, cache_key)
        if cached_res:
            print(cached_res)
            conn.close()
            return

    try:
        tracker = TokenTracker()
        active_mode, engineered_prompt = await classify_and_build_prompt(tracker, enriched_idea, mode)
        profile_cfg = PROFILES.get(profile, PROFILES["default"])

        if active_mode == "fast":
            body = await run_fast(tracker, engineered_prompt, profile_cfg)
        elif active_mode == "parallel":
            body = await run_parallel(tracker, engineered_prompt, profile_cfg)
        else:
            body = await run_chain(tracker, engineered_prompt, profile_cfg)

        full_output = f"{body}\n\n---\n\n{tracker.report()}"
        save_session(conn, cache_key, active_mode, profile, raw_input, engineered_prompt, full_output, tracker)
        print(full_output)
    except Exception as e:
        print(f"خطأ في الاتصال ببوابة OmniRoute (127.0.0.1:20128):\n{e}")
    finally:
        conn.close()


if __name__ == "__main__":
    asyncio.run(main())
```

---

## ٣. لوحة تحكم ويب محلية خفيفة (`~/.hermes/scripts/dashboard.py`)

تعمل بمكتبات بايثون القياسية فقط (بدون تثبيت أي حزم إضافية) وتعرض إجمالي التوكنز المستهلكة وآخر الجلسات المحفوظة على `http://127.0.0.1:8090`:

```python
import sqlite3
import html
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

DB_PATH = Path.home() / ".hermes" / "council.db"


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        conn = sqlite3.connect(DB_PATH)
        stats = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(tokens_in),0), COALESCE(SUM(tokens_out),0), COALESCE(SUM(tokens_total),0) FROM sessions"
        ).fetchone()
        rows = conn.execute(
            "SELECT id, created_at, mode, profile, raw_idea, final_output, tokens_total FROM sessions ORDER BY id DESC LIMIT 30"
        ).fetchall()
        conn.close()

        cards = ""
        for r in rows:
            cards += f"""
            <div style="border:1px solid #333;border-radius:8px;padding:14px;margin-bottom:14px;background:#1e1e1e;">
                <div style="color:#8ab4f8;font-size:13px;">#{r[0]} | {r[1]} | الوضع: <b>{r[2].upper()}</b> | التخصص: <b>{r[3]}</b> | التوكنز: <b>{r[6]}</b></div>
                <div style="margin:8px 0;color:#fff;"><b>الطلب:</b> {html.escape(r[4])}</div>
                <details><summary style="cursor:pointer;color:#81c995;">عرض النتيجة الكاملة</summary>
                <pre style="white-space:pre-wrap;background:#121212;padding:10px;border-radius:6px;color:#e8eaed;">{html.escape(r[5])}</pre></details>
            </div>
            """

        page = f"""<!DOCTYPE html>
        <html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>لوحة تحكم LLM Council</title></head>
        <body style="font-family:sans-serif;background:#121212;color:#e8eaed;max-width:960px;margin:24px auto;padding:0 16px;">
            <h2>لوحة تحكم مجلس النماذج (LLM Council)</h2>
            <div style="display:flex;gap:16px;margin-bottom:20px;">
                <div style="background:#1e1e1e;padding:12px 18px;border-radius:8px;">الجلسات: <b>{stats[0]}</b></div>
                <div style="background:#1e1e1e;padding:12px 18px;border-radius:8px;">توكنز الإدخال: <b>{stats[1]}</b></div>
                <div style="background:#1e1e1e;padding:12px 18px;border-radius:8px;">توكنز الإخراج: <b>{stats[2]}</b></div>
                <div style="background:#1e1e1e;padding:12px 18px;border-radius:8px;color:#81c995;">الإجمالي: <b>{stats[3]}</b></div>
            </div>
            {cards or "<p>لا توجد جلسات مسجلة بعد.</p>"}
        </body></html>"""

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page.encode("utf-8"))


if __name__ == "__main__":
    print("Dashboard running at http://127.0.0.1:8090")
    HTTPServer(("127.0.0.1", 8090), DashboardHandler).serve_forever()
```

---

## ٤. مهارة Hermes المحدثة (`~/.hermes/skills/council/SKILL.md`)

```markdown
---
name: council
description: مجلس النماذج الذكي مع التوجيه التلقائي، الكاش، أوضاع التخصص، وقراءة الملفات.
---

عندما يستدعي المستخدم `/council`:
- إذا كتب `dashboard`، شغّل في الخلفية `nohup python3 ~/.hermes/scripts/dashboard.py >/dev/null 2>&1 &` وأخبره أن اللوحة تعمل على `http://127.0.0.1:8090`.
- في جميع الحالات الأخرى، مرّر وسائط المستخدم كما هي إلى السكربت:
  `python3 ~/.hermes/scripts/council.py <وسائط المستخدم مع وضع النص بين علامتي تنصيص>`
- اعرض المخرج كما هو دون تلخيص.
```

---

## ٥. أمثلة الاستخدام اليومي

* **التوجيه الذكي التلقائي (يختار المسار الأنسب ويوفر التوكنز):**
  `/council اشرح الفرق بين TCP و UDP باختصار`
* **وضع البرمجة مع فحص ملف محلي:**
  `/council --code @~/app.py راجع هذا الملف واكتشف أي ثغرات أو بطء في الأداء`
* **وضع البنية التحتية بالمسار المتوازي وتحكيم Claude:**
  `/council parallel --infra صمم خطة ربط شبكي عالية الاعتمادية لفرعين`
* **تجاوز الذاكرة المؤقتة (Cache) لطلب جديد:**
  `/council --fresh اكتب خطة تسويقية لمتجر قهوة`
* **فتح لوحة الإحصائيات والأرشيف:**
  `/council dashboard`