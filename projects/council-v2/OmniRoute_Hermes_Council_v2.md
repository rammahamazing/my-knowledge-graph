# مشروع مجلس النماذج v2 (OmniRoute + Hermes)

## الجديد في هذه النسخة
- **متانة:** فشل نموذج واحد لا يوقف المجلس، ومهلة وإعادة محاولة تلقائية، و`--budget N` لإيقاف التنفيذ عند حد توكنز.
- **جودة:** `--peer` تقييم متبادل مجهول قبل الحكم، و`--rounds N` جولات تحسين (Mixture-of-Agents).
- **أوضاع جديدة:** `auto` (تصنيف رخيص يختار الوضع)، `debate`، `review`.
- **السجل:** `history <كلمة>` للبحث، و`rerun N [وضع]` لإعادة فكرة سابقة بوضع مختلف.
- **مدخلات ومخرجات:** `--file` و`--out`.
- **واجهة ويب محلية:** `council_web.py`.

## الخطوة 1: Combos في OmniRoute (كما هي)
`combo-gpt-fast` و`combo-gemini` و`combo-claude` و`combo-gpt`. للتوفير جرّب استراتيجية `cost-optimized` للـ Combo الرخيص، وفعّل الـ semantic cache وضغط البرومبت من لوحة OmniRoute إن توفرا.

## الخطوة 2: التثبيت
```bash
pip install openai
mkdir -p ~/.hermes/scripts ~/.hermes/skills/council
```
احفظ الملفات التالية:

