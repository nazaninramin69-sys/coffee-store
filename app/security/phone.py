import re


_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_IRAN_PHONE_RE = re.compile(r"^\+989\d{9}$")


def normalize_iranian_phone(value: str) -> str:
    """Return Iranian mobile numbers in canonical +989xxxxxxxxx format."""
    if not isinstance(value, str):
        raise ValueError("Phone number must be a string")

    phone = value.translate(_PERSIAN_DIGITS).translate(_ARABIC_DIGITS).strip()
    phone = re.sub(r"[\s().-]", "", phone)

    if phone.startswith("0098"):
        phone = "+" + phone[2:]
    elif phone.startswith("98") and not phone.startswith("+98"):
        phone = "+" + phone
    elif phone.startswith("09") and len(phone) == 11:
        phone = "+98" + phone[1:]
    elif phone.startswith("9") and len(phone) == 10:
        phone = "+98" + phone

    if not _IRAN_PHONE_RE.fullmatch(phone):
        raise ValueError("Enter a valid Iranian mobile number, e.g. 09123456789")
    return phone
