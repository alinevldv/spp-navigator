"""Roles: who may change what (PLAN.md step 52). Application layer, pure.

Company policy, not an EMA rule; it follows the owner's choices in
docs/PROPOSAL_ROLES_CRISIS_NOTIFICATIONS.md (R-RO-1 to R-RO-9):
- each area role (Regulatory Affairs, Commercial Excellence, Supply Chain, Quality Assurance) changes
  only its own tables (config roles.areas) and signs off its own section (config signoffs) (R-RO-2, R-RO-3);
- the Reviewer decides cases EMA's rules leave open (R-RO-5);
- the SPP coordinator (the i-SPOC) logs authority requests and records plans as sent (R-RO-6);
- the Administrator manages people, datasets and the Union list, and changes no company data (R-RO-7);
- Senior management acknowledges the yearly oversight summary (R-RO-9);
- a Viewer only looks;
- four eyes: nobody signs off a section when they alone changed its data since the last sign-off (R-RO-4).
A person may hold several roles; any one that allows an action is enough.
"""

AREA = ("Regulatory Affairs", "Commercial Excellence", "Supply Chain", "Quality Assurance")
ROLES = (*AREA, "Reviewer", "SPP coordinator", "Senior management", "Administrator", "Viewer")
ROLE_TEXT = {
    "Regulatory Affairs": "changes product data and signs off Product details",
    "Commercial Excellence": "changes market and customer data and signs off Market share",
    "Supply Chain": "changes supply chain data and signs off the Supply chain map",
    "Quality Assurance": "changes measures, procedures and supplier documents and signs off Management measures",
    "Reviewer": "decides the cases EMA's rules leave open",
    "SPP coordinator": "logs authority requests and records plans and notifications as sent (the i-SPOC)",
    "Senior management": "sees everything and acknowledges the yearly oversight summary",
    "Administrator": "manages people, datasets and the Union list; changes no company data",
    "Viewer": "sees everything, changes nothing",
}

# Fictional people for the demo sign-in; real use would take people and roles from company sign-in.
DEMO_PEOPLE = [
    ("R. Weber", "r.weber@company.example", ["Regulatory Affairs"]),
    ("C. Moreau", "c.moreau@company.example", ["Commercial Excellence"]),
    ("S. Novak", "s.novak@company.example", ["Supply Chain"]),
    ("Q. Lindqvist", "q.lindqvist@company.example", ["Quality Assurance", "Reviewer"]),
    ("P. Costa", "p.costa@company.example", ["SPP coordinator"]),
    ("M. Berg", "m.berg@company.example", ["Senior management"]),
    ("A. Hoffmann", "a.hoffmann@company.example", ["Administrator"]),
    ("V. Silva", "v.silva@company.example", ["Viewer"]),
]
TEST_ROLES = [r for r in ROLES if r != "Viewer"]  # "I'm here to test": every role, to try everything


def who_edits(table: str, cfg: dict) -> list[str]:
    """The roles that may change a table."""
    return [role for role, tables in cfg["roles"]["areas"].items() if table in tables]


def allowed(roles: list[str], action: str, cfg: dict) -> tuple[bool, str]:
    """(allowed, plain reason if not). Actions: 'edit:<table>', 'signoff:<section>', 'decide_review',
    'requests', 'admin', 'oversight', 'work' (anything else that changes something)."""
    held = set(roles)
    if action.startswith("edit:"):
        table = action[5:]
        editors = who_edits(table, cfg)
        if held & set(editors):
            return True, ""
        return False, f"Only {_names(editors) or 'nobody'} can change {table.replace('_', ' ')}."
    if action.startswith("signoff:"):
        section = action[8:]
        owner = next((s["owner_role"] for s in cfg.get("signoffs", []) if s["section"] == section), None)
        if owner in held:
            return True, ""
        return False, f"Only {owner or 'its owner'} can sign off {section}."
    needed = {
        "decide_review": "Reviewer",
        "requests": "SPP coordinator",
        "admin": "Administrator",
        "oversight": "Senior management",
    }
    if action in needed:
        return (True, "") if needed[action] in held else (False, f"Only the {needed[action]} can do this.")
    if action == "work":
        return (
            (True, "")
            if held - {"Viewer"}
            else (False, "A Viewer can look at everything but change nothing.")
        )
    return False, f"Unknown action {action}."


def four_eyes_problem(signer: str, editors: set[str]) -> str | None:
    """R-RO-4: refuse when the signer is the only person who changed the section's data."""
    if editors == {signer}:
        return f"Four eyes: {signer} made every change to this section since the last sign-off, so someone else must sign it off."
    return None


def _names(roles: list[str]) -> str:
    return " or ".join(roles)
