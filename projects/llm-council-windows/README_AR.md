# LLM Council Pro — نسخة Windows + Hermes + OmniRoute

## ما الذي تم اختياره؟

هذه نسخة تشغيلية مبسطة ومقصودة: GPT وClaude عبر OmniRoute، مع أوضاع `auto / single / chain / parallel / review`، وسجل SQLite محلي، وقياس التوكنز، وفشل مرن عند تعطل أحد النموذجين. لا تتطلب تعديل `~/.hermes/config.yaml` ولا تستبدل مهاراتك الحالية؛ اسم المهارة الجديدة هو `/council-pro`.

## المتطلبات

- Windows 10/11.
- Python 3.11 أو أحدث مع Python Launcher (`py`).
- OmniRoute يعمل محلياً على `http://127.0.0.1:20128/v1`، أو عدّل العنوان في `.env`.
- Combo aliases صالحة في OmniRoute لـ GPT وClaude، وalias سريع للتحكيم.

## ملف الدمج ومواصفات التنفيذ

أُضيف `INTEGRATED_BUILD_PROMPT.md` لدمج برومت التنفيذ الجديد مع بنية المشروع الحالية وقواعد التشغيل الآمن. يوضح الملف ما هو موجود فعلياً وما يحتاج إلى تطوير لاحق.

**مهم:** أرشيف `LLM_Council_Ultimate_V3.1_All_Upgrades_1.zip` غير موجود ضمن الملفات المتاحة في هذه الجولة؛ لذلك لم أزعم استخدامه كقاعدة كود ولم أدمج منه ملفات. النسخة الحالية تظل CLI-first ولا تحتوي على Dashboard أو FastAPI.

## التثبيت

1. فك ضغط الأرشيف.
2. افتح PowerShell داخل المجلد.
3. نفّذ:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install.ps1 -ApproveHermesInstall
```

يتطلب الخيار `-ApproveHermesInstall` موافقتك الصريحة على الكتابة داخل `%USERPROFILE%\.hermes`. إذا وُجد تثبيت سابق، ينشئ السكربت نسخة احتياطية مؤرخة قبل الاستبدال.

4. افتح الملف:

`%USERPROFILE%\.hermes\council-pro\.env`

وتأكد من `COUNCIL_GPT_MODEL` و`COUNCIL_CLAUDE_MODEL` و`COUNCIL_FAST_MODEL` بحيث تطابق أسماء النماذج/Combos الموجودة فعلياً في OmniRoute.

5. اختبر الاتصال:

```powershell
& "$env:USERPROFILE\.hermes\council-pro\.venv\Scripts\python.exe" "$env:USERPROFILE\.hermes\council-pro\council.py" --check
```

6. أعد تحميل Hermes أو افتح جلسة جديدة، ثم استخدم `/council-pro`.

## أمثلة

```powershell
# توجيه تلقائي محلي دون استدعاء نموذج للتصنيف
python council.py --mode auto "اشرح الفرق بين TCP و UDP"

# رأيان مستقلان ثم تحكيم
python council.py --mode parallel --budget 7000 "قارن بين معماريتين لشبكة فرعين"

# مسودة GPT ثم مراجعة Claude
python council.py --mode chain "اكتب سكربت PowerShell لفحص خدمات Windows مع اختبارات"

# تدقيق نص/كود
python council.py --mode review --file .\draft.md "راجع الملف واكتشف الأخطاء"

# السجل
python council.py --history
```

## الأوضاع

| الوضع | التسلسل | الاستخدام |
|---|---|---|
| `auto` | اختيار محلي حسب الكلمات/طول المهمة | الوضع الافتراضي الموفر |
| `single` | GPT فقط | سؤال مباشر |
| `chain` | GPT مسودة ← Claude مراجعة وتحسين | تنفيذ وخطط تقنية |
| `parallel` | GPT + Claude مستقلان ← GPT سريع للتحكيم | مقارنة وقرارات معقدة |
| `review` | GPT + Claude مراجعة مستقلة ← تحكيم | تدقيق ملفات ومخرجات |

## ملاحظات مهمة

- هذا التطبيق يستخدم OmniRoute كواجهة OpenAI-compatible؛ لا يرسل الطلبات مباشرة إلى OpenAI أو Anthropic إلا إذا كانت إعدادات OmniRoute لديك توجّه إليها.
- أسماء `combo-gpt` و`combo-claude` و`combo-gpt-fast` أمثلة افتراضية مأخوذة من ملف المشروع؛ يجب مطابقتها مع aliases الفعلية لديك.
- `--budget` حد إيقاف عند حدود المراحل بعد وصول بيانات الاستخدام. لا يمكن ضمان حد صارم لأن استهلاك الطلب الجاري لا يُعرف إلا بعد اكتماله.
- لا تُعرض تكلفة مالية لأن الأسعار تختلف حسب مزودك وCombo، ولم نفترض أسعاراً غير مؤكدة.
- لا يوجد بحث ويب حي في هذه النسخة. لا تدّعِ أن المعلومات الحديثة تم التحقق منها عبر الإنترنت.
- السجل محلي في `data/council.sqlite3`. لا يوجد كاش للبرومبتات أو الإجابات لتجنب النتائج القديمة وتخزين محتوى حساس دون حاجة.
- لا تضع مفاتيح API داخل المحادثات أو الملفات التي سترسلها للنماذج.

## استكشاف الأخطاء

- `Connection refused`: شغّل OmniRoute وتحقق من المنفذ والعنوان.
- `model not found`: راجع alias حرفياً في OmniRoute، لا اسم النموذج التجاري فقط.
- `401/403`: راجع بيانات اعتماد المزود داخل OmniRoute؛ مفتاح `omniroute` محلي ليس بديلاً عن مفتاح المزود.
- فشل Claude وحده: تأكد أن Combo Claude يعمل من لوحة OmniRoute أولاً؛ المجلس سيحاول الاستمرار بإجابة GPT عند فشل أحد الطرفين في `parallel` و`review`.
- لا تظهر المهارة: تحقق من `%USERPROFILE%\.hermes\skills\council-pro\SKILL.md` ثم أعد تحميل Hermes.

## ما لم يتم اختباره

تم فحص صياغة Python واختبارات المنطق المحلية دون اتصال. لم يتم تنفيذ اتصال حي بـ OmniRoute أو GPT أو Claude، لأن ذلك يتطلب بيئة المستخدم ومفاتيحها وCombos الفعلية.
