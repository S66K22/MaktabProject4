def translate_fa_number_to_eng(number: str) -> str:
    translation_table = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
    return number.translate(translation_table)
