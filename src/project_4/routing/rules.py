"""A small Persian router. Read the rules in order. The first match wins."""

import re
from decimal import Decimal

from project_4.routing import Decision


def normalize(question: str) -> str:
    # Persian and Arabic keyboards can produce different letters for the same word.
    text = question.translate(str.maketrans("يىك", "ییک"))
    text = text.replace("\u200c", " ")  # Persian half-space
    return " ".join(text.split())


def rule(route: str, reason: str) -> Decision:
    return Decision(route, reason, cost_usd=Decimal(0))


def route_by_rules(question: str) -> Decision:
    text = normalize(question)
    if not text:
        return rule("clarify", "Ask what the user needs.")

    # A request to buy something takes priority over a price or a listing.
    if re.search(
        r"زنگ بزن|تماس بگیر|شماره (تلفن|موبایل|تماس)|شماره فروشنده|"
        r"بخر\b|بفروش\b|خرید را قطعی|معامله کن|چانه بزن|کارشناسی کن|"
        r"صندوق ورودی|(?:ایمیل|جیمیل|نامه).*(?:ارسال کن|بفرست|بخوان)",
        text,
    ):
        return rule("out_of_scope", "This asks for an action the system cannot take.")

    # A seller's price is separate from the market price, even for gold.
    if re.search(r"دیوار|آگهی|قیمت فروشنده", text):
        if "دیوار" not in text or not re.search(
            r"پیدا کن|جستجو کن|جست و جو کن|نشان بده|نشون بده|بگرد|بیار", text
        ):
            return rule("clarify", "Check whether the user wants a Divar search.")
        if not re.search(r"تهران|اصفهان|مشهد|شیراز|تبریز|کرج|رشت|یزد|قم\b", text):
            return rule("clarify", "Ask which city to search.")
        if not re.search(r"طلا|دستبند|انگشتر|گوشی|موبایل|ماشین|خودرو|لپ تاپ", text):
            return rule("clarify", "Ask which item to search for.")
        return rule("divar", "The user asks to find listings for an item in a city.")

    if re.search(r"پیش ?نویس|پیشنهاد بده", text):
        return rule("clarify", "Ask for the missing details before continuing.")

    if re.search(r"اطلاعیه|مقررات|یعنی چه|تعریف|چیست|چه معنایی", text):
        return rule("rag", "Look for a rule or explanation in the documents.")

    has_weight = re.search(r"\d+(?:[٫.]\d+)?\s*گرم", text)
    has_rate = "هر گرم" in text and re.search(r"\d[\d,٬]*\s*(تومان|ریال)", text)
    if has_weight and has_rate:
        return rule(
            "calculate", "The user gives both the weight and the price per gram."
        )
    if re.search(r"ارزش|حساب کن|محاسبه", text):
        return rule("clarify", "Check the weight and price per gram.")

    if re.search(r"قیمت|چنده|(?:نرخ.*(?:امروز|فعلی|الان|بگو|چقدر))", text):
        asset = re.search(
            r"دلار|یورو|درهم|سکه (?:امامی|بهار آزادی)|طلا\S* \d+ عیار", text
        )
        if asset and "ایران" in text:
            return rule("quote", "The user names an instrument and the Iranian market.")
        return rule("clarify", "Ask which asset or gold purity and which market.")

    if re.search(r"طلا|عیار|خلوص|نقره|زیورآلات|اتحادیه|جواهر|سکه|ارز", text):
        return rule("rag", "Look up this trade topic in the documents.")
    return rule("out_of_scope", "No rule recognized a supported topic.")
