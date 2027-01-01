"""Every number Claude writes must come from the run.

Claude drafts the engineering tickets (from each packet) and the VP commentary (from the VP
note). This checker pulls every figure out of a draft ($60,555, $60.6K, 28.9%, 7) and looks
for it in the file the draft was written from. A figure written rounded matches when a number
in the source rounds to it at the same precision. Dates, ticket IDs (KS-1467), incident IDs
(INC-01) and years are skipped. Any figure with no match fails the draft.
"""
import re

SKIP_PATTERNS = [
    r"\b\d{4}-\d{2}-\d{2}\b",                                              # 2026-12-14
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}(?:\s*(?:to|-)\s*\d{1,2})?\b",  # Dec 14, Dec 17-23
    r"\b[A-Z]{2,4}-\d+\b",                                                 # KS-1467, INC-01
    r"\b(?:19|20)\d{2}\b",                                                 # 2026
    r"\b[A-Z]{2}-[A-Z]+\b",                                                # model tiers such as BR-LARGE
]
FIGURE = re.compile(r"(?P<dollar>\$)?(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>%|[KMB]\b|x\b)?")


def figures_in(text):
    """[(shown text, number, unit, decimals)] for every figure in a piece of text."""
    clean = text
    for pat in SKIP_PATTERNS:
        clean = re.sub(pat, " ", clean)
    out = []
    for f in FIGURE.finditer(clean):
        num = f.group("num").rstrip(",.")
        if not num:
            continue
        decimals = len(num.split(".")[1]) if "." in num else 0
        out.append((f.group(0).strip(), float(num.replace(",", "")), f.group("unit") or "", decimals))
    return out


def source_numbers(text):
    """(amounts, percents) in a source file: plain numbers at full size, percents as shown."""
    amounts, percents = set(), set()
    for _shown, num, unit, _dec in figures_in(text):
        if unit == "%":
            percents.add(num)
        else:
            amounts.add(num * {"K": 1e3, "M": 1e6, "B": 1e9}.get(unit, 1))
    return amounts, percents


def matches(fig, amounts, percents):
    _shown, num, unit, decimals = fig
    if unit == "%":
        return any(round(p, decimals) == num for p in percents)
    scale = {"K": 1e3, "M": 1e6, "B": 1e9}.get(unit, 1)
    return any(round(a / scale, decimals) == num for a in amounts)


def unmatched_figures(draft, source_text):
    """Figures in the draft that aren't in the source text."""
    amounts, percents = source_numbers(source_text)
    return [f[0] for f in figures_in(draft) if not matches(f, amounts, percents)]
