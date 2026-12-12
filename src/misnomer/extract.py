import re


def extract_quoted_codes(description: str) -> list[str]:
    quote_pattern = re.compile(r'(["\'])(.*?)\1')
    results: list[str] = []

    for line in description.splitlines():
        if line.lstrip().startswith(('"', "'")):
            results.extend(match.group(2) for match in quote_pattern.finditer(line))

    return results


def extract_bullet_codes(description: str) -> list[str]:
    """Extract candidate codes from bullet lines using structural separators."""
    sep = r"(?::[^\S\n]+\S|(?<![<>!=])=(?!=)[^\S\n]*\S|[^\S\n][\u2013-][^\S\n]+\S)"
    bullet_pattern = re.compile(
        rf"^[^\S\n]*[\u2022\u00b7][^\S\n]*"
        rf"(\S(?:(?!{sep})[^\n])*?\S|\S)"
        rf"(?:[^\S\n]*{sep}.*|[^\S\n]*)$",
        re.MULTILINE,
    )
    return [
        code
        for code in bullet_pattern.findall(description)
        if not code.endswith(":") and not re.match(r"if\s", code, re.IGNORECASE)
    ]


def extract_colon_codes(description: str) -> list[str]:
    """Extract single-token codes from unbulleted 'code: meaning' lines."""
    pattern = re.compile(
        r'^[^\S\n]*([^\s\u2022\u00b7\u0095"\':]+):[^\S\n]+\S',
        re.MULTILINE,
    )
    codes = pattern.findall(description)
    return codes if len(codes) >= 2 else []


def extract_list_codes(description: str) -> list[str]:
    """Extract codes from standalone slash-separated list lines."""
    codes: list[str] = []
    for raw_line in description.splitlines():
        line = raw_line.strip()
        if not line or "/" not in line or "//" in line:
            continue
        if line[0] in "•·\"'" or re.search(r"[.,:;?!()=]", line):
            continue
        parts = [part.strip() for part in line.split("/")]
        if len(parts) >= 2 and all(parts):
            codes.extend(parts)
    return codes


def extract_codes(description: str) -> list[str]:
    combined = (
        extract_quoted_codes(description)
        + extract_bullet_codes(description)
        + extract_colon_codes(description)
        + extract_list_codes(description)
    )
    return list(dict.fromkeys(combined))
