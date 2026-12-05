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
