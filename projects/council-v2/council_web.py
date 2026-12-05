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
