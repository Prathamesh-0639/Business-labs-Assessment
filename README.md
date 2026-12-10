# Knowledge Brain MVP

हा Python prototype Brilliant Directories च्या public help center मधून छोट्या batches मध्ये articles आणतो, त्यातून प्रश्नाशी जुळणारे पुरावे शोधतो आणि निवडलेल्या Gemini किंवा Claude provider कडून citations सहित उत्तर तयार करतो. पुरावा अपुरा असेल तर उत्तर बनवण्याऐवजी human expert task तयार करतो. Expert उत्तर पुढच्या retrieval साठी SQLite मध्ये साठवले जाते.

## चालवणे

Python 3.11+ वापरा. PowerShell मध्ये:

```powershell
cd E:\Downloads\Business_Lab_Assessment(10_12_2026)\knowledge-brain-mvp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

`.env.example` ची copy केलेल्या `.env` मध्ये `GEMINI_API_KEY` साठी स्वतःची key भरा. Gemini साठी provider आधीच निवडलेला आहे. Claude वापरायचा असल्यास `LLM_PROVIDER=anthropic` आणि `ANTHROPIC_API_KEY` भरा. Key chat, `.env.example`, source code किंवा GitHub मध्ये paste/commit करू नका. Server:

```powershell
uvicorn app.main:app --reload
```

Browser मध्ये `http://127.0.0.1:8000` उघडा. API चे Swagger UI `http://127.0.0.1:8000/docs` येथे आहे. App सुरू होताना दोन पडताळलेले help-center demo articles database मध्ये येतात, त्यामुळे पहिल्याच वेळी प्रश्न विचारता येतात. `Sync changed articles` प्रत्येक वेळी जास्तीत जास्त निवडलेल्या संख्येने नवीन/बदललेले pages आणते; उरलेले पुढील sync run मध्ये घेता येतात.

## मुख्य API

- `POST /api/ask` — `{ "question": "Can I email imported contacts?" }`
- `POST /api/feedback` — `{ "question": "...", "answer": "...", "task_id": "..." }`
- `POST /api/sync` — `{ "limit": 8 }`; काम background मध्ये चालते.
- `GET /api/sync/status`, `GET /api/tasks`, `GET /api/stats`, `GET /api/health`

सामान्य errors HTTP status आणि स्पष्ट message सह परत येतात. निवडलेल्या provider ची key चुकीची किंवा अनुपलब्ध असल्यास endpoint error दाखवतो; बनावट उत्तर देत नाही.

## चाचण्या

```powershell
python -m unittest discover -s tests -v
```

चाचण्या retrieval/index update, deletion, expert feedback, sitemap URL filtering आणि image alt text तपासतात. त्या live Gemini किंवा Claude API call करत नाहीत.

## जाणीवपूर्वक मर्यादा

- हा **Task 1 चा छोटा MVP** आहे; Task 2 Inbox Agent आणि Task 3 Meeting-to-Scope यात नाहीत.
- Retrieval SQLite FTS5 keyword search आहे; embeddings/vector DB किंवा knowledge graph नाही.
- Image ची alt text/description index होते; screenshot OCR किंवा vision समज नाही.
- Sitemap sync user-triggered आणि प्रत्येक run ला capped आहे. रोजचे scheduler, retry queue, resumable checkpoints आणि production monitoring नाही.
- Seed articles हे public pages वरील संक्षिप्त, स्वतःच्या शब्दांत केलेले सारांश आहेत; live sync ते तपासून पूर्ण article content ने बदलू शकते.
- Human corrections ज्ञानात जोडले जातात; prompt/model सुधारण्याचा measurable eval loop अजून नाही.
- ही local demo आहे; authentication, multi-tenant isolation, rate limits आणि public deployment साठी hardening नाही.

या मर्यादा मुद्दाम स्पष्ट ठेवल्या आहेत. Assessment मध्ये Claude मुख्य model असणे अपेक्षित आहे; Gemini येथे prototype चालवण्यासाठी जोडले आहे. Assessment साठी पुढील टप्पे: sync checkpoints + daily scheduler, image OCR, 20+ answer eval cases, model quality/cost/speed comparison, आणि मग Inbox Agent व Meeting-to-Scope API consumers.