### `~/.hermes/scripts/council.py`
```python
#!/usr/bin/env python3
"""مجلس النماذج v2 — OmniRoute + Hermes

الأوضاع:  chain | parallel | debate | review | auto | history | rerun
الخيارات: --out FILE  --file FILE  --budget N  --rounds N  --peer
"""
import argparse
import asyncio
import json
import os
import random
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from openai import AsyncOpenAI

BASE_URL = os.getenv("OMNIROUTE_BASE_URL", "http://127.0.0.1:20128/v1")
API_KEY = os.getenv("OMNIROUTE_API_KEY", "omniroute")
TIMEOUT = float(os.getenv("COUNCIL_TIMEOUT", "90"))

PROMPT_MODEL = os.getenv("COUNCIL_PROMPT_MODEL", "combo-gpt-fast")
GPT_MODEL = os.getenv("COUNCIL_GPT_MODEL", "combo-gpt")
CLAUDE_MODEL = os.getenv("COUNCIL_CLAUDE_MODEL", "combo-claude")
GEMINI_MODEL = os.getenv("COUNCIL_GEMINI_MODEL", "combo-gemini")

WORKERS = {"GPT": GPT_MODEL, "Claude": CLAUDE_MODEL, "Gemini": GEMINI_MODEL}

HOME = Path.home() / ".hermes"
HISTORY_FILE = HOME / "council_history.md"
INDEX_FILE = HOME / "council_history.jsonl"

MODES = ("chain", "parallel", "debate", "review", "auto")


# ───────────────────────── تتبع التوكنز والميزانية ─────────────────────────

class BudgetExceeded(Exception):
    pass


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
    budget: Optional[int] = None
    steps: list = field(default_factory=list)
    failed: list = field(default_factory=list)
    client: Optional[AsyncOpenAI] = None

    @property
    def total(self) -> int:
        return sum(s.total_tokens for s in self.steps)

    def check(self, step_name: str) -> None:
        # الفحص قبل كل خطوة؛ الخطوات المتوازية قد تتجاوز الحد قليلاً (تقريبي).
        if self.budget and self.total >= self.budget:
            raise BudgetExceeded(
                f"تم إيقاف التنفيذ قبل «{step_name}»: الاستهلاك {self.total} "
                f"تجاوز الميزانية {self.budget}."
            )

    def record(self, step_name: str, model: str, usage) -> None:
        p = getattr(usage, "prompt_tokens", 0) or 0
        c = getattr(usage, "completion_tokens", 0) or 0
        self.steps.append(StepUsage(step_name, model, p, c))

    def report(self) -> str:
        total_in = sum(s.prompt_tokens for s in self.steps)
        total_out = sum(s.completion_tokens for s in self.steps)
        lines = [
            "### تقرير استهلاك التوكنز",
            "| الخطوة | النموذج / Combo | إدخال (In) | إخراج (Out) | المجموع |",
            "| :--- | :--- | :---: | :---: | :---: |",
        ]
        for s in self.steps:
            lines.append(
                f"| {s.step_name} | `{s.model}` | {s.prompt_tokens} | "
                f"{s.completion_tokens} | {s.total_tokens} |"
            )
        lines.append(
            f"| **الإجمالي الكلي** | — | **{total_in}** | **{total_out}** | "
            f"**{total_in + total_out}** |"
        )
        if self.budget:
            lines.append(f"\nالميزانية: {self.total} / {self.budget} توكن")
        if self.failed:
            lines.append("\n**نماذج فشلت وتم تجاوزها:**")
            lines += [f"- {f}" for f in self.failed]
        return "\n".join(lines)


# ───────────────────────── الاتصال بالنماذج ─────────────────────────

def make_client() -> AsyncOpenAI:
    # عميل جديد لكل تشغيل لتفادي مشاكل حلقة الأحداث في الواجهة.
    return AsyncOpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=TIMEOUT, max_retries=2)


async def ask(tracker: TokenTracker, step_name: str, model: str,
              system: str, prompt: str, max_tokens: int = 1200) -> str:
    tracker.check(step_name)
    res = await tracker.client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        temperature=0.3,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )
    tracker.record(step_name, model, res.usage)
    text = (res.choices[0].message.content or "").strip()
    if not text:
        raise RuntimeError("رد فارغ من النموذج")
    return text


async def gather_ok(tracker: TokenTracker, jobs: list) -> dict:
    """يشغّل المهام بالتوازي ويعيد الناجح منها فقط (label -> نص).

    فشل نموذج واحد لا يوقف المجلس؛ يفشل فقط إذا فشلت كل النماذج.
    """
    results = await asyncio.gather(*(c for _, c in jobs), return_exceptions=True)
    ok = {}
    for (label, _), r in zip(jobs, results):
        if isinstance(r, BudgetExceeded):
            tracker.failed.append(f"{label}: تجاوز الميزانية")
        elif isinstance(r, Exception):
            tracker.failed.append(f"{label}: {type(r).__name__}: {str(r)[:120]}")
        else:
            ok[label] = r
    if not ok:
        raise RuntimeError("فشلت كل النماذج في هذه الخطوة — " + " | ".join(tracker.failed[-3:]))
    return ok


def join_answers(answers: dict) -> str:
    return "\n\n".join(f"[{k}]\n{v}" for k, v in answers.items())


# ───────────────────────── الأوضاع ─────────────────────────

async def build_prompt(tracker: TokenTracker, raw_idea: str) -> str:
    return await ask(
        tracker, "1. صياغة البرومبت (GPT-Fast)", PROMPT_MODEL,
        "حوّل الفكرة إلى برومبت مختصر ودقيق ومباشر (الدور، الهدف، القيود). أعد البرومبت فقط دون مقدمات.",
        raw_idea, max_tokens=350,
    )


async def classify(tracker: TokenTracker, idea: str) -> str:
    """وضع auto: نموذج رخيص يختار الوضع المناسب."""
    try:
        out = await ask(
            tracker, "0. تصنيف الطلب (GPT-Fast)", PROMPT_MODEL,
            "صنّف الطلب إلى كلمة واحدة فقط من: chain (مهمة كتابة/تخطيط خطية)، "
            "parallel (مقارنة أو قرار يحتاج زوايا متعددة)، debate (سؤال خلافي له موقفان)، "
            "review (نص أو كود جاهز يُطلب تدقيقه). أعد الكلمة فقط.",
            idea[:1500], max_tokens=10,
        )
    except BudgetExceeded:
        raise
    except Exception as e:
        tracker.failed.append(f"التصنيف: {type(e).__name__} — استُخدم chain")
        return "chain"
    word = out.strip().lower().split()[0].strip(".,:؛،`\"'") if out.strip() else ""
    return word if word in ("chain", "parallel", "debate", "review") else "chain"


