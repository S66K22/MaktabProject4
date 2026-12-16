import re
from datetime import datetime
from zoneinfo import ZoneInfo

import jdatetime

persian_months = {
    "فروردین": 1,
    "اردیبهشت": 2,
    "خرداد": 3,
    "تیر": 4,
    "مرداد": 5,
    "شهریور": 6,
    "مهر": 7,
    "آبان": 8,
    "آذر": 9,
    "دی": 10,
    "بهمن": 11,
    "اسفند": 12,
}

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def translate_fa_number_to_eng(number: str) -> str:
    translation_table = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
    return number.translate(translation_table)


def convert_jalali_to_gregorian(date_text: str, time_text: str) -> datetime:
    tehran_tz = ZoneInfo("Asia/Tehran")
    weekday, day, month, _ = date_text.split()
    # Get the current Jalali year in Tehran
    year = jdatetime.datetime.now(tz=tehran_tz).year

    # Create a Jalali date
    jalali_date = jdatetime.date(
        year=year,
        month=persian_months[month],
        day=int(day),
    )

    # Convert Jalali date to Gregorian date
    gregorian_date = jalali_date.togregorian()

    # Parse time
    normalized_time_text = translate_fa_number_to_eng(time_text)
    parsed_time = datetime.strptime(normalized_time_text, "%H:%M:%S").time()

    # Create timezone-aware datetime
    timestamp = datetime.combine(
        gregorian_date,
        parsed_time,
        tzinfo=tehran_tz,
    )

    return timestamp


def extract_fineness_karat(text: str):
    match = re.search(r"(\d+)\s*عیار\s*/\s*(\d+)", text)

    if match:
        karat = int(match.group(1))
        fineness = int(match.group(2))
    else:
        karat = None
        fineness = None

    return karat, fineness


def normalize(text):
    return " ".join(text.translate(DIGITS).replace("ي", "ی").replace("ك", "ک").split())
