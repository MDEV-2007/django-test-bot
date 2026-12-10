# Ildizbek 2.0 — Personal AI Teacher: Audit va Master Plan

Sana: 2026-12-10 · Holat: faqat audit va reja (kod, migration, flag, deploy o'zgartirilmagan)
Asos: `feat/ildizbek-adaptive-teaching` @ `4f508cb` (origin/main'ga PR #74 → `4420ac2` orqali merge qilingan), working tree toza.

Belgilar:
- **[FAKT]** — kod, test yoki buyruq natijasi bilan tasdiqlangan (fayl:qator ko'rsatilgan).
- **[TAXMIN]** — mantiqiy xulosa, lekin prod yoki real o'lchov bilan tasdiqlanmagan.
- **[TEKSHIRISH KERAK]** — qaror qabul qilishdan oldin alohida tekshirilishi shart.

---

## 1. Executive Summary

Ildizbek hozir "chatbot" emas, balki Learning Intelligence ustiga qurilgan, faqat o'qiydigan (read-only) tutor qatlami: kontekstni Learner Twin, NBA, revision navbati va test natijalaridan oladi, reja tuzadi (NBA nomzodlaridan, LLM faqat tartiblaydi), xatolarni ehtimoliy sabab bilan tushuntiradi, 4 ta o'qitish rejimiga ega. Arxitektura yo'nalishi to'g'ri — uni qayta yozish kerak emas.

Asosiy bo'shliqlar (muhimlik tartibida):

1. **[FAKT] P0 — prod'da real token streaming ishlamaydi.** Prod `gunicorn -k uvicorn.workers.UvicornWorker` (ASGI) ostida ishlaydi (`docker-compose.yml:115`). Django 6.1 ASGI rejimida sync generatorli `StreamingHttpResponse`ni `sync_to_async(list)` bilan **to'liq buferlab**, keyin yuboradi (`django/http/response.py:541-549`). Tutor (`tutor/api.py:93`) va eski Mentor (`learning/api.py:88`) ikkalasi sync generator beradi. Natija: o'quvchi butun javobni oxirida bir marta oladi; testlar buni ushlamaydi, chunki test client WSGI yo'lidan yuradi.
2. **[FAKT] P0 — AI kvotasi noto'g'ri sarflanadi.** `_mentor_ai_allowed` chat view'da intentdan oldin chaqiriladi (`tutor/api.py:92`), shuning uchun "eslab qol" va "reja tuz" xabarlari ham kunlik AI limitini yeydi. Tutor va Mentor bitta `mentor_ai:` hisoblagichini bo'lishadi.
3. **[FAKT] P1 — token/cost hisobi taxminiy.** Stream uchun token = belgilar/4, `model_name='stream'`, `cost=0` (`tutor/chat.py:202-208`). Non-stream chaqiruvlar hammasi `endpoint='ask_groq'` bilan yoziladi — qaysi funksiya qancha sarflagani ko'rinmaydi.
4. **[FAKT] P1 — tutor bilim xaritasining faqat 8 mavzusini ko'radi** (`intelligence/twin.py:153,195` — `KNOWLEDGE_MAP_LIMIT=8`, `-attempts` bo'yicha). Kam mashq qilingan, lekin zaif mavzular promptga tushmasligi mumkin.
5. **[FAKT] P1 — interaktiv dars, o'qitish strategiyasini avtomatik tanlash va tushunishni tekshirish yo'q.** Rejimni o'quvchi qo'lda tanlaydi (`chat.py:47-61`); chat ichidagi "tekshiruv savoli" LLM matnidan iborat va hech qayerda evidence sifatida yozilmaydi.
6. **[FAKT] P2 — multimodal (rasm/ovoz/PDF/formula render) yo'q** — backend ham, frontend ham faqat matn.

Tavsiya: Phase 1'ni (streaming, provider layer, kvota, token accounting) boshqa hamma narsadan oldin bajarish. Teaching Intelligence (Phase 2) yangi bilim modeli yaratmaydi — u mavjud Twin/NBA/diagnosis natijalaridan strategiya tanlaydi va knowledge check'larni **mavjud savol banki va Sprint pipeline'i orqali** o'tkazadi, shunda evidence faqat bitta yo'l bilan (Twin) yoziladi.

---

## 2. Current Architecture

### 2.1 Modullar va holati

| Modul | Vazifa | Holat | Dalil |
|---|---|---|---|
| `tutor/models.py` | `TutorProfile`, `TutorMemory`, `TutorConversation`, `TutorMessage`, `LearningPlan`, `LearningPlanTask` | Ishlaydi | migrations 0001-0002, testlar |
| `tutor/context.py` | Context Engine: 9 bo'lim (settings, assessments, knowledge, forgetting, revision, mistakes, next_action, plan, memory), har biri `verified/estimate/recommendation/student` turida | Ishlaydi | `context.py:219-261` |
| `tutor/chat.py` | Deterministik intent router (remember/plan), prompt yig'ish, 4 rejim, SSE stream, analytics kartalari, exam practice havolalari | Ishlaydi (stream prod'da buferlanadi — §6) | `chat.py:270-363` |
| `tutor/plans.py` | Reja dvigateli: NBA + revision nomzodlari → LLM faqat tartib/ifoda (validatsiya bilan) → `proposed`; `accept_plan` faqat o'quvchi tasdig'i bilan `active` | Ishlaydi | `plans.py:285,348`; `UniqueConstraint` bitta faol reja/davr |
| `tutor/api.py` | 15 endpoint, hammasi `profile` bilan scope qilingan | Ishlaydi | `test_other_students_objects_are_404` |
| `tutor/flags.py` | Panel `FeatureFlag 'ildiz_ai_tutor'` (yo'q = off, `admin_only` = superadmin beta) | Ishlaydi | `flags.py:9-20` |
| `tutor/management/commands/send_plan_reminders.py` | Opt-in Telegram eslatma | Ishlaydi | testda `reminders sent: 1` |
| `core/ai_client.py` | Groq (model zanjiri + dead-model kesh) → Ollama fallback; circuit breaker; `<think>` tozalash; stream faqat Groq | Qisman (§6) | `ai_client.py:237-464` |
| `intelligence/twin.py` | **Mastery'ning yagona yozish yo'li**: observation → BKT + confidence → `LearnerSkillState`, `LearnerSkillEvent` bilan idempotent | Ishlaydi | `twin.py:36-90` (`select_for_update` + `(source, source_id)` tekshiruvi) |
| `intelligence/observations.py` | Manbalar: `test`, `sprint` (sprint/blitz/loop_sprint), `revision` | Ishlaydi | `observations.py:20-24` |
| `intelligence/nba.py` | Qoidaga asoslangan NBA (revision → diagnostic → practice → new_topic → mixed) | Ishlaydi | `nba.py:39-116` |
| `intelligence/diagnosis.py` | `error_hypotheses`, `classify_mistakes` (forgotten/confused_concepts/not_understood/careless/unknown + `strong/hypothesis`) | Ishlaydi | `diagnosis.py:58-127` |
| `intelligence/models_math/` | bkt, pfa, irt, forgetting, confidence, cdm, dkt, bandit, evaluation | BKT/forgetting/IRT ishlatiladi; DKT/CDM gate ortida | `advanced_models.py:14-80` |
| `intelligence/selection.py` | IRT theta bo'yicha savol tanlash, exposure | Ishlaydi (Loop/Arena) | — |
| `intelligence/revision_policy.py` | Adaptive revision eksperimenti | Prod'da eksperiment ishlayapti (xotira yozuvi) | [TEKSHIRISH KERAK] joriy holat |
| `analytics/learning.py`, `recommendations.py` | Learning analytics KPI/insight/mistakes; chatda kartalar | Ishlaydi, flag `learning_analytics` | 27 test |
| `analytics/prediction.py` + `ScorePrediction` | DTM bali "chiziqli moslashtirish" | Ishlaydi, lekin **kalibrlanmagan** | `analytics/models.py:15`; `/progress` sahifasida ko'rsatiladi |
| `learning/services.py` | Eski AI Mentor: RAG (published Lesson), kvota (free 30 / pro 150 kun), minutiga 8 | Ishlaydi; tutor fallback sifatida ishlatadi | `services.py:16-52,143,193` |
| `learning_loop/` | `DailyLearningLoop`; savollar Sprint `MODE_LOOP_SPRINT` orqali | Ishlaydi; Twin'ga Sprint orqali boradi | `sprint/services.py:147` |
| `premium/entitlements.py` | Monetizatsiyaning yagona manbai (PRO, PRO MAX kreditlari, flaglar) | Ishlaydi; **AI limitlari bu yerda emas** | `entitlements.py:1-42` |

Graphify: repoda topilmadi; tahlil targeted grep/read bilan qilindi.

### 2.2 Haqiqiy data flow [FAKT]

```
Test yakuni (tests_app/api.py:1242, classroom/grading.py:154) ─┐
Sprint/Loop javobi (sprint/services.py:147) ───────────────────┼─► twin.schedule_* ─► on_commit ─► background
Revision review (tests_app/api.py:1673) ──────────────────────┘        │
                                                                        ▼
                                  observations ─► BKT+confidence ─► LearnerSkillState / LearnerSkillEvent (idempotent)
                                                                        │
              ┌──────────────── knowledge_map (top-8, forgetting bilan) ┤
              │                 nba.decide, diagnosis.*                  │
              ▼                                                          │
   tutor.context.build_context (+ Attempt, AttemptAnswer, RevisionItem, TutorProfile, TutorMemory, LearningPlan)
              │  (60s kesh, bust() yozuvdan keyin)
              ▼
   tutor.chat.build_messages ─► ask_groq_stream ─► SSE ─► /mentor UI
   tutor.plans.generate_plan ─► proposed ─(o'quvchi)─► active ─► today_api ─► DailyPlanCard (Home)
```

Muhim: tutor Learning Loop **event'larini bevosita o'qimaydi**; u Twin'ning derived state'ini (`LearnerSkillState`) va xom `Attempt/AttemptAnswer` qatorlarini o'qiydi. Bu to'g'ri dizayn (bitta manba), ikki xil o'qish yo'li esa mumkin bo'lgan nomuvofiqlik manbai: masalan Twin flag o'chiq bo'lsa (`twin.is_enabled()`), knowledge bo'limi "o'chirilgan" deydi, lekin mistakes bo'limi baribir `diagnosis.classify_mistakes` orqali `LearnerSkillState`ni o'qiydi.

Chat o'zi hech qanday learning evidence yozmaydi [FAKT] — bu to'g'ri va saqlanishi kerak.

---

## 3. Existing Capabilities (qayta yaratilmasin)

| Talab (spec) | Mavjud | Qayerda |
|---|---|---|
| Learner Twin, BKT, forgetting | Ha | `intelligence/twin.py`, `models_math/` |
| PFA, IRT 2PL, Rasch | Ha (PFA+IRT benchmark, 2PL saqlangan) | `models_math/pfa.py`, `irt.py`, `ModelParameterSet` |
| Knowledge Map | Ha (top-8) | `twin.knowledge_map` |
| NBA | Ha (qoidalar, `Recommendation` tracking, skip cooldown) | `intelligence/nba.py` |
| Revision Engine | Ha (`RevisionItem`, `due_q`, adaptive experiment) | `tests_app/revision.py`, `revision_policy.py` |
| Diagnostic sprint | Ha | `intelligence/diagnostic.py`, `dashboard/diagnostic_api` |
| Mistake classification | Qisman (5 kategoriya) | `diagnosis.classify_mistakes` |
| Plan generation + acceptance | Ha (proposed → active, conflict 409, replace) | `tutor/plans.py` |
| Daily tasks + Home | Ha | `today_api`, `DailyPlanCard.tsx` |
| Task evidence Twin'dan | Ha (task belgilash mastery emas) | `plans.task_evidence` |
| Conversational memory | Ha (explicit, o'quvchi tomonidan, ≤50, o'chirish mumkin) | `TutorMemory`, `memory_api` |
| Transparency | Ha (`/api/tutor/context/`) | `context_api` |
| Teaching modes | 4 ta, qo'lda | `chat.MODES` |
| Exam mode practice links | Ha (ma'lumotdan, LLM'dan emas) | `chat.practice_links` |
| Chat threads, retention | Ha (50 thread, 30 kun) | `chat.py:21-25` |
| Partial stream belgisi | Ha | `chat.py:338-341` |
| RAG (published lessons) | Ha | `learning.services._build_mentor_context` |
| Subject adapters | Ha | `intelligence/adapters.py` |
| Xavfsiz render | Ha (HTML yaratilmaydi, React node) | `components/MentorMessage.tsx` |
| Admin metrics | Ha (aggregatsiya, matnsiz) | `admin_stats_api` |
| Experiment engine | Ha | `intelligence/experiments.py` |

---

## 4. Missing Capabilities

| # | Imkoniyat | Holat | Izoh |
|---|---|---|---|
| M1 | Real-time streaming (ASGI) | Yo'q [FAKT] | §6.1 |
| M2 | Markaziy model/provider konfiguratsiyasi, task bo'yicha model tanlash | Yo'q | Model nomlari: `ai_client.DEFAULT_GROQ_FALLBACKS`, `settings.GROQ_MODEL`, `GROQ_TAGGING_MODEL`, `AIUsageLog.model_name` default'i (`'llama-3.3-70b-versatile'` — o'chirilgan model) |
| M3 | Aniq token/cost accounting | Yo'q | §6.3 |
| M4 | Avtomatik teaching strategy tanlash va almashtirish | Yo'q | `TutorMemory.kind='strategy'` modelda bor, lekin hech qayerda yozilmaydi [FAKT: `source='system'` yozuvi yo'q] |
| M5 | Interaktiv dars state machine (not started → … → needs revision) | Yo'q | — |
| M6 | Knowledge check (savol bilan tushunishni tekshirish), evidence bilan | Yo'q | — |
| M7 | Reja natijaga qarab yangilanishi (diff ko'rsatib) | Qisman | `LearningPlan.replaces` maydoni bor, avtomatik taklif yo'q |
| M8 | Mistake: time pressure | Yo'q, lekin data bor | `AttemptAnswer.time_spent_sec` (`tests_app/models.py:601`), `sprint` (`sprint/models.py:153`). To'ldirilganlik darajasi [TEKSHIRISH KERAK] |
| M9 | Mistake: weak prerequisite | Yo'q, data yo'q | Repoda prerequisite grafi yo'q [FAKT: grep] — kontent ishi |
| M10 | Mistake: misread question / rule misapplied | Aniqlab bo'lmaydi | `diagnosis.py:61-64` buni ochiq aytadi — to'g'ri |
| M11 | Multimodal (rasm, ovoz, PDF, formula render) | Yo'q | Frontendda KaTeX/markdown kutubxonasi yo'q [FAKT: package.json] |
| M12 | Exam prediction validatsiyasi | Yo'q | `ScorePrediction.predicted_dtm` chiziqli, real DTM natijalari bilan solishtirilmagan; `/progress`da `ready` bo'lsa ko'rsatiladi |
| M13 | Entitlement'da AI limitlari | Yo'q | Limitlar `learning/services.py` konstantalarida, `premium/entitlements.py`da emas |
| M14 | Stop/cancel tugmasi (AbortController) | Yo'q [FAKT] | `lib/tutor.ts`, `mentor/page.tsx` |
| M15 | Ta'lim samaradorligini mustaqil o'lchash | Qisman | `admin_stats_api` engagement; learning gain Twin'da bor, lekin tutor ta'siri bilan bog'lanmagan |

---

## 5. Learning Intelligence Integration Map

| Tutor ehtiyoji | Manba (yagona) | Integratsiya qoidasi |
|---|---|---|
| Mastery, confidence | `LearnerSkillState` (`twin.knowledge_map`, `recall_mastery`) | Faqat o'qish. Yangi mastery maydoni qo'shilmaydi |
| Zaif mavzular | `knowledge_map` | P1: `limit` parametrini tutor uchun kengaytirish yoki `weak_topics(profile, subject, n)` read-helper qo'shish (Twin ichida, bitta indekslangan so'rov) |
| Unutish xavfi | `recall_mastery` | Mavjud `_forgetting_section` — `knowledge_map`ni ikki marta chaqiradi; bitta natijani qayta ishlatish |
| Xato sabablari | `diagnosis.classify_mistakes`, `error_hypotheses` | Yangi kategoriyalar (time_pressure) shu funksiyaga qo'shiladi, tutorga emas |
| Keyingi qadam | `nba.decide` | Lesson/strategy NBA natijasini kirish sifatida oladi, uni almashtirmaydi |
| Takrorlash | `RevisionItem` + `due_q` | Lesson "needs revision" holati yangi revision item yaratmaydi — mavjud test/sprint xatolari allaqachon yaratadi |
| Knowledge check evidence | **Sprint pipeline** (`QuizSession` + `sprint.services` → `schedule_source('sprint')`) | Chatda bank savoli ko'rsatiladi, javob Sprint answer sifatida yoziladi → Twin idempotent yangilanadi. LLM baholagan erkin javob **evidence emas** |
| Reja | `tutor.plans` (NBA nomzodlari) | O'zgarishsiz qoladi; adaptatsiya = yangi `proposed` reja + `replaces` + diff |
| Imtihon tayyorgarligi | test bank, `intelligence/diagnostic.py`, `selection.py` (IRT) | Yangi test engine yaratilmaydi |
| Eksperiment | `intelligence/experiments.py` | Strategy A/B shu orqali (consent qoidasi saqlanadi) |

