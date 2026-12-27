"""Hide what a screener does not need. The language model never sees a name, contact, city, college, age, gender or marital status."""
import re

SCHOOL = "University|College|Institute|Polytechnic|Vidyalaya"
WORD = r"[A-Z][\w&.'-]*"
PLACE = rf"(?:(?:of|for|and)(?: {WORD})+)"
RULES = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]"),
    (r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", "[link]"),
    (r"(?im)^.*\b(?:date of birth|dob|age|gender|sex|marital status|nationality|religion|(?:father|mother)'?s name)\b *:.*\n?", ""),
    (rf"\b(?:{WORD} )*(?:{SCHOOL})\b(?: {PLACE})?(?: {WORD})?", "[college]"),
    (r"\b(?:IIT|NIT|IIIT|BITS)\b(?:[ ,-]+[A-Z][a-z]+)?", "[college]"),
    (r"\b[Hh]e\b|\b[Ss]he\b", "they"), (r"\b[Hh](?:is|er)\b", "their"), (r"\b(?:Mr|Mrs|Ms|Miss)\b\.? ", ""),
]


def phone(m: re.Match) -> str:
    dates = re.search(r"\b(19|20)\d\d(-\d\d)?\D+(19|20)\d\d\b", m[0])   # 2021 - 2023 or 2021-04 - 2023-06
    return m[0] if dates or len(re.sub(r"\D", "", m[0])) < 10 else "[phone]"


def redact(text: str, name: str = "") -> str:
    """`name` comes from the application form. Job dates are kept, because experience is counted from them."""
    for pattern, to in RULES[:1]:
        text = re.sub(pattern, to, text)
    for part in sorted({name, *name.split()}, key=len, reverse=True):
        if len(part) > 1:
            text = re.sub(rf"(?i)\b{re.escape(part)}\b", "[hidden]", text)
    text = re.sub(r"\+?\d[\d ()-]{8,}\d", phone, text)
    head, rest = text.split("\n")[:4], text.split("\n")[4:]
    head = [re.sub(rf"\| *{WORD}(?: {WORD})?(?:, *{WORD})? *$", "| [city]", x) for x in head]
    text = "\n".join(head + rest)
    for pattern, to in RULES[1:]:
        text = re.sub(pattern, to, text)
    return text
