"""Offline comparison on original examples. No production corpus writes."""

import argparse
import io
import json
import math
import re
from collections import Counter
from statistics import median

from reportlab.pdfgen.canvas import Canvas

from project_4.ingestion.chunk_demo import TEXT, example
from project_4.ingestion.chunks import Page, split_page
from project_4.ingestion.phase2 import (
    ROOT,
    approved_pages,
    blocks,
    digest,
    export,
    search_text,
)

RULES = """ماده ۱ - انبار
شماره بسته را پیش از تحویل در دفتر آبی انبار ثبت کنید.
بند ۱ - تحویل
رسید بسته را به مسئول شیفت تحویل دهید.
ماده ۲ - بایگانی
نسخه کاغذی رسید را در پوشه سبز بایگانی نگه دارید."""
QUESTIONS = [
    ("shop", "دوربین کجا را پوشش دهد؟", "دوربین باید ورودی فروشگاه را پوشش دهد."),
    ("shop", "محل کلید یدکی کجاست؟", "کلید یدکی را در محل امن نگه دارید."),
    ("shop", "در فاکتور چه بنویسیم؟", "وزن و عیار کالا را در فاکتور بنویسید."),
    ("shop", "نسخه دوم چه شود؟", "نسخه دوم را بایگانی کنید."),
    ("rules", "شماره بسته را کجا ثبت کنیم؟", "دفتر آبی انبار ثبت کنید."),
    (
        "rules",
        "رسید بسته را به چه کسی بدهیم؟",
        "رسید بسته را به مسئول شیفت تحویل دهید.",
    ),
    ("rules", "رنگ پوشه بایگانی چیست؟", "پوشه سبز بایگانی نگه دارید."),
    ("stock", "Units for Copper", "Copper | 18"),
    ("stock", "Units for Silver", "Silver | 35"),
]


def sample_pdf():
    buf = io.BytesIO()
    pdf = Canvas(buf, invariant=1)
    pdf.drawString(50, 740, "Table 1 - Stock")
    for x in [50, 180, 310]:
        pdf.line(x, 600, x, 720)
    for y in range(600, 721, 20):
        pdf.line(50, y, 310, y)
    for i, (item, count) in enumerate(
        [
            ("Item", "Units"),
            ("Copper", "18"),
            ("Silver", "35"),
            ("Gold", "20"),
            ("Zinc", "15"),
            ("Iron", "40"),
        ]
    ):
        pdf.drawString(55, 705 - i * 20, item)
        pdf.drawString(185, 705 - i * 20, count)
    pdf.save()
    return buf.getvalue()


def fixtures():
    base = example()[0].model_dump(include=set(Page.model_fields))
    for name, kind, data in [
        ("shop", "markdown", TEXT.encode()),
        ("rules", "text", RULES.encode()),
        ("stock", "pdf", sample_pdf()),
    ]:
        fields = base | {
            "document_id": name,
            "source_type": kind,
            "source_uri": "urn:example:" + name,
            "language": "en" if kind == "pdf" else "fa",
            "source_title": name,
            "document_hash": digest(data),
        }
        yield from blocks(data, Page(**fields))


def terms(text):
    return Counter(re.findall(r"\w+", text.lower()))


def cosine(a, b):
    dot = sum(v * b[t] for t, v in a.items())
    return dot / max(
        1, math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    )


def evaluate(chunks):
    results = []
    for doc, q, evidence in QUESTIONS:
        scored = [(cosine(terms(q), terms(search_text(c))), c) for c in chunks]
        ranked = [c for score, c in sorted(scored, key=lambda p: -p[0]) if score > 0]

        def hit(c, doc=doc, evidence=evidence):
            return c.document_id == doc and evidence in c.text

        rank = next((i for i, c in enumerate(ranked, 1) if hit(c)), None)
        results.append(
            {
                "question": q,
                "document": doc,
                "evidence": evidence,
                "rank": rank,
                "intact": any(hit(c) for c in chunks),
                "top3": [c.chunk_id for c in ranked[:3]],
            }
        )
    sizes = [len(c.text) for c in chunks]
    ranks = [r["rank"] for r in results if r["rank"]]
    return {
        "count": len(chunks),
        "min": min(sizes),
        "median": median(sizes),
        "max": max(sizes),
        "repeated": sum(c.overlap_chars for c in chunks),
        "chars": sum(sizes),
        "lost": sum(not r["intact"] for r in results),
        "recall1": sum(i == 1 for i in ranks) / len(results),
        "recall3": sum(i <= 3 for i in ranks) / len(results),
        "mrr": sum(1 / i for i in ranks) / len(results),
        "cases": results,
    }


def benchmark(chunks, records):
    """Rank by identical lexical scoring. Count a hit only with all required quotes."""
    cases = {}
    for record in records:
        gold = record.get("retrieval_gold")
        if not gold or not gold["evidence"]:
            continue
        query = terms(gold["query"])
        scores = [(cosine(query, terms(search_text(c))), c) for c in chunks]
        ranked = [c for score, c in sorted(scores, key=lambda p: -p[0]) if score > 0]
        ranks = []
        for item in gold["evidence"]:
            pages = {m["page_index"] for m in item["matching_chunks"]}
            rank = next(
                (
                    i
                    for i, c in enumerate(ranked, 1)
                    if c.document_id == item["document_id"]
                    and c.page in pages
                    and item["quote"] in c.text
                ),
                None,
            )
            ranks.append(rank)
        cases[gold["query_id"]] = max(ranks) if all(ranks) else None
    if not cases:
        raise ValueError("No answerable retrieval cases")
    return {
        "complete_at_3": sum(bool(v and v <= 3) for v in cases.values()) / len(cases),
        "ranks": cases,
    }


def compare_approved():
    pages = list(
        approved_pages(
            ROOT / "src/data/reviewed/manifest.json", ROOT / "docs/SOURCE_REGISTER.csv"
        )
    )
    records = [
        json.loads(line)
        for line in (ROOT / "data/benchmark/benchmark_v1.jsonl")
        .read_bytes()
        .splitlines()
    ]
    output = ROOT / "outputs/phase2/approved"
    results = {}
    for method, overlap in [("fixed", 100), ("structure", 0)]:
        chunks = [c for p, t in pages for c in split_page(t, p, method, 1000, overlap)]
        export(chunks, output / f"{method}.jsonl")
        sizes = [len(c.text) for c in chunks]
        results[method] = dict(
            count=len(chunks),
            minimum=min(sizes),
            median=median(sizes),
            maximum=max(sizes),
            repeated=sum(c.overlap_chars for c in chunks),
            **benchmark(chunks, records),
        )
    (output / "comparison.json").write_text(
        json.dumps(results, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--approved", action="store_true")
    if parser.parse_args().approved:
        compare_approved()
        raise SystemExit
    pages = list(fixtures())
    summary = {}
    for method, overlap in [("fixed", 12), ("structure", 0)]:
        chunks = [c for p, t in pages for c in split_page(t, p, method, 80, overlap)]
        export(chunks, ROOT / f"outputs/phase2/demo/{method}.jsonl")
        summary[method] = evaluate(chunks)
        print(method, {k: v for k, v in summary[method].items() if k != "cases"})
    (ROOT / "reports/phase-2-demo.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