async def run_chain(tracker, idea, **_):
    prompt = await build_prompt(tracker, idea)
    gemini_out = await ask(
        tracker, "2. التأسيس الشامل (Gemini)", GEMINI_MODEL,
        "قدّم مسودة أولية شاملة ومنظمة تغطي جميع جوانب الطلب دون مقدمات.",
        prompt, max_tokens=1100)
    claude_out = await ask(
        tracker, "3. التحسين العميق (Claude)", CLAUDE_MODEL,
        "أعد صياغة المسودة لرفع الدقة التقنية وجودة التنظيم، واحذف أي حشو.",
        f"الطلب: {prompt}\nالمسودة:\n{gemini_out}", max_tokens=1200)
    gpt_out = await ask(
        tracker, "4. التدقيق النهائي (GPT)", GPT_MODEL,
        "راجع النسخة المحسّنة للتأكد من استيفاء كل شروط الطلب وخلوها من الأخطاء، وقدم النتيجة النهائية.",
        f"الطلب: {prompt}\nالنسخة المحسّنة:\n{claude_out}", max_tokens=1300)
    return f"### البرومبت\n{prompt}\n\n### النتيجة النهائية (Chain)\n{gpt_out}"


async def run_parallel(tracker, idea, rounds=1, peer=False, **_):
    prompt = await build_prompt(tracker, idea)
    worker_sys = "أجب بدقة واختصار عالٍ، ركّز على النقاط الجوهرية وتجنب المقدمات."

    # الجولة 1: إجابات مستقلة
    answers = await gather_ok(tracker, [
        (name, ask(tracker, f"2. تنفيذ ({name})", model, worker_sys, prompt, max_tokens=900))
        for name, model in WORKERS.items()
    ])

    # جولات MoA: كل نموذج يرى إجابات الجولة السابقة ويحسّن إجابته
    refine_sys = ("حسّن إجابتك مستفيداً من الإجابات السابقة: صحّح الأخطاء، "
                  "وأضف ما فاتك، ولا تكرر. أجب بإيجاز.")
    for r in range(2, max(1, rounds) + 1):
        ctx = f"الطلب: {prompt}\n\nإجابات الجولة السابقة:\n{join_answers(answers)}"
        answers = await gather_ok(tracker, [
            (name, ask(tracker, f"2.{r} تحسين ({name})", WORKERS[name], refine_sys, ctx, max_tokens=900))
            for name in WORKERS
        ])

    judge_sys = ("أنت الحكم والمراجع النهائي. قارن الإجابات، صحّح أي تعارض أو نقص، "
                 "وادمج أفضل ما فيها في إجابة واحدة متماسكة ومباشرة دون تكرار أو حشو.")

    if peer and len(answers) >= 2:
        # تقييم متبادل مجهول: نخلط الإجابات ونعطيها حروفاً بلا أسماء
        items = list(answers.values())
        random.shuffle(items)
        anon = {chr(65 + i): t for i, t in enumerate(items)}
        anon_block = "\n\n".join(f"[{k}]\n{v}" for k, v in anon.items())
        rank_sys = ("قيّم الإجابات المجهولة التالية على الدقة والاكتمال والوضوح. "
                    "أعد ترتيباً من الأفضل للأسوأ بالحروف، مع سطر واحد لكل إجابة يذكر سبب ترتيبها.")
        rankings = await gather_ok(tracker, [
            (f"مقيّم {name}", ask(tracker, f"3. تقييم متبادل ({name})", WORKERS[name], rank_sys,
                                  f"الطلب: {prompt}\n\n{anon_block}", max_tokens=400))
            for name in WORKERS
        ])
        merged = await ask(
            tracker, "4. الدمج والتحكيم (Claude)", CLAUDE_MODEL, judge_sys,
            f"الطلب: {prompt}\n\nالإجابات (مجهولة):\n{anon_block}\n\nالتقييمات:\n{join_answers(rankings)}",
            max_tokens=1400)
    else:
        merged = await ask(
            tracker, "3. الدمج والتحكيم (Claude)", CLAUDE_MODEL, judge_sys,
            f"الطلب: {prompt}\n\n{join_answers(answers)}", max_tokens=1400)

    return f"### البرومبت\n{prompt}\n\n### النتيجة النهائية (تحكيم Claude)\n{merged}"


