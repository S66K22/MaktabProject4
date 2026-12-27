# ESTJT retrieval benchmark — 20 queries

Place retrieval_questions.json under benchmarks/ in your project.

## Scope and trust

Built from 64 supplied chunks, representing 33 image Documents in 31 notices. All 22 supporting quotes were checked as exact substrings of the supplied chunk text, and their gold chunks satisfy their query filters. Source images were not inspected: image_verified remains false. These are development labels, not a held-out test set or a claim that every possible relevant passage has been exhaustively labeled.

Questions and reference answers refer to the supplied historical notices, not current legal requirements. No live web evidence was added.

## Query list

| ID | Category | Query |
|---|---|---|
| Q001 | direct | طبق اطلاعیه ۴۶ برای تحویل گرفتن نمونه طلای آزمایش‌شده چه مدارکی باید همراه داشت؟ |
| Q002 | direct | طبق اطلاعیه ۴۰، حداکثر سهم سیاه‌قلم از وزن کل مصنوع چقدر است؟ |
| Q003 | direct | در اطلاعیه ۳۳، چه شکلی برای پلاک‌های تولیدی پارسیان ممنوع شده است؟ |
| Q004 | direct | طبق اطلاعیه ۵ سال ۱۴۰۳، تصویر کارت ملی خریدار حداقل چند سال باید بایگانی شود؟ |
| Q005 | paraphrase | برای پس گرفتن طلایی که قبلاً برای سنجش خلوص برداشته‌اند، چه چیزهایی با خودم به اتحادیه ببرم؟ |
| Q006 | paraphrase | برای مقاوم کردن ویترین مغازه در برابر تیراندازی، از چه نوع شرکتی باید شیشه تهیه کنم؟ |
| Q007 | paraphrase | اگر از یک آزمایشگاه دوباره نمونه با خلوص نادرست پیدا شود، چه اتفاقی برای اجازه فعالیتش می‌افتد؟ |
| Q008 | paraphrase | طبق اطلاعیه ۱۱، اگر سازنده و عمده‌فروش نتوانند اختلاف تجاری‌شان را دوستانه حل کنند، به کجا مراجعه کنند؟ |
| Q009 | similar_text | انتقال کارگاه ساخت زیورآلات از ساختمان مسکونی به ملک تجاری برای جلوگیری از مشکل تمدید شناسه تولید |
| Q010 | similar_text | درج نرخ طلا، بازه دستمزد ساخت، سود و مالیات روی تابلو قابل مشاهده مشتری |
| Q011 | similar_text | ممنوعیت نگهداری و نمایش شمش وارداتی طلا یا نقره با وزن کمتر از هزار گرم |
| Q012 | multi_evidence | طبق اطلاعیه ۳۸، حداقل عیار مجاز طلای آبشده و عیار استاندارد مصنوعات طلا هر کدام چند است؟ |
| Q013 | multi_evidence | طبق اطلاعیه ۴۹، کدام اجزای فروش مشمول مالیات ۹ درصد هستند و دریافت مالیات از اصل طلا چه پیامدی دارد؟ |
| Q014 | multi_evidence | در اطلاعیه ۱۰، واحد دارای پروانه فروش چه محدودیتی برای مونتاژ طلا دارد و اگر به خدمات ساخت نیاز داشته باشد از چه مسیری باید اقدام کند؟ |
| Q015 | filtered | برای تحویل گرفتن نمونه طلای آزمایش‌شده چه مدارکی لازم است؟ |
| Q016 | filtered | در صفحه دوم اطلاعیه ۱۰، ساخت مصنوعات ترکیبی طلا و نقره چه حکمی دارد؟ |
| Q017 | filtered | در اطلاعیه‌های منتشرشده در سال میلادی ۲۰۲۴، مدت بایگانی تصویر کارت ملی خریدار چقدر ذکر شده است؟ |
| Q018 | filtered | در اطلاعیه‌های منتشرشده در سال میلادی ۲۰۲۶، کدام واژه باید از تابلو و شیشه واحد صنفی حذف شود؟ |
| Q019 | filter_excluded | برای تحویل گرفتن نمونه طلای آزمایش‌شده چه مدارکی لازم است؟ |
| Q020 | unanswerable | طبق اطلاعیه ۴۶، هزینه دقیق تحویل گرفتن نمونه طلای آزمایش‌شده چند ریال است؟ |

## How to score

- Each query has evidence groups. A group is found if any of its matching_chunks is retrieved. Compare local_path + page_index + start_index; document_id alone is insufficient.
- All positive entries use evidence_requirement=all. For single-group questions, use evidence Hit@k and reciprocal rank. For multi-group questions, use coverage and complete-evidence success. Q009 has two quotes in the same chunk; that chunk satisfies both groups.
- matching_chunks were generated from exact quote matches within the named notice. If a different passage fully supports the same answer, adjudicate and add it before treating its retrieval as wrong. Exact quotations are anchors, not a universal semantic relevance detector.
- Q015 and Q019 form a positive/negative filter pair; Q005 is their unfiltered control. Their identical query text deliberately isolates the effect of metadata filtering.
- Score filter violations on every returned result. The filters are portable benchmark specifications, not ready-to-pass Qdrant Filter objects. For default LangChain payloads, document_id becomes metadata.document_id, and similarly for page_index and published_at.
- Convert publication ranges into Qdrant datetime-range conditions, with explicit datetime parsing. These are Gregorian UTC ranges for website publication dates, not dates printed inside scans.
- Q019 and Q020 have no evidence in their allowed notice subsets. Do not mix them into answerable retrieval metrics. Top-k results are permitted if they satisfy filters; correct abstention requires a separately designed rejection/answering stage.
- Track latency, actual API usage, model identifier and settings. Do not compare raw scores across providers.
- Keep chunks fixed while comparing embedding models. Use the same candidate set when comparing rerankers independently.

## Validation performed

- Exactly 20 unique query IDs.
- 22 nonempty evidence groups, each found verbatim in its referenced source chunks.
- Every evidence group has at least one gold chunk eligible under its filters.
- Unanswerable entries have empty evidence and explicit constrained scopes.

## Remaining review

Check supporting passages against original images, especially numerals. Review alternative relevant passages for completeness. The 20-item set is a diagnostic pilot; small score differences are inconclusive. Build a separate held-out set before claiming one provider is generally better.
