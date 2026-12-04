import re


SECTION_ORDER = ("Skills", "Education", "Certifications", "Languages")
CREDENTIAL_SECTIONS = ("Education", "Certifications")
LANGUAGE_LEVEL = re.compile(
    r"^(?P<name>[^:()]+?)\s*(?::\s*|\()(?P<level>native|fluent|bilingual|professional|advanced|intermediate|basic|beginner|[ABC][12])\)?$",
    re.IGNORECASE,
)


def qualification_values(section, text):
    if section in ("Skills", "Languages"):
        for value in text.split("|"):
            value = " ".join(value.split())
            if not value:
                continue
            if section == "Languages" or LANGUAGE_LEVEL.fullmatch(value):
                yield "Languages", value
            else:
                yield "Skills", value
    else:
        text = " · ".join(part.strip() for part in text.split("|") if part.strip())
        if text:
            yield section, text


def qualification_key(section, text):
    match = LANGUAGE_LEVEL.fullmatch(text) if section == "Languages" else None
    return section, (match["name"] if match else text).strip().casefold()


def record_qualification(items, section, text):
    key = qualification_key(section, text)
    current = items.get(key)
    if current is None or (section == "Languages" and LANGUAGE_LEVEL.fullmatch(text) and not LANGUAGE_LEVEL.fullmatch(current)):
        items[key] = text


def compact_qualifications(sections):
    items = {}
    for section in sections:
        for text in section["items"]:
            for label, value in qualification_values(section["section"], text):
                record_qualification(items, label, value)
    grouped = {}
    for (section, _), value in items.items():
        grouped.setdefault(section, []).append(value)
    return grouped


def qualification_sections(items):
    grouped = {}
    for section, text in items:
        lines = grouped.setdefault(section, [])
        if text not in lines:
            lines.append(text)
    return [
        {"section": section, "items": grouped[section]}
        for section in (*SECTION_ORDER, *(label for label in grouped if label not in SECTION_ORDER))
        if section in grouped
    ]