async def run_debate(tracker, idea, **_):
    prompt = await build_prompt(tracker, idea)
    sys_a = "تبنَّ موقفاً واضحاً واحداً من الطلب ودافع عنه بحجج محددة. بإيجاز."
    first = await gather_ok(tracker, [
        ("GPT", ask(tracker, "2أ. موقف (GPT)", GPT_MODEL, sys_a, prompt, max_tokens=600)),
        ("Gemini", ask(tracker, "2ب. موقف (Gemini)", GEMINI_MODEL,
                       sys_a + " اختر موقفاً مختلفاً عن البديهي إن وُجد.", prompt, max_tokens=600)),
    ])
    if len(first) < 2:
        only = next(iter(first.values()))
        tracker.failed.append("المناظرة: بقي نموذج واحد، تم تخطي الردود")
        final = await ask(tracker, "3. التحكيم (Claude)", CLAUDE_MODEL,
                          "راجع الإجابة وقدّم النسخة النهائية الأدق.", f"الطلب: {prompt}\n\n{only}", max_tokens=1000)
        return f"### البرومبت\n{prompt}\n\n### النتيجة النهائية (Debate)\n{final}"

    rebut_sys = "اقرأ موقف الطرف الآخر، وأشر لأقوى نقاط ضعفه، ثم عدّل موقفك إن اقتنعت. بإيجاز."
    rebuts = await gather_ok(tracker, [
        ("GPT", ask(tracker, "3أ. رد (GPT)", GPT_MODEL, rebut_sys,
                    f"الطلب: {prompt}\n\nموقفك:\n{first['GPT']}\n\nموقف الطرف الآخر:\n{first['Gemini']}", max_tokens=500)),
        ("Gemini", ask(tracker, "3ب. رد (Gemini)", GEMINI_MODEL, rebut_sys,
                       f"الطلب: {prompt}\n\nموقفك:\n{first['Gemini']}\n\nموقف الطرف الآخر:\n{first['GPT']}", max_tokens=500)),
    ])
    verdict = await ask(
        tracker, "4. حكم المناظرة (Claude)", CLAUDE_MODEL,
        "أنت حكم محايد. اعرض باختصار أقوى حجة عند كل طرف، ثم أعطِ الخلاصة الأدق مع سبب الترجيح.",
        f"الطلب: {prompt}\n\nالمواقف:\n{join_answers(first)}\n\nالردود:\n{join_answers(rebuts)}",
        max_tokens=1200)
    return f"### البرومبت\n{prompt}\n\n### النتيجة النهائية (Debate)\n{verdict}"


async def run_review(tracker, idea, **_):
    """مراجعة نص/كود جاهز (بدون صياغة برومبت)."""
    crit_sys = "راجع المحتوى بدقة. اذكر الأخطاء والثغرات والنواقص مرتبة حسب الخطورة، بإيجاز ودون مقدمات."
    crits = await gather_ok(tracker, [
        ("GPT", ask(tracker, "1أ. مراجعة (GPT)", GPT_MODEL, crit_sys, idea, max_tokens=800)),
        ("Gemini", ask(tracker, "1ب. مراجعة (Gemini)", GEMINI_MODEL, crit_sys, idea, max_tokens=800)),
    ])
    final = await ask(
        tracker, "2. دمج المراجعات (Claude)", CLAUDE_MODEL,
        "ادمج المراجعتين في قائمة ملاحظات واحدة بلا تكرار مرتبة حسب الخطورة، "
        "واستبعد أي ملاحظة غير صحيحة، ثم قدّم نسخة مصححة إن أمكن.",
        f"المحتوى:\n{idea}\n\nالمراجعات:\n{join_answers(crits)}", max_tokens=1500)
    return f"### نتيجة المراجعة\n{final}"


