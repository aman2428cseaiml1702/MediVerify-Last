"""Select the exact passage text used in evidence checks."""

import re


def evidence_passage(item):
    text = (item.get("full_abstract") or item.get("clinical_explanation")
            or item.get("evidence_text") or "")
    text = re.sub(r"^\s*Claim:.*?\|\s*Finding:\s*", "", str(text), flags=re.I | re.S)
    excerpts = " ".join(
        entry["sentence"] for entry in item.get("relevant_excerpt", [])
        if entry.get("sentence") and entry["sentence"] in text
    )
    return (excerpts or text).strip()


def ranked_passages(evidence):
    return [
        {"rank": index, "passage": passage[:1800]}
        for index, item in enumerate(evidence, 1)
        if (passage := evidence_passage(item))
    ]
