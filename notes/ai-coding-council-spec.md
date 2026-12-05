# وثيقة مواصفات وتنفيذ مشروع "المجلس البرمجي المدمج" (AI Coding Council)

> **تعليمات للنموذج التنفيذي (Executor Prompt):**
> أنت وكيل تنفيذي. مهمتك قراءة هذه الوثيقة وتطبيق جميع الإعدادات والملفات المحددة أدناه داخل بيئة **Hermes Agent** بدقة متناهية، مع الالتزام بقواعد الأمان وتوفير التوكن. لا تقم باستخدام أمر `hermes config set` حتى لا تُمسح الإعدادات الموجودة؛ قم بإنشاء وتعديل الملفات مباشرة (`~/.hermes/.env`، `~/.hermes/config.yaml`، `~/.hermes/skills/development/council/SKILL.md`).

---

## 1. ملخص البنية المعمارية للمشروع
* **الهدف:** دمج 4 أدوار برمجية (تحويل البرومت، التخطيط، كتابة الكود، المراجعة المتبادلة) داخل وكيل واحد (**Hermes Agent**) بتكلفة **0$ (مجاني 100%)** مع أقصى توفير للتوكن.
* **المبدأ الأساسي:** منع أي نموذج من مراجعة الكود الذي كتبه بنفسه، وتمرير الفروقات البرمجية (`Diffs`) والملخصات فقط بين النماذج.
* **المزودون المجانيون المعتمدون:**
  1. **Google Gemini (Google AI Studio):** المنسق الرئيسي والمخطط (سعة سياق ضخمة لقراءة الملفات).
  2. **OpenAI GPT (GitHub Models):** المبرمج المنفذ للكود (عبر مفتاح GitHub المجاني).
  3. **Claude (Puter.js / نقطة اتصال متوافقة):** المراجع الصارم وصاحب حق الفيتو.
  4. **OpenRouter (`:free` models):** لتحويل البرومت الخام، ضغط الذاكرة، وحل الأخطاء السريعة.

---

## 2. الملفات المطلوب إنشاؤها وتهيئتها

### أ. ملف متغيرات البيئة (`~/.hermes/.env`)
أنشئ هذا الملف (أو أضف إليه) القوالب التالية ليقوم المستخدم بتعبئة مفاتيحه المجانية:

```env
# 1. Google AI Studio (مجاني بحساب Gmail)
GEMINI_API_KEY="YOUR_GEMINI_FREE_KEY"

# 2. OpenRouter (مجاني - للنماذج التي تنتهي بـ :free)
OPENROUTER_API_KEY="YOUR_OPENROUTER_FREE_KEY"

# 3. GitHub Models (مجاني بحساب GitHub - لتشغيل نماذج GPT)
GITHUB_TOKEN="YOUR_GITHUB_PAT_TOKEN"

# 4. Claude المجاني (عبر Puter أو نقطة اتصال متوافقة مع OpenAI API)
CUSTOM_CLAUDE_API_KEY="YOUR_FREE_CLAUDE_KEY"
```

### ب. ملف الإعدادات الرئيسي (`~/.hermes/config.yaml`)
اضبط إعدادات هيرمز لربط النماذج وتفعيل النماذج المساعدة المجانية لتقليل استهلاك التوكن في الخلفية:

```yaml
model:
  provider: gemini
  default: gemini-2.5-flash

auxiliary:
  compression:
    provider: openrouter
    model: qwen/qwen-2.5-coder-32b-instruct:free
  delegation:
    provider: openrouter
    model: deepseek/deepseek-chat:free

custom_providers:
  github_gpt:
    base_url: "https://models.inference.ai.azure.com"
    api_key_env: "GITHUB_TOKEN"
    default_model: "gpt-4o"

  free_claude:
    base_url: "https://api.puter.com/puterai/openai/v1"
    api_key_env: "CUSTOM_CLAUDE_API_KEY"
    default_model: "claude-sonnet-4"

subagents:
  max_turns: 8
  max_concurrent: 2
```

### ج. ملف مهارة المجلس (`~/.hermes/skills/development/council/SKILL.md`)
أنشئ المجلد والملف بالصيغة التالية لفرض خطوات العمل الأربع تلقائياً:

```markdown
---
name: ai-coding-council
description: Multi-model coding council with prompt refiner, Gemini planner, GPT coder, and Claude reviewer.
version: 1.0.0
author: user
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [coding, council, multi-model, token-saver]
---

# نظام المجلس البرمجي المدمج (AI Coding Council)

عند استلام أي طلب برمجي، يُمنع التنفيذ المباشر أو السماح لنموذج بمراجعة كوده. يجب اتباع المراحل التالية:

## المرحلة 0: هندسة البرومت (Prompt Refiner)
- حوّل طلب المستخدم الخام فوراً إلى برومت هندسي دقيق يحدد: (الهدف، الملفات المتأثرة، القيود، ومعيار النجاح).
- لا تكتب أي كود في هذه المرحلة.

## المرحلة 1: التخطيط المقتصد (Architect - Gemini)
- اقرأ ملف الذاكرة `.council-memory/summary.md` أولاً (إن وجد) لتجنب إعادة مسح المشروع.
- اقرأ الملفات المرتبطة مباشرة بالطلب فقط (تجاهل `node_modules`، `dist`، وملفات القفل).
- أخرج خطة مختصرة: `[مسار الملف -> الدالة -> التعديل المطلوب]`.

## المرحلة 2: التنفيذ الصامت (Coder - GPT via delegate_task)
- فوّض كتابة الكود لوكيل فرعي (`delegate_task`) عبر مزود `github_gpt` مع تزويده بخطة المرحلة 1 فقط.
- اكتب الكود النظيف فقط بدون مقدمات أو شروحات أو تكرار لملفات لم تتغير.

## المرحلة 3: المراجعة المتبادلة والفيتو (Reviewer - Claude via delegate_task)
- فوّض مراجعة الفروقات (`git diff` أو الأسطر المعدلة فقط) لوكيل فرعي عبر مزود `free_claude`.
- افحص: الثغرات الأمنية، الأخطاء المنطقية، وحالات الفشل (Edge Cases).
- **قاعدة الفيتو:** إذا وُجد خطأ حرج، أعد الكود للمرحلة 2 مع تقرير الخطأ لإصلاحه قبل الاعتماد.

## المرحلة 4: الاختبار وتحديث الذاكرة
- شغّل أمر الاختبار أو البناء في الطرفية للتأكد من سلامة الكود.
- أضف سطرين فقط يلخصان الإنجاز في `.council-memory/summary.md`.
```

---

## 3. خارطة التحسينات المستقبلية (للتطبيق من قِبل النموذج التنفيذي)
عند تهيئة أي مشروع برمجي جديد للعمل مع هذا المجلس، يجب على النموذج التنفيذي إضافة العناصر الأربعة التالية:

1. **إنشاء ذاكرة المشروع الدائمة (`.council-memory/`):**
   * إنشاء ملف `summary.md` لتسجيل ملخص كل مهمة منجزة، وملف `architecture.md` لتوثيق هيكل المشروع، مما يوفر ~70% من توكن القراءة المتكررة.
2. **تفعيل حارس السياق (`.hermesignore` / `.gitignore`):**
   * استبعاد مجلدات التبعيات والبناء (`node_modules/`، `.git/`، `dist/`، `build/`، `*.lock`) لمنع الوكيل من قراءة ملفات ضخمة غير مفيدة.
3. **التصنيف الذكي للمهام (Smart Triage):**
   * إضافة قاعدة في `SKILL.md` تسمح بتنفيذ التعديلات الشكلية البسيطة (CSS / نصوص) مباشرة عبر `gemini-2.5-flash` دون استهلاك حصص `github_gpt` أو `free_claude`.
4. **مُختبر الجودة الآلي (QA Gate):**
   * إضافة خطوة إلزامية لتوليد اختبار وحدة (Unit Test) سريع عبر نموذج مجاني (`qwen-2.5-coder:free`) وتشغيله في الطرفية قبل إغلاق الجلسة.

---

## 4. قائمة التحقق للنموذج التنفيذي بعد التطبيق
- [ ] التحقق من وجود مجلد `~/.hermes/skills/development/council/`.
- [ ] التحقق من صحة تنسيق ملف `config.yaml` عبر تشغيل الأمر: `hermes doctor`.
- [ ] إنشاء مجلد `.council-memory/` داخل مجلد العمل الحالي.
- [ ] إبلاغ المستخدم بالملفات التي تم إنشاؤها وتذكيره بوضع مفاتيحه المجانية في `~/.hermes/.env`.