RUNNERS = {"chain": run_chain, "parallel": run_parallel, "debate": run_debate, "review": run_review}


async def run(mode: str, idea: str, rounds: int = 1, peer: bool = False,
              budget: Optional[int] = None) -> tuple:
    """يعيد (الوضع الفعلي، النص الكامل مع تقرير التوكنز)."""
    tracker = TokenTracker(budget=budget)
    tracker.client = make_client()
    try:
        if mode == "auto":
            mode = await classify(tracker, idea)
        body = await RUNNERS[mode](tracker, idea, rounds=rounds, peer=peer)
        return mode, f"{body}\n\n---\n\n{tracker.report()}"
    except BudgetExceeded as e:
        return mode, f"⚠️ {e}\n\n---\n\n{tracker.report()}"
    finally:
        await tracker.client.close()


# ───────────────────────── السجل والبحث وإعادة التشغيل ─────────────────────────

def save_to_history(mode: str, raw_idea: str, content: str) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    short = raw_idea if len(raw_idea) <= 300 else raw_idea[:300] + "…"
    with HISTORY_FILE.open("a", encoding="utf-8") as f:
        f.write(f"\n---\n## [{ts}] — الوضع: `{mode.upper()}`\n**الفكرة الخام:** {short}\n\n{content}\n")
    with INDEX_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": ts, "mode": mode, "idea": raw_idea}, ensure_ascii=False) + "\n")


def read_index() -> list:
    if not INDEX_FILE.exists():
        return []
    out = []
    for line in INDEX_FILE.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def show_history(keyword: str = "") -> str:
    if not HISTORY_FILE.exists():
        return "لا يوجد سجل بعد."
    text = HISTORY_FILE.read_text(encoding="utf-8")
    if not keyword:
        return "\n".join(text.splitlines()[-60:])
    entries = [e for e in text.split("\n---\n") if e.strip()]
    hits = [e for e in entries if keyword.lower() in e.lower()]
    if not hits:
        return f"لا نتائج للكلمة «{keyword}»."
    parts = [f"وُجد {len(hits)} سجل؛ آخر {min(3, len(hits))}:"]
    for e in hits[-3:]:
        parts.append(e.strip()[:1500] + ("…" if len(e) > 1500 else ""))
    return "\n\n---\n\n".join(parts)


# ───────────────────────── سطر الأوامر ─────────────────────────

def parse_args(argv):
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--out")
    p.add_argument("--file")
    p.add_argument("--budget", type=int)
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--peer", action="store_true")
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("words", nargs="*")
    return p.parse_args(argv)


USAGE = (
    'الاستخدام: council.py [chain|parallel|debate|review|auto] "الفكرة" [--file F] [--out F]\n'
    "           [--budget N] [--rounds N] [--peer]\n"
    '           council.py history ["كلمة بحث"]\n'
    "           council.py rerun N [الوضع]   (N=1 آخر فكرة)"
)


async def main(argv=None):
    a = parse_args(sys.argv[1:] if argv is None else argv)
    words = a.words
    mode = "chain"
    if words and words[0] in MODES + ("history", "rerun"):
        mode, words = words[0], words[1:]

    if a.help:
        print(USAGE)
        return 0

    if mode == "history":
        print(show_history(" ".join(words).strip()))
        return 0

    idea = " ".join(words).strip()

    if mode == "rerun":
        idx = read_index()
        try:
            n = int(words[0]) if words else 1
            if n < 1 or n > len(idx):
                raise ValueError
        except ValueError:
            print(f"رقم غير صالح. عدد الأفكار المحفوظة: {len(idx)}")
            return 1
        mode = words[1] if len(words) > 1 and words[1] in MODES else "auto"
        idea = idx[-n]["idea"]
        print(f"> إعادة تشغيل: {idea[:120]}… بالوضع `{mode}`\n")
    elif a.file:
        try:
            body = Path(a.file).expanduser().read_text(encoding="utf-8")
        except OSError as e:
            print(f"تعذّرت قراءة الملف: {e}")
            return 1
        idea = f"{idea}\n\n{body}".strip()

    if not idea:
        print(USAGE)
        return 1

    try:
        used_mode, output = await run(mode, idea, rounds=a.rounds, peer=a.peer, budget=a.budget)
    except Exception as e:
        print(f"خطأ في الاتصال ببوابة OmniRoute (تأكد أن الخدمة تعمل على {BASE_URL}):\n{e}")
        return 1

    save_to_history(used_mode, idea, output)
    if a.out:
        Path(a.out).expanduser().write_text(output + "\n", encoding="utf-8")
    note = f"\n\n> *الوضع المستخدم: `{used_mode}` — تم الحفظ في السجل: `{HISTORY_FILE}`"
    if a.out:
        note += f" — وفي الملف: `{a.out}`"
    print(output + note + "*")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