Idempotency qoidasi: har qanday yangi evidence manbasi `observations.SOURCES`ga qo'shiladi va `(source, source_id)` juftligi bilan bir marta qo'llanadi. Tutor hech qachon `apply_observations`ni bevosita chaqirmaydi.

---

## 6. AI Provider & Streaming Audit

### 6.1 Streaming [FAKT, P0]

- Prod: `gunicorn ... -k uvicorn.workers.UvicornWorker ... config.asgi:application` (`docker-compose.yml:115`); `config/asgi.py` HTTP'ni `get_asgi_application()`ga beradi.
- Django 6.1 (`requirements/base.txt:4`): `StreamingHttpResponse.__aiter__` sync iterator uchun ogohlantirish beradi va `await sync_to_async(list)(self.streaming_content)` bilan butun generatorni tugashini kutadi.
- `tutor/api.py:93` va `learning/api.py:88` sync generator uzatadi → javob to'liq tayyor bo'lgandan keyin yuboriladi. `X-Accel-Buffering: no` (nginx) bu muammoni hal qilmaydi.
- Qo'shimcha oqibat: o'quvchi tabni yopsa, generator baribir oxirigacha ishlaydi (Groq tokenlari sarflanadi), chunki u thread ichida `list()` bilan iste'mol qilinmoqda.
- Testlar (`test_tutor.py:47` — `b''.join(response.streaming_content)`) sync yo'lni tekshiradi, shuning uchun bu ushlanmaydi.

