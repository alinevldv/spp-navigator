"""Plain names for the rule IDs of docs/SPP_REQUIREMENTS.md, and readable source references.

Rule IDs (R-PI-1, R-SC-3, ...) stay in the code, the tests and the requirements, where they trace
each piece of logic to its rule. People using the tool see the plain names; the IDs and EMA
references appear only on the compendium page, for whoever wants to check the source.
"""

import re

RULE_NAMES = {
    "R-G-1": "Who needs a plan",
    "R-G-2": "Plans are sent on request",
    "R-G-3": "Two days to send a plan",
    "R-G-4": "Sharing one plan",
    "R-G-5": "Quality risk management",
    "R-G-6": "Yearly review",
    "R-G-7": "Updating the plan when things change",
    "R-G-8": "Missing information must be justified",
    "R-G-9": "Detail in proportion to risk",
    "R-G-10": "Further information on request",
    "R-PI-1": "Therapeutic indication",
    "R-PI-2": "Market share",
    "R-PI-3": "Patient impact",
    "R-SC-1": "Structural supply chain weaknesses",
    "R-SC-2": "Counted shortage notifications",
    "R-SC-3": "Supply chain risk",
    "R-FC-1": "Final risk classification",
    "R-MM-1": "Management measures by risk level",
    "R-REF-1": "Union list of critical medicines",
}
CRITERIA_NAMES = {
    "SC-C1": "few manufacturing sites",
    "SC-C2": "all sites in one country",
    "SC-C3": "high volume at one site",
    "SC-C4": "open vulnerability",
}
DOCUMENTS = {
    "EMA/160238/2026": "EMA's guidance on Shortage Prevention Plans (EMA/160238/2026)",
    "EMA/122659/2026": "EMA's SPP template (EMA/122659/2026)",
    "EMA/229885/2026": "EMA's Union list of critical medicines (EMA/229885/2026)",
}

# The source documents as numbered in docs/SPP_REQUIREMENTS.md section 1.
SHORT_REFS = {
    "S1": DOCUMENTS["EMA/160238/2026"],
    "S2": DOCUMENTS["EMA/122659/2026"],
    "S3": "EMA's guide for reporting to the European Shortages Monitoring Platform",
    "S4": DOCUMENTS["EMA/229885/2026"],
    "S5": "EMA's report on the SPP pilot",
    "S6": "EMA's good practices for industry on preventing shortages (EMA/760980/2022)",
    "S7": "EMA's guidance on shortage mitigation plans (EMA/183138/2024)",
    "S8": "EMA's shortage mitigation plan template (EMA/549303/2023)",
}

_RULE = re.compile(r"R-(?:G|PI|SC|FC|MM|REF)-\d+")


def rule_name(rule_id: str) -> str:
    """'R-PI-1' -> 'Therapeutic indication'; unknown IDs are returned unchanged."""
    return RULE_NAMES.get(rule_id, rule_id)


def readable_source(source: str) -> str:
    """A source line for people: each rule ID gets its name, each document its title.

    'R-PI-1, EMA/160238/2026 §2.2.1(a)' ->
    'Therapeutic indication (rule R-PI-1), EMA's guidance on Shortage Prevention Plans
    (EMA/160238/2026) section 2.2.1(a)'
    """
    text = _RULE.sub(lambda m: f"{rule_name(m.group(0))} (rule {m.group(0)})", source)
    for ref, title in DOCUMENTS.items():
        text = text.replace(ref, title)
    text = re.sub(r"\bS([1-8])\b", lambda m: SHORT_REFS["S" + m.group(1)], text)
    text = re.sub(
        r"\bSC-C(\d)\b", lambda m: f"criterion SC-C{m.group(1)} ({CRITERIA_NAMES['SC-C' + m.group(1)]})", text
    )
    text = re.sub(r"(?i)open question (Q\d+)", r"open point \1 in our requirements", text)
    text = text.replace("SPP_REQUIREMENTS.md §11, ", "").replace(
        "SPP_REQUIREMENTS.md §11", "our requirements"
    )
    # Internal planning references mean "this tool's own feature", which is what readers need to know.
    text = re.sub(
        r"Company tool \(PLAN\.md steps? [\d, ]+\)", "A company tool in SPP Navigator, not an EMA rule", text
    )
    text = re.sub(r"\s*\(?PLAN\.md step \d+\)?", "", text)
    return text.replace(" §", " section ").replace("§", "section ")