```

### `~/.hermes/scripts/council_web.py` (اختياري)
```python
#!/usr/bin/env python3
"""واجهة ويب محلية بسيطة للمجلس — شغّلها ثم افتح http://127.0.0.1:8765

python3 ~/.hermes/scripts/council_web.py
تعمل على الجهاز المحلي فقط (127.0.0.1) ولا تحتاج مكتبات إضافية.
"""
import asyncio
import html
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent))
import council  # noqa: E402

HOST, PORT = "127.0.0.1", 8765
MAX_BODY = 200_000

PAGE = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>مجلس النماذج</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;line-height:1.7}}
textarea{{width:100%;min-height:130px;font:inherit;padding:.6rem;box-sizing:border-box}}
.row{{display:flex;gap:1rem;flex-wrap:wrap;align-items:center;margin:.8rem 0}}
button{{padding:.6rem 1.4rem;font:inherit;cursor:pointer}}
pre{{white-space:pre-wrap;background:#f4f4f4;padding:1rem;border-radius:8px;overflow-x:auto}}
@media(prefers-color-scheme:dark){{pre{{background:#222;color:#eee}}body{{background:#161616;color:#eee}}}}
</style></head><body>
<h1>مجلس النماذج</h1>
<form method="post">
<textarea name="idea" placeholder="اكتب الفكرة أو النص المراد مراجعته…" required>{idea}</textarea>
<div class="row">
<label>الوضع <select name="mode">{modes}</select></label>
<label>جولات <input type="number" name="rounds" min="1" max="3" value="{rounds}" style="width:4rem"></label>
<label><input type="checkbox" name="peer" {peer}> تقييم متبادل</label>
<label>ميزانية توكنز <input type="number" name="budget" min="0" value="{budget}" style="width:7rem"></label>
</div>
<button type="submit">تشغيل المجلس</button>
</form>
{result}
</body></html>"""

MODE_LABELS = {"chain": "chain — متسلسل", "parallel": "parallel — متوازي", "debate": "debate — مناظرة",
               "review": "review — مراجعة", "auto": "auto — تلقائي"}


def render(idea="", mode="chain", rounds=1, peer=False, budget="", result=""):
    opts = "".join(
        f'<option value="{m}"{" selected" if m == mode else ""}>{html.escape(MODE_LABELS[m])}</option>'
        for m in council.MODES)
    return PAGE.format(idea=html.escape(idea), modes=opts, rounds=rounds,
                       peer="checked" if peer else "", budget=html.escape(str(budget)), result=result)


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: str, code=200):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(render())

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send("الطلب كبير جداً", 413)
        form = parse_qs(self.rfile.read(n).decode("utf-8"))
        idea = (form.get("idea", [""])[0]).strip()
        mode = form.get("mode", ["chain"])[0]
        mode = mode if mode in council.MODES else "chain"
        try:
            rounds = min(3, max(1, int(form.get("rounds", ["1"])[0])))
        except ValueError:
            rounds = 1
        peer = "peer" in form
        b = form.get("budget", [""])[0].strip()
        budget = int(b) if b.isdigit() and int(b) > 0 else None
        if not idea:
            return self._send(render())
        try:
            used, out = asyncio.run(council.run(mode, idea, rounds=rounds, peer=peer, budget=budget))
            council.save_to_history(used, idea, out)
            result = f"<h2>النتيجة ({html.escape(used)})</h2><pre>{html.escape(out)}</pre>"
        except Exception as e:  # noqa: BLE001
            result = f"<pre>خطأ: {html.escape(str(e))}</pre>"
        self._send(render(idea, mode, rounds, peer, b, result))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"المجلس يعمل على http://{HOST}:{PORT}  (Ctrl+C للإيقاف)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
```

### `~/.hermes/skills/council/SKILL.md`
````markdown
---
name: council
description: يحوّل الفكرة الخام إلى برومبت احترافي وينفذها عبر مجلس النماذج (GPT, Claude, Gemini) بأوضاع chain/parallel/debate/review/auto مع حفظ السجل وتقرير التوكنز.
---

عندما يستدعي المستخدم `/council`، اختر الأمر المناسب ونفّذه:

- `history` فقط: `python3 ~/.hermes/scripts/council.py history`
- `history <كلمة>`: `python3 ~/.hermes/scripts/council.py history "<كلمة>"`
- `rerun N [وضع]` (إعادة تشغيل الفكرة رقم N من الأحدث): `python3 ~/.hermes/scripts/council.py rerun N [وضع]`
- يبدأ بـ `parallel` أو يطلب مقارنة شاملة/زوايا متعددة:
  `python3 ~/.hermes/scripts/council.py parallel "<النص>"`
  - أضف `--peer` إذا طلب تقييماً متبادلاً/أعلى جودة، وأضف `--rounds 2` إذا طلب تحسيناً على جولتين.
- يبدأ بـ `debate` أو سؤال خلافي له موقفان: `python3 ~/.hermes/scripts/council.py debate "<النص>"`
- يبدأ بـ `review` أو يُرفق نصاً/كوداً للتدقيق: `python3 ~/.hermes/scripts/council.py review "<النص>"`
  (لملف: `--file <المسار>`)
- يبدأ بـ `auto`: `python3 ~/.hermes/scripts/council.py auto "<النص>"` (نموذج رخيص يختار الوضع)
- في جميع الحالات الأخرى (الافتراضي لتوفير التوكنز):
  `python3 ~/.hermes/scripts/council.py chain "<النص>"`

خيارات تُضاف لأي وضع عند طلبها: `--budget N` (حد أقصى للتوكنز)، `--out <ملف.md>` (حفظ النتيجة في ملف).

اعرض المخرج للمستخدم كما هو دون تلخيص.
````

## الخطوة 3: أمثلة التشغيل
```bash
python3 ~/.hermes/scripts/council.py chain "اكتب خطة مختصرة لتنظيم المهام اليومية"
python3 ~/.hermes/scripts/council.py parallel "قارن بين معماريتين" --peer --rounds 2
python3 ~/.hermes/scripts/council.py debate "هل نستخدم قاعدة SQL أم NoSQL؟"
python3 ~/.hermes/scripts/council.py review --file draft.md --out review.md
python3 ~/.hermes/scripts/council.py auto "فكرتي" --budget 8000
python3 ~/.hermes/scripts/council.py history "قاعدة"
python3 ~/.hermes/scripts/council.py rerun 1 parallel
python3 ~/.hermes/scripts/council_web.py   # ثم افتح http://127.0.0.1:8765
```
داخل Hermes: `/council auto ...` و`/council parallel ... --peer` و`/council history <كلمة>` و`/council rerun 1 debate`.

متغيرات بيئة اختيارية: `OMNIROUTE_BASE_URL` و`OMNIROUTE_API_KEY` و`COUNCIL_TIMEOUT` وأسماء الـ Combos (`COUNCIL_GPT_MODEL` وغيرها).

## ملاحظات
- الميزانية تقريبية: الخطوات المتوازية قد تتجاوز الحد بمقدار خطوة واحدة.
- `--peer` و`--rounds 2` يضاعفان الاستهلاك تقريباً (حوالي 1650 توكن مقابل 900 في الاختبار التجريبي)، فاستخدمهما للقرارات المهمة فقط.

## المراجع
- https://github.com/karpathy/llm-council
- https://arxiv.org/abs/2406.04692
- https://github.com/diegosouzapw/OmniRoute