Yechim (minimal): view'da async generator — sync `stream_reply` iteratorini har bo'lak uchun `sync_to_async(next)` bilan olish (DB ishlari thread_sensitive yo'lda qoladi), `asyncio.CancelledError`da iteratorni yopish. Groq HTTP mijozini almashtirish shart emas. Tasdiqlash: uvicorn ostida `curl -N` bilan birinchi bayt vaqti (TTFB) < 2s va bo'laklar alohida kelishi; ASGI integratsion test (`django.test.AsyncClient` bilan `streaming_content`ni `async for` orqali o'qish va birinchi chunk oxirgisidan oldin kelishini tekshirish).

### 6.2 Provider layer

| Mavzu | Hozir | Muammo |
|---|---|---|
| Timeout | non-stream 10s, tutor stream 20s read, connect 3s | Stream timeout har bir chunk o'qishiga, umumiy javob vaqtiga emas |
| Retry | Faqat model-missing/json-validate'da keyingi model | 429/5xx'da retry yo'q (to'g'ri — kvotani tejaydi), lekin backoff/Retry-After hisobga olinmaydi |
| Fallback | Stream: faqat Groq; keyin `build_mentor_reply` (yana `ask_groq` → Ollama → qoidalar) | Stream bo'sh qolsa bitta xabar uchun Groq'ga ikkinchi chaqiruv ketadi: eng yomon holatda 20s + 10s + Ollama 60s [FAKT: `chat.py:350-354`, `ai_client.py:339`] |
| Circuit breaker | Tarmoq xatosida 5 daqiqa | Yaxshi |
| Model tanlash | Bitta global zanjir | Oddiy savol va murakkab tushuntirish bir xil modelda; vision/STT modeli yo'q |
| Konfiguratsiya | Tarqoq (M2) | Model nomi kodda, `.env`da va model default'ida |

### 6.3 Token accounting va cost

- Stream: `prompt_chars//4`, `model_name='stream'`, `cost=0` (`chat.py:202-208`).
- Non-stream: real `usage` olinadi, lekin narx konstantasi eski llama narxi (`ai_client.py:268-269`) va `endpoint='ask_groq'` hamma joyda.
- Groq OpenAI-mos API'si stream oxirida usage qaytarishi mumkin (`stream_options.include_usage` yoki `x_groq.usage`) — [TEKSHIRISH KERAK] joriy Groq hujjatida va real javobda.

### 6.4 Rate limits va kvota

- Minutiga 8 so'rov, kunlik free 30 / pro 150 (`learning/services.py:16-42`) — tutor va mentor bitta hisoblagich.
- Kvota intentdan oldin sarflanadi [FAKT, `api.py:92`]. Reja generatsiyasi alohida limitga ega (15/kun, `api.py:24`) va u ham `_mentor_ai_allowed`ni chaqirib, chat kvotasini yeydi (`api.py:292`).
- `_is_pro` (`api.py:43`) `has_active_premium_lessons` ishlatadi, `premium/entitlements.py`ni emas — PRO MAX va kelajakdagi tariflar uchun yagona manba buziladi.

### 6.5 Conversation context limits

- Tarix: 6 xabar (quick: 2), har biri 1500 belgigacha; kontekst 6000 belgigacha kesiladi (`context.py:273`). Kesish oxiridan bo'ladi → oxirgi bo'limlar (`plan`, `memory`) birinchi bo'lib yo'qoladi [FAKT, tartib `context.py:219`].
- Token budjet emas, belgi budjeti; o'zbek lotin matni uchun 4 belgi/token taxmini [TAXMIN] noaniq.

---

## 7. Frontend Audit

| Element | Holat | Izoh |
|---|---|---|
| `/mentor` sahifa (723 qator) | Tutor va eski Mentor bitta sahifada `tutor` flagiga qarab | Ishlaydi |
| Threadlar ro'yxati, yangi chat, o'chirish | Bor | — |
| Rejim tanlash (4 ta) | Bor (radio) | — |
| Reja taklifi kartasi | `components/tutor/PlanProposalCard.tsx` | Bor |
| Analytics kartalari | `ChatAnalyticsCards` | Bor (flag) |
| Home: bugungi vazifalar | `components/dashboard/DailyPlanCard.tsx` (`TODAY_PATH`) | Bor |
| Markdown render | O'z parseri, HTML yaratmaydi | Xavfsiz [FAKT] |
| Formula (LaTeX) | Yo'q | Matematika/fizika uchun kerak |
| Stop tugmasi / abort | Yo'q | Stream tuzatilgandan keyin kerak bo'ladi |
| Dars progressi UI | Yo'q | Phase 2 |
| Rasm/ovoz kiritish | Yo'q | Phase 5 |
| Brend ranglari | [TEKSHIRISH KERAK] — hozirgi dizayn tizimi "Pastel Studio"/emerald; `#2D6A4F`/`#E9C46A` mavjud tokenlarga moslashtirilishi kerak, yangi palitra qo'shilmasin | — |

Frontend qayta yozilmaydi: yangi komponentlar (`LessonCard`, `KnowledgeCheckCard`, `PlanDiffCard`) mavjud `PlanProposalCard` va `ChatAnalyticsCards` naqshi bo'yicha SSE event turlari sifatida qo'shiladi (`{lesson: ...}`, `{check: ...}`).

---

## 8. Security Audit

| Mavzu | Holat | Dalil / tavsiya |
|---|---|---|
| Authentication | JWT, `IsAuthenticated` | — |
| Authorization / IDOR | Har bir obyekt `profile` bilan olinadi | `test_other_students_objects_are_404`, `test_delete_and_isolation` |
| Flag gate | Backendda (`TutorEnabled`) | Frontend yashirishi xavfsizlik emas — to'g'ri bajarilgan |
| Mass assignment | Settings whitelist | `api.py:156-181` |
| Prompt injection | Ma'lumot `<<< >>>` ichida, 11-qoida | Delimiter ichidagi `>>>` tozalanmaydi — xotira/savol matni blokni "yopishi" mumkin. P1: ma'lumot ichidagi `<<<`/`>>>`ni neytrallash |
| Memory poisoning | Faqat o'quvchi yozadi, `[O'QUVCHI AYTGAN]` belgisi, 300 belgi, ≤50 | Yaxshi. Tizim yozuvlari qo'shilsa ham manba belgisi saqlansin |
| HTML rendering | React node, HTML yo'q | Yaxshi |
| PII | Kontekstda ism/telefon yo'q | `test_prompt_has_no_identifiers_and_no_other_students_data` |
| Hallucination | 5, 6, 7, 14, 15-qoidalar; raqamlar kartalardan | LLM tarix faktlarida xato qiladi (avvalgi tajriba: Groq gpt-oss-120b Tarix xatolari) — "AI ogohlantirish" belgisi chatda ham bo'lishi kerak [TEKSHIRISH KERAK UI'da] |
| Rate limiting | Minut + kun | §6.4 |
| Streaming interruption | Partial belgisi bor; disconnect'da generation to'xtamaydi | §6.1 |
| Duplicate events | Twin idempotent | Chat evidence yozmaydi |
| Race conditions | `accept_plan` constraint + 409; `start_conversation` cap | Bir vaqtda ikki yangi thread — cap delete xavfsiz [TAXMIN] |
| DB performance | `save_message` har xabarda 2 ta retention DELETE | P2: kunlik management command'ga ko'chirish |
| Logging | `AIUsageLog`, matnsiz admin stats | Yaxshi |

---

## 9. Free/Premium Entitlement Audit

- [FAKT] `premium/entitlements.py` — mock/kredit uchun yagona manba; AI uchun emas.
- [FAKT] Tutor `_is_pro` = `has_active_premium_lessons` or staff/superuser/superadmin (`api.py:43-46`).
- [FAKT] Free va PRO bir xil Twin/NBA/kontekstdan foydalanadi — ikki dvigatel yo'q. Saqlansin.
- Taklif: `premium/entitlements.py`ga `ai_limits(profile) -> {chat_per_day, plans_per_day, lessons_per_day, multimodal: bool, model_tier}` qo'shish; `learning/services.mentor_daily_limit` va `tutor/api._is_pro` shu funksiyani chaqiradi. Qiymatlar `SubscriptionPlan` yoki konstantada (biznes qarori — §16).
- Kvota hisoblagichlari funksiya bo'yicha alohida (chat, lesson, plan, multimodal) va faqat haqiqiy LLM chaqiruvidan oldin oshiriladi.

---

## 10. Target Architecture

```
Learning Events (test, sprint/loop, revision)  ── mavjud
        ↓
Learner Twin + Knowledge Map + NBA + Diagnosis ── mavjud (yagona manba)
        ↓
Tutor Context Engine (tutor/context.py)         ── kengaytiriladi: weak-topics helper, token budjet, kesish ustuvorligi
        ↓
Teaching Intelligence (tutor/teaching.py, YANGI, sof funksiyalar)
   - choose_strategy(context, lesson_state, history) → strategy + sabab
   - next_lesson_step(lesson) → explain | example | check | feedback | complete | needs_revision
        ↓
AI Gateway (core/ai_client.py + core/ai_models.py, YANGI config)
   - task → model (chat_fast, explain_strong, json_plan, vision, stt)
   - async stream, real usage, per-endpoint cost
        ↓
Ildizbek (tutor/chat.py) ── SSE: delta | plan | cards | practice | lesson | check
        ↓
Practice & Assessment ── mavjud Sprint/Test pipeline (bank savollari)
        ↓
Learning Events ── Twin idempotent yangilanadi
```

Yangi microservice yo'q. Yangi Django app yo'q — hammasi `tutor` va `core` ichida.

---

## 11. Phase-by-Phase Implementation Plan

Har bir vazifa formati: **ID — nom** · Priority · Complexity · Dependencies · Fayllar · Natija · Tekshirish.

### Phase 0 — Full Audit (bajarildi)

Ushbu hujjat. Qolgan [TEKSHIRISH KERAK] bandlari Phase 1 boshida yopiladi:
- **A0.1** Prod'da PR #74 deploy holati va `ildiz_ai_tutor`, `learning_analytics` flag qiymatlari. P0 · Low · — · server · Haqiqiy holat ma'lum · `docker compose exec web python manage.py shell` orqali FeatureFlag o'qish (faqat o'qish).
- **A0.2** Prod'da streaming buferlanishini real o'lchash. P0 · Low · — · — · TTFB dalili · brauzer DevTools / `curl -N` bilan Network timing.
- **A0.3** `time_spent_sec` to'ldirilganligi (%), Groq stream usage maydoni. P1 · Low · — · — · M8 va §6.3 qarori · SQL count; bitta test so'rovi.

### Phase 1 — Core Reliability

- **P1.1 — ASGI real streaming.** P0 · Medium · A0.2 · `tutor/api.py`, `learning/api.py`, (yangi kichik helper `core/streaming.py`) · Har chunk darhol yuboriladi; disconnect'da generator yopiladi · `AsyncClient` integratsion testi (birinchi chunk vaqti), uvicorn ostida `curl -N`, mavjud 89 test o'tadi.
- **P1.2 — Kvotani to'g'ri sarflash.** P0 · Low · — · `tutor/api.py`, `tutor/chat.py` · remember/plan intentlari va kesh kartalari AI kvotasini yemaydi; plan generatsiyasi alohida hisoblagich · Test: "eslab qol" 40 marta → chat kvotasi o'zgarmaydi.
- **P1.3 — Markaziy model konfiguratsiyasi.** P1 · Medium · — · `core/ai_models.py` (yangi, bitta dict + settings override), `core/ai_client.py`, `panel/models.AIUsageLog` default (migration kerak bo'lsa — §12) · Model nomlari bitta joyda; `ask_groq(task='chat_fast')` · grep: `qwen\|gpt-oss\|llama` faqat config faylida; unit test task→model.
- **P1.4 — Real token accounting va per-endpoint cost.** P1 · Medium · P1.3, A0.3 · `core/ai_client.py`, `tutor/chat.py`, `tutor/plans.py` · `AIUsageLog` real usage, model, endpoint (`tutor_chat`, `tutor_plan`, `tutor_lesson`), narx config'dan · Test: mock usage chunk → log qatori; `admin_stats_api` real tokenlarni ko'rsatadi.
- **P1.5 — Stream fallback zanjirini qisqartirish.** P1 · Low · P1.1 · `tutor/chat.py` · Stream bo'sh qolsa Groq'ga qayta chiqilmaydi (circuit/429 holatida) — to'g'ridan Ollama yoki qoida; umumiy deadline (masalan 25s) · Test: stream exception + `ask_groq` chaqirilmaganini assert.
- **P1.6 — Context Engine tuzatishlari.** P1 · Low · — · `tutor/context.py`, `intelligence/twin.py` (read helper) · Zaif mavzular top-8 cheklovidan qat'i nazar kiradi; `knowledge_map` bir marta; kesish bo'lim ustuvorligi bilan (memory/plan saqlanadi); delimiter neytrallash · Test: 12 mavzuli o'quvchi, eng zaifi 9-o'rinda → promptda bor; `>>>` injection testi.
- **P1.7 — Entitlement'ga AI limitlari.** P1 · Medium · biznes qarori (§16) · `premium/entitlements.py`, `learning/services.py`, `tutor/api.py` · Bitta `ai_limits(profile)`; PRO MAX qo'llab-quvvatlanadi · Test: free/pro/pro_max/staff matritsasi.

### Phase 2 — Teaching Intelligence

- **P2.1 — Strategy selector.** P1 · Medium · P1.6 · `tutor/teaching.py` (yangi, sof), `tutor/chat.py` · Strategiya (simple, step_by_step, socratic, example, analogy, guided, exam, revision) mastery/confidence/xato kategoriyasi/o'quvchi uslubidan deterministik tanlanadi; o'quvchi tanlagan rejim ustun · Unit testlar: past mastery → step_by_step; forgotten → revision; ≥80% → socratic; bo'sh Twin → simple + diagnostika taklifi.
- **P2.2 — Strategiyani almashtirish.** P1 · Medium · P2.1, P2.4 · `tutor/teaching.py`, `TutorMemory(kind='strategy', source='system')` · Knowledge check muvaffaqiyatsiz bo'lsa keyingi qadamda boshqa strategiya; muvaffaqiyatli strategiya xotiraga `system` sifatida (o'quvchi ko'radi/o'chiradi) · Test: 2 ta noto'g'ri check → strategiya o'zgaradi.
- **P2.3 — Interaktiv dars state machine.** P1 · High · P2.1 · `tutor/models.py` (minimal `TutorLesson` — §12), `tutor/lessons.py`, `tutor/api.py`, frontend `LessonCard` · Holatlar: not_started → in_progress → awaiting_answer → feedback → completed / needs_revision; sahifa yangilansa davom etadi · Test: holat o'tishlari, refresh'dan keyin resume, boshqa o'quvchi darsi 404.
- **P2.4 — Knowledge check bank savollari bilan.** P0 (Phase 2 ichida) · High · P2.3 · `tutor/lessons.py`, `sprint/services.py` (mavjud API orqali), `intelligence/selection.py` · Check savoli mavzu bo'yicha bankdan (IRT tanlov), javob Sprint answer sifatida yoziladi → Twin; LLM faqat tushuntiradi · Test: bitta javob ikki marta yuborilsa `LearnerSkillEvent` bitta; LLM javobi evidence yaratmaydi.

### Phase 3 — Adaptive Planner

- **P3.1 — 30 kunlik imtihon rejasi va kunlik daqiqa budjeti.** P1 · Medium · — · `tutor/plans.py` · `daily_minutes`, zaif mavzu og'irligi, revision jadvali, haftalik checkpoint; mavjud `weekly_candidates` kengaytiriladi · Test: 45 daq budjet → kunlik yig'indi ≤45; zaif mavzuga ko'proq vaqt.
- **P3.2 — Natijaga qarab reja yangilash taklifi.** P1 · Medium · P3.1 · `tutor/plans.py`, `today_api`, `PlanDiffCard` · Twin sezilarli o'zgarsa yangi `proposed` reja + `replaces` + diff; avtomatik qabul yo'q · Test: faol reja o'zgarmaydi, taklif paydo bo'ladi, accept → eski arxivlanadi.
- **P3.3 — Home'da Ildizbek vazifalari.** P2 · Low · P3.2 · `DailyPlanCard.tsx` · Faqat bugungi vazifa + taklif bo'lsa bitta banner · Brauzer tekshiruvi (mobil/desktop).
- **P3.4 — NBA bilan sinxronizatsiya.** P2 · Low · — · `intelligence/nba.py` (o'qish), `tutor/plans.py` · Faol reja vazifasi bajarilganda NBA tavsiyasi bilan ziddiyat yo'q (`Recommendation` outcome yoziladi) · Test.

### Phase 4 — Mistake Intelligence

- **P4.1 — time_pressure kategoriyasi.** P1 · Low · A0.3 · `intelligence/diagnosis.py` · `time_spent_sec` savol mediani bilan solishtiriladi; faqat data bo'lsa; "hypothesis" · Test: data yo'q → kategoriya chiqmaydi.
- **P4.2 — Xatodan o'xshash mashq.** P1 · Low · — · `diagnosis.classify_mistakes` (`practice_href` bor) · Mavjud havola chat kartasiga aylantiriladi · Test.
- **P4.3 — Weak prerequisite.** P2 · High · kontent: mavzu prerequisite ro'yxati (ekspert) · `learning.Topic` yoki taxonomy JSON adapter bloki · Faqat ekspert tasdiqlagan bog'lanishlar bilan · Kontent kelmaguncha boshlanmaydi.
- **P4.4 — Mistake → revision.** P2 · Low · — · mavjud `RevisionItem` · Yangi model yo'q; chatda "takrorlash navbatida" allaqachon bor — faqat UI kartasi.

### Phase 5 — Multimodal & Exam Preparation

- **P5.1 — Formula render (KaTeX).** P1 · Low · — · `MentorMessage.tsx` · `$...$` xavfsiz render (HTML emas, KaTeX `trust:false`) · Vizual test.
- **P5.2 — Rasm orqali masala.** P2 · High · P1.3, provider vision modeli [TEKSHIRISH KERAK: Groq'da joriy vision model va o'zbek matnni OCR sifati] · `tutor/api.py` (upload, hajm/turi cheklovi, EXIF o'chirish, saqlamaslik yoki qisqa TTL), `core/ai_client.py` · Premium + flag · Test: noto'g'ri tur 400, limit, boshqa o'quvchi fayli yo'q.
- **P5.3 — Ovozli savol (STT).** P2 · Medium · provider STT [TEKSHIRISH KERAK: o'zbek tili sifati] · Flag ortida, pilot.
- **P5.4 — DTM exam prep.** P1 · Medium · mavjud test bank, `intelligence/diagnostic.py` · Fan diagnostikasi → mavzu assessment → timed practice → zaiflik tahlili → exam plan (P3.1) · Test.
- **P5.5 — DTM prognozini gate qilish.** P1 · Low · real DTM natijalari datasi · `analytics/prediction.py`, `/progress` · Validatsiya bo'lmaguncha Ildizbek prognozni aytmaydi; UI'da "taxminiy, tasdiqlanmagan" yoki yashirish (biznes qarori) · Test: tutor kontekstida `predicted_dtm` yo'q.

### Phase 6 — Optimization

- **P6.1 — Retention'ni background'ga.** P2 · Low · `tutor/chat.py`, management command · Xabar yozish 2 DELETE'siz · Test.
- **P6.2 — Observability.** P2 · Low · `admin_stats_api` · p50/p95 TTFB, umumiy latency, cost/session, fallback ulushi · Test.
- **P6.3 — Quality evaluation.** P1 · Medium · P2.4 · `tutor/management/commands/tutor_eval.py` · Oltin savollar to'plami (fan bo'yicha), mavzudan chetga chiqmaslik, to'qilgan raqam yo'qligi; learning gain: Ildizbek darsidan keyingi 7 kunda shu mavzu mastery o'zgarishi vs nazorat (Experiment engine, consent qoidasi bilan) · Hisobot.

---

## 12. Required Database Changes

Bu bosqichda migration yaratilmaydi. Keyinchalik kerak bo'ladiganlar (hammasi additive):

| O'zgarish | Phase | Sabab | Alternativa tekshirildi |
|---|---|---|---|
| `TutorLesson` (profile, conversation FK, topic FK, subject FK, state, strategy, step, checks_total, checks_correct, started_at, completed_at, updated_at; indeks `(profile, state)`) | P2.3 | Dars progressi refresh'dan keyin tiklanishi | `LearningPlanTask` — reja vazifasi, dars ichidagi qadamni saqlamaydi; `TutorConversation` — holat maydoni yo'q. Variant: `TutorConversation`ga `lesson_state` JSON qo'shish — kamroq jadval, lekin so'rov va constraint yomonroq. Tavsiya: alohida kichik model |
| `TutorLesson`↔`QuizSession` bog'lanishi (nullable FK) | P2.4 | Check javoblarini Sprint'ga ulash | Yangi answer jadvali yo'q |
| `AIUsageLog.model_name` default'ini olib tashlash yoki to'g'rilash | P1.3 | O'chirilgan model nomi default | Faqat kodda to'g'rilash ham mumkin (migration kerak bo'lmasligi mumkin — Django default o'zgarishi migration yaratadi) |
| `TutorMemory.kind='strategy'` | P2.2 | Mavjud | Yangi maydon kerak emas |

---

## 13. Required API Changes

| Endpoint | Phase | O'zgarish |
|---|---|---|
| `POST /api/tutor/chat/stream/` | P1.1, P1.2 | Async streaming; kvota faqat LLM yo'lida; yangi SSE event turlari: `lesson`, `check` |
| `GET /api/tutor/lessons/?state=` | P2.3 | O'quvchining darslari |
| `POST /api/tutor/lessons/` | P2.3 | Mavzu bo'yicha dars boshlash (NBA yoki tanlangan mavzu) |
| `GET /api/tutor/lessons/<id>/` | P2.3 | Resume |
| `POST /api/tutor/lessons/<id>/answer/` | P2.4 | Check javobi → Sprint pipeline |
| `GET /api/tutor/today/` | P3.2 | `proposed_update` (diff) maydoni |
| `GET /api/tutor/admin/stats/` | P6.2 | TTFB, cost, fallback ulushi |
| `POST /api/tutor/chat/image/` | P5.2 | Faqat flag + entitlement bilan |

Barcha yangi endpointlar: `TUTOR` permission, profile scope, input validatsiya, rate limit.

---

## 14. Required Frontend Changes

- `lib/tutor.ts`: AbortController, yangi event turlari (`lesson`, `check`).
- `app/mentor/page.tsx`: stop tugmasi; rejim tanlovida "Avto" (P2.1).
- Yangi: `components/tutor/LessonCard.tsx`, `KnowledgeCheckCard.tsx`, `PlanDiffCard.tsx` — `PlanProposalCard` naqshida, mavjud design kit (`components/design/kit.tsx`) bilan.
- `MentorMessage.tsx`: KaTeX (P5.1).
- `DailyPlanCard.tsx`: reja yangilash taklifi banneri (P3.3).
- Yangi dashboard kartalari qo'shilmaydi.

---

## 15. Test Strategy

Mavjud: `tests/test_tutor.py` (62 test), `tests/test_learning_analytics.py` (27) — 2026-12-10 lokal: **Ran 89 tests, OK (46.8s)**. AI chaqiruvlar mock qilingan.

Qo'shiladigan testlar (spec talabi → test):

| Talab | Test |
|---|---|
| Real streaming | `AsyncClient` + ASGI: birinchi chunk javob tugashidan oldin; disconnect'da generator yopiladi |
| Turli bilim darajasi | Fixture: bo'sh Twin, past (<40%), o'rta, yuqori (>80%) → strategiya va kontekst |
| Turli fanlar | Tarix, Matematika, Ona tili adapter instruktsiyasi promptda |
| Har xil mode | Mavjud + "Avto" |
| Xato javoblar | classify_mistakes yangi kategoriya |
| Yetarli bo'lmagan ma'lumot | "Ma'lumot yetarli emas" (mavjud test kengaytiriladi) |
| Groq timeout / provider failure | Mavjud `test_provider_failure_falls_back` + ikkinchi Groq chaqiruvi yo'qligi |
| Interrupted stream | Mavjud `test_cut_off_stream_is_marked_and_logged` |
| Conversation continuation | Mavjud + lesson resume |
| Memory isolation | Mavjud |
| Plan acceptance/task completion | Mavjud + diff taklifi |
| Free/Premium | `ai_limits` matritsasi |
| Concurrent requests | Bir lesson check'ga ikki parallel javob → bitta Twin event (`TransactionTestCase`) |
| Duplicate events | Idempotency |
| Prompt injection | `>>>` delimiter, xotiradagi buyruq |

Quality metrics (o'lchash usuli):
- Answer correctness / explanation quality: oltin to'plam + fan o'qituvchisi ko'rib chiqishi (SubjectReviewer roli mavjud, lekin hozir hech kim tayinlanmagan — bloker).
- Learning context relevance: avtomatik — javobda kontekstda yo'q raqam bormi.
- Knowledge improvement: Twin mastery o'zgarishi, dars qilingan vs qilinmagan mavzular (eksperiment, consent bilan).
- Revision effectiveness: mavjud adaptive-revision eksperimenti.
- Latency: TTFB p50/p95, umumiy vaqt.
- Cost per session: real token × config narx.

Model javobining "yaxshi ko'rinishi" o'quv natijasi hisoblanmaydi — faqat Twin/test evidence.

---

## 16. Risks & Dependencies

| Risk | Ta'sir | Choralar |
|---|---|---|
| Async streaming refaktori DB chaqiruvlarini async kontekstga olib chiqishi | `SynchronousOnlyOperation` | Generator sync qoladi, faqat `next()` `sync_to_async` orqali |
| Groq TPD/429 | Chat va tagging bir kvotada | P1.3 da task bo'yicha model; cost monitoring |
| LLM fakt xatolari (Tarix) | Noto'g'ri ta'lim | Faqat tasdiqlangan material, "AI javobi" belgisi, ekspert review |
| Ekspert yo'qligi | Quality eval va prerequisite bloklangan | Biznes qarori |
| Kichik prod data (~5 event/learner) | Strategy selector va prediction ishonchsiz | Confidence gate, "taxminiy" |
| Voyaga yetmaganlar, consent | Eksperimentlar va ovoz/rasm | Mavjud consent qoidasi, flag |
| `/mentor` sahifasi ikki rejimli (tutor/mentor) | Regression | Eski Mentor yo'lini o'zgartirmaslik, alohida testlar |
| Deploy | web + frontend birga, migratsiyalar web start'da | AGENTS.md workflow |

Biznes qarorlari kerak:
1. Free/PRO/PRO MAX uchun AI limitlari (chat, lesson, plan, multimodal).
2. DTM prognozi validatsiyaga qadar ko'rsatiladimi.
3. Multimodal faqat Premium'mi.
4. Ekspert o'qituvchilar (quality eval, prerequisite).

---

## 17. Acceptance Criteria

Phase 1:
- Prod'da (uvicorn) birinchi token ≤ 2s ichida, bo'laklar alohida keladi (DevTools dalili).
- Tab yopilganda Groq stream ≤ 1 chunk ichida to'xtaydi (log).
- "eslab qol"/"reja tuz" chat AI kvotasini kamaytirmaydi.
- Model nomlari faqat bitta config faylida.
- `AIUsageLog` tutor qatorlarida real model va token (Groq usage beradigan bo'lsa) yoki aniq "estimated" belgisi.
- 89 mavjud test + yangilar o'tadi.

Phase 2:
- Bo'sh Twin, past, o'rta, yuqori o'quvchilar uchun turli strategiya (unit test).
- Knowledge check javobi Twin'da aynan bitta event yaratadi; LLM matni event yaratmaydi.
- Refresh'dan keyin dars shu qadamdan davom etadi.

Phase 3:
- Reja hech qachon o'quvchi tasdig'isiz `active` bo'lmaydi.
- Yangilanish taklifi diff bilan ko'rsatiladi.

Phase 4:
- Har bir sabab `strength` bilan; data yetarli bo'lmasa kategoriya chiqmaydi.

Phase 5:
- Multimodal faqat flag + entitlement ortida, backend tekshiradi.
- Validatsiyasiz prognoz tutor javobida yo'q.

Phase 6:
- Admin stats'da TTFB p95, cost/session, fallback ulushi.

---

## 18. Recommended Implementation Order

1. A0.1–A0.3 (prod holatini faqat o'qish bilan tasdiqlash)
2. P1.1 ASGI streaming (+ Mentor endpoint ham)
3. P1.2 kvota tuzatish
4. P1.6 Context Engine tuzatishlari
5. P1.3 → P1.4 model config + token accounting
6. P1.5 fallback zanjiri
7. P1.7 entitlement AI limitlari (biznes qaroridan keyin)
8. P5.1 KaTeX (kichik, mustaqil, matematika uchun darhol foydali)
9. P2.1 strategy selector → P2.3 lesson state → P2.4 knowledge check → P2.2 strategy switching
10. P3.1 → P3.2 → P3.3 → P3.4
11. P4.1, P4.2, P4.4 (P4.3 kontent kelganda)
12. P5.4, P5.5, keyin P5.2/P5.3 pilot
13. P6.1–P6.3

Har bir qadam alohida PR, flag ortida, web+frontend deploy (AGENTS.md), flag faqat prod tekshiruvidan keyin yoqiladi.

---

## 19. Implementation Status (branch `feat/ildizbek-2-0`, 2026-12-10)

Facts below were checked with automated tests. "Browser" means checked by hand on local dev servers (Django runserver + Next dev) with the `tutor_demo` user. Groq returns `403` from the dev network, so every real-model path was tested with mocks and through the rules fallback only.

| Task | Status | Evidence |
|---|---|---|
| P1.1 ASGI streaming | Done | `test_sse_streaming` (ASGI client); first event at 0.11s on local uvicorn, before the fix it arrived at 6.97s |
| P1.2 quota after intent | Done | `test_ildizbek_reliability` |
| P1.3 model routing (`core/ai_models.py`) | Done | reliability tests |
| P1.4 real token usage and cost | Done | reliability tests; estimated tokens are flagged |
| P1.5 full knowledge map in context | Done | weak topic outside the top 8 reaches the prompt |
| P1.6 prompt budget and delimiters | Done | reliability tests |
| P1.7 AI tiers free/pro/pro_max/staff | Done | reliability tests. **Limit numbers are placeholders and need a business decision** |
| P2.1–P2.4 strategies and interactive lessons | Done, flag `ildizbek_lessons` off | `test_ildizbek_teaching`; browser: lesson start, check question, wrong answer switches strategy |
| P3.1 full exam plan | Done | `test_ildizbek_planner` |
| P3.2/P3.3 plan update proposal and banner | Done, never auto-accepted | planner tests; browser: banner with +/- diff |
| P3.4 NBA sync | Done | planner tests |
| P4.1 time_pressure | Done, needs ≥5 timed answers | `test_ildizbek_mistakes` |
| P4.2/P4.4 mistake practice links | Done | mistakes tests |
| P4.3 weak_prerequisite | **Code done, no data**: approved taxonomies have no `prerequisites` yet, so it never fires | mistakes tests (mocked taxonomy) |
| P5.1 KaTeX | Done | node check: `$...$`, `$$...$$`, `\(...\)`; `trust:false`, no HTML passes through |
| P5.2/P5.3 image and voice | **Code done, off**: flag `ildizbek_multimodal`, paid tiers only, and `GROQ_VISION_MODEL` / `GROQ_STT_MODEL` must be set. The model ids have not been checked against Groq yet | `test_ildizbek_multimodal_exam` (mocked provider) |
| P5.4 exam overview | Done | multimodal_exam tests; browser |
| P5.5 no DTM prediction in the tutor | Done | the tutor context never includes it, and `/exam/` returns `prediction: null` |
| P6.1 retention once a day | Done | `test_ildizbek_ops` |
| P6.2 quality stats and first-token latency | Done (panel migration 0009) | ops tests |
| P6.3 `tutor_eval` golden set | Done. **Cases are drafts and need a teacher's review** | ops tests |
| Stop button, strategy chip, "Avto" mode | Done | browser |

Still blocked and outside the code:
- AI limit numbers and pricing (business decision).
- Prerequisite data and golden-set review (subject experts).
- Vision and STT model choice, checked from a network that can reach Groq.
- Turning on the `ildizbek_lessons` and `ildizbek_multimodal` flags in prod (admin decision; both ship off and admin-only).
- A learning-gain claim. The admin stat is descriptive only, with no control group.
