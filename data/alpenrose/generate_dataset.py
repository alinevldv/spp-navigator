"""Generate the Alpenrose Pharma synthetic test dataset for SPP Navigator.

Everything here is fictional. Company, site, supplier, customer and person names are
invented; any resemblance to real organisations is coincidental. Active substances,
ATC codes and regulators are real so the tool can be tested against EMA's rules.

Run:  python generate_dataset.py --union-list path/to/union-list-critical-medicines-en.xlsx
Writes CSVs next to this script, an answer key (expected_results.csv) and a workbook
alpenrose_dataset.xlsx. Deterministic (fixed seed).
"""
import argparse, csv, json, random, datetime as dt
from pathlib import Path

AS_OF = dt.date(2026, 11, 19)
random.seed(42)
OUT = Path(__file__).parent

EU27 = ["DE", "FR", "IT", "ES", "PL", "NL", "BE", "SE", "AT", "CZ", "PT", "DK", "IE", "MT"]  # EU markets tracked
EEA_NON_EU = ["NO"]
NON_EEA = ["CH"]
COUNTRIES = EU27 + EEA_NON_EU + NON_EEA
# relative market size weights (share of a typical EU market volume)
WEIGHT = {"DE": 20, "FR": 16, "IT": 14, "ES": 11, "PL": 9, "NL": 5, "BE": 4, "SE": 3.5, "AT": 3,
          "CZ": 2.5, "PT": 2.5, "DK": 2, "IE": 1.5, "MT": 0.3, "NO": 1.6, "CH": 2.4}
NCA = {"DE": "BfArM", "FR": "ANSM", "IT": "AIFA", "ES": "AEMPS", "PL": "URPL", "NL": "CBG-MEB",
       "BE": "FAMHP", "SE": "Läkemedelsverket", "AT": "BASG", "CZ": "SÚKL", "PT": "INFARMED",
       "DK": "DKMA", "IE": "HPRA", "MT": "Malta Medicines Authority", "NO": "NOMA",
       "CH": "Swissmedic", "EU": "EMA"}
MONTHS = [f"{y}-{m:02d}" for y, m in
          [(2025, 9), (2025, 10), (2025, 11), (2025, 12)] + [(2026, m) for m in range(1, 11)]]

# ---------------------------------------------------------------- legal entities
ENTITIES = [
    ("E01", "Alpenrose Pharma AG", "headquarters", "CH", "Baarerstrasse 101, 6300 Zug, Switzerland"),
    ("E02", "Alpenrose Pharma Europe B.V.", "EU MAH", "NL", "Keizersgracht 400, 1016 GB Amsterdam, Netherlands"),
    ("E03", "Alpenrose Pharma Deutschland GmbH", "affiliate", "DE", "Mainzer Landstrasse 50, 60325 Frankfurt, Germany"),
    ("E04", "Alpenrose Pharma France SAS", "affiliate", "FR", "12 rue de la Paix, 69002 Lyon, France"),
    ("E05", "Alpenrose Pharma Italia S.r.l.", "affiliate", "IT", "Via Torino 20, 20123 Milano, Italy"),
    ("E06", "Alpenrose Pharma Iberia S.L.", "affiliate", "ES", "Calle Mayor 8, 28013 Madrid, Spain"),
    ("E07", "Alpenrose Pharma Polska Sp. z o.o.", "affiliate", "PL", "ul. Prosta 70, 00-838 Warszawa, Poland"),
    ("E08", "Alpenrose Pharma Nordic AB", "affiliate (SE, DK, NO)", "SE", "Kungsgatan 30, 111 35 Stockholm, Sweden"),
    ("E09", "Alpenrose Pharma Benelux B.V.", "affiliate (NL, BE)", "NL", "Stationsplein 5, 3511 ED Utrecht, Netherlands"),
    ("E10", "Alpenrose Pharma CEE s.r.o.", "affiliate (CZ, AT)", "CZ", "Vinohradská 10, 120 00 Praha, Czechia"),
    ("E11", "Alpenrose Pharma Ireland Ltd", "affiliate (IE, MT)", "IE", "1 Grand Canal Square, Dublin 2, Ireland"),
    ("E12", "Alpenrose Pharma Portugal Lda", "affiliate", "PT", "Avenida da Liberdade 100, 1250-146 Lisboa, Portugal"),
]
ISPOC = ("Dr. Lena Brunner", "supply.spoc@alpenrose-pharma.example", "+31 20 555 0140")

# ---------------------------------------------------------------- sites
# id, name, city, country, role, owner, gmp_status
SITES = [
    ("S01", "Alpenrose Oral Solids Brno s.r.o.", "Brno", "CZ", "own plant: oral solids, packaging, batch release", "own", "GMP certificate valid"),
    ("S02", "Alpenrose Sterile Operations Ltd", "Cork", "IE", "own plant: sterile injectables, batch release", "own", "GMP certificate valid"),
    ("S03", "Alpenrose Manufacturing AG", "Visp", "CH", "own plant: sterile and oral (non-EU, MRA country)", "own", "Swissmedic GMP valid"),
    ("S04", "Alpenrose Packaging & Release B.V.", "Venlo", "NL", "own site: importation, secondary packaging, EU batch release", "own", "GMP certificate valid"),
    ("S05", "Lombardia Steriles S.r.l.", "Bergamo", "IT", "CMO: sterile powders and liquids", "CMO", "GMP certificate valid"),
    ("S06", "Iberia Pharma Contract S.L.", "Zaragoza", "ES", "CMO: oral solids, sterile, inhalation", "CMO", "GMP certificate valid"),
    ("S07", "Hanseatic Fill & Finish GmbH", "Lübeck", "DE", "CMO: sterile fill and finish", "CMO", "GMP certificate valid"),
    ("S08", "Elbe Biologics GmbH", "Dresden", "DE", "CMO: biologic drug substance and fill", "CMO", "GMP certificate valid"),
    ("S09", "Lusitania Generics Manufacturing Lda", "Coimbra", "PT", "CMO: oral solids", "CMO", "GMP certificate valid"),
    ("S10", "Tatra Tablets a.s.", "Žilina", "SK", "CMO: oral solids", "CMO", "GMP certificate valid"),
    ("S11", "Shandong Huaxin Bioactive Co., Ltd.", "Zibo", "CN", "API supplier: beta-lactams", "supplier", "EU GMP inspected 2023; non-compliance report 2024 (closed 2025)"),
    ("S12", "Zhejiang Qiantang Pharmaceutical Co., Ltd.", "Hangzhou", "CN", "API supplier: antibiotics, clavulanate", "supplier", "EU GMP inspected 2024"),
    ("S13", "Hyderabad Synthon Labs Pvt. Ltd.", "Hyderabad", "IN", "API supplier", "supplier", "EU GMP inspected 2025"),
    ("S14", "Andhra Fine Chemicals Ltd.", "Visakhapatnam", "IN", "API supplier", "supplier", "EU GMP inspected 2024"),
    ("S15", "Tarragona Química Fina S.A.", "Tarragona", "ES", "API supplier", "supplier", "GMP certificate valid"),
    ("S16", "Rhône Synthèse SAS", "Lyon", "FR", "API supplier: injectables APIs, opiates", "supplier", "GMP certificate valid"),
    ("S17", "Pacific Bioprocess Inc.", "Raleigh, NC", "US", "drug substance supplier: recombinant insulin", "supplier", "FDA inspected; EU MRA"),
    ("S18", "Jiangsu Huaneng Heparin Biochem Co., Ltd.", "Nantong", "CN", "API supplier: heparin", "supplier", "EU GMP inspected 2023"),
    ("S19", "Hebei Changxin Biochemical Co., Ltd.", "Shijiazhuang", "CN", "API supplier: heparin", "supplier", "EU GMP inspected 2024"),
    ("S20", "Kärnten Feinchemie GmbH", "Villach", "AT", "API supplier", "supplier", "GMP certificate valid"),
    ("S21", "Gujarat Medichem Ltd.", "Ahmedabad", "IN", "API supplier", "supplier", "EU GMP inspected 2025"),
    ("S22", "Danube Active Ingredients Kft.", "Budapest", "HU", "API supplier", "supplier", "GMP certificate valid"),
    ("S23", "Vetro Alpino S.p.A.", "Brescia", "IT", "key input supplier: type I glass vials", "supplier", "ISO 15378"),
    ("S24", "Elastomer Technik Nord GmbH", "Hamburg", "DE", "key input supplier: rubber stoppers", "supplier", "ISO 15378"),
    ("S25", "Nordic Propellant Gases AB", "Gothenburg", "SE", "key input supplier: HFA-134a propellant", "supplier", "ISO 9001"),
    ("S26", "Alpine Coatings GmbH", "Innsbruck", "AT", "key input supplier: film coating", "supplier", "ISO 9001"),
    ("S27", "Baltic Excipients UAB", "Kaunas", "LT", "key input supplier: film coating (second source)", "supplier", "ISO 9001"),
    ("S28", "Capsulae Iberica S.A.", "Valencia", "ES", "key input supplier: hard gelatin capsule shells", "supplier", "ISO 15378"),
    ("S29", "Rhein Analytical Services GmbH", "Mannheim", "DE", "contract lab: batch control testing", "CMO", "GMP certificate valid"),
    ("S30", "Danube Pharma Logistics GmbH", "Vienna", "AT", "3PL: central EU distribution warehouse", "3PL", "GDP certificate valid"),
    ("S31", "Sichuan Minjiang Antibiotics Co., Ltd.", "Chengdu", "CN", "API supplier: glycopeptides", "supplier", "EU GMP inspected 2022"),
    ("S32", "Heidelberg Inhalation Components GmbH", "Heidelberg", "DE", "key input supplier: metering valves and canisters", "supplier", "ISO 15378"),
]
# Planted trap: other systems use different names for the same sites
SITE_ALIASES = [
    ("S05", "LSB Bergamo", "quality system (QMS)"),
    ("S05", "Lombardia Steriles - Plant 2", "ERP vendor master"),
    ("S02", "ASO Cork", "quality system (QMS)"),
    ("S11", "Huaxin Zibo API", "procurement"),
    ("S13", "HSL Hyderabad Unit III", "procurement"),
    ("S07", "HFF Luebeck", "ERP vendor master"),
    ("S30", "AT01", "ERP plant code"),  # step 47: the ERP stock report names the warehouse by plant code
]

# ---------------------------------------------------------------- portfolio
# group: id, inn, atc, form, routes, kind, scenario
GROUPS = {
 "G01": dict(inn="Amoxicillin", atc="J01CA04", form="Hard capsule", routes=["oral use"], kind="oral",
             scenario="Union list; one API supplier in China; one plant; 7 counted notifications (incl. one event notified to 4 NCAs) -> HIGH"),
 "G02": dict(inn="Amoxicillin, clavulanic acid", atc="J01CR02", form="Film-coated tablet", routes=["oral use"], kind="oral",
             scenario="Union list; fully diversified (3 sites per API and FP); 2 notifications -> supply MEDIUM (alternative a); final HIGH"),
 "G03": dict(inn="Esomeprazole", atc="A02BC05", form="Gastro-resistant tablet", routes=["oral use"], kind="oral",
             scenario="Same ATC as G04 but oral route is NOT on the Union list; diversified; no shortages -> LOW"),
 "G04": dict(inn="Esomeprazole", atc="A02BC05", form="Powder for solution for injection/infusion", routes=["intravenous use"], kind="sterile",
             scenario="IV route IS on the Union list; single sterile CMO; 4 notifications -> MEDIUM; M-02 left without description (completeness trap)"),
 "G05": dict(inn="Metoclopramide", atc="A03FA01", form="Solution for injection", routes=["intravenous use", "intramuscular use"], kind="sterile",
             scenario="EU share above 50%; single plant; exactly 5 notifications -> supply MEDIUM; final HIGH"),
 "G06": dict(inn="Insulin human", atc="A10AB01", form="Solution for injection", routes=["subcutaneous use", "intravenous use"], kind="sterile",
             scenario="Centralised MA; one US drug-substance site with 9-month restart time (open vulnerability); no shortages -> MEDIUM"),
 "G07": dict(inn="Bevacizumab", atc="L01FG01", form="Concentrate for solution for infusion", routes=["intravenous use"], kind="biologic",
             scenario="Biosimilar, not on Union list but on a national critical list -> impact MEDIUM; CMO will not disclose media supplier (data gap)"),
 "G08": dict(inn="Rosuvastatin", atc="C10AA07", form="Film-coated tablet", routes=["oral use"], kind="oral",
             scenario="EU share exactly 50.0%; diversified; one MITIGATED single-source coating -> supply MEDIUM (alternative b)"),
 "G09": dict(inn="Salbutamol", atc="R03AC02", form="Pressurised inhalation, suspension", routes=["inhalation use"], kind="inhalation",
             scenario="Restricted-distribution trap: 31% share in each market (~27% EU-wide); 2 controlled-distribution months drag the raw figure to ~23%. Excluding them (correct) gives share MEDIUM and final HIGH; including them gives MEDIUM final"),
 "G10": dict(inn="Levothyroxine sodium", atc="H03AA01", form="Tablet", routes=["oral use"], kind="oral",
             scenario="Tiny EU share but 70% in Malta -> share MEDIUM; diversified; no shortages"),
 "G11": dict(inn="Ibuprofen", atc="M01AE01", form="Film-coated tablet", routes=["oral use"], kind="oral",
             scenario="Prescription-only in DE and AT only (in scope); diversified with 6 notifications -> undefined by EMA -> MEDIUM + needs_review"),
 "G12": dict(inn="Vancomycin", atc="J01XA01", form="Powder for concentrate for solution for infusion", routes=["intravenous use"], kind="sterile",
             scenario="Two API sites both in China; single-source glass vials (open); 8 notifications -> HIGH"),
 "G13": dict(inn="Ceftriaxone", atc="J01DD04", form="Powder for solution for injection", routes=["intravenous use", "intramuscular use"], kind="sterile",
             scenario="Two strengths in one group; 3rd FP site only SUBMITTED for approval -> it counts, so the chain is diversified -> supply LOW; final MEDIUM. Ignoring the submitted site wrongly gives supply MEDIUM and final HIGH"),
 "G14": dict(inn="Morphine", atc="N02AA01", form="Solution for injection", routes=["intravenous use", "subcutaneous use"], kind="sterile",
             scenario="90% of volume at one site; non-active backup site needs 270 days to activate -> MEDIUM"),
 "G15": dict(inn="Paracetamol", atc="N02BE01", form="Solution for infusion", routes=["intravenous use"], kind="sterile",
             scenario="On a (fictional) public-health-emergency critical list: crisis fields required; minimum stock level missing (completeness trap)"),
 "G16": dict(inn="Heparin", atc="B01AB01", form="Solution for injection", routes=["intravenous use", "subcutaneous use"], kind="sterile",
             scenario="Both API sites in China; 51% share in Ireland only -> share MEDIUM"),
 "G17": dict(inn="Cetirizine", atc="R06AE07", form="Film-coated tablet", routes=["oral use"], kind="oral",
             scenario="Non-prescription in every market -> OUT OF SCOPE"),
 "G18": dict(inn="Mefenamic acid", atc="M01AG01", form="Film-coated tablet", routes=["oral use"], kind="oral",
             scenario="Authorised only in Switzerland -> OUT OF SCOPE (no EU/EEA market)"),
 "G19": dict(inn="Norepinephrine", atc="C01CA03", form="Concentrate for solution for infusion", routes=["intravenous use"], kind="sterile",
             scenario="Made only in the Swiss plant, imported and released in NL -> structural; no shortages; final HIGH"),
 "G20": dict(inn="Lisinopril", atc="C09AA03", form="Tablet", routes=["oral use"], kind="oral",
             scenario="Plain LOW/LOW product: yes/no answers only (TC-20)"),
 "G21": dict(inn="Amlodipine", atc="C08CA01", form="Tablet", routes=["oral use"], kind="oral",
             scenario="Plain LOW/LOW product; ERP code mismatch trap"),
}

# products: id, group, trade name, strength, procedure, ma numbers, member states involved, rx map
ALL_EU = EU27 + ["NO"]
def rx(countries, status="Rx"): return {c: status for c in countries}
PRODUCTS = [
 ("P01", "G01", "Amoxalpin 500 mg hard capsules", "500 mg", "DCP", "NL/H/5101/001/DC", ["NL", "DE", "FR", "IT", "ES", "PT", "BE", "CZ", "AT", "PL"], rx(["NL", "DE", "FR", "IT", "ES", "PT", "BE", "CZ", "AT", "PL"]) | {"CH": "Rx"}),
 ("P02", "G02", "Amoxiclav Alpenrose 875 mg/125 mg film-coated tablets", "875 mg/125 mg", "DCP", "NL/H/5102/001/DC", ["NL", "DE", "FR", "IT", "ES", "BE", "AT", "CZ", "PL", "PT"], rx(["NL", "DE", "FR", "IT", "ES", "BE", "AT", "CZ", "PL", "PT"])),
 ("P03", "G03", "Esomeprazol Alpenrose 40 mg gastro-resistant tablets", "40 mg", "MRP", "NL/H/5103/002/MR", ["NL", "DE", "CZ", "PL", "AT", "SE", "DK"], rx(["NL", "DE", "CZ", "PL", "AT", "SE", "DK"])),
 ("P04", "G04", "Esomeprazol Alpenrose 40 mg powder for solution for injection/infusion", "40 mg", "DCP", "NL/H/5104/001/DC", ["NL", "IT", "AT", "PL", "CZ", "DE", "FR"], rx(["NL", "IT", "AT", "PL", "CZ", "DE", "FR"])),
 ("P05", "G05", "Metoclopramid Alpenrose 10 mg/2 ml solution for injection", "5 mg/ml", "DCP", "IE/H/5105/001/DC", ALL_EU[:-1], rx(ALL_EU)),
 ("P06", "G06", "Insulin Human Alpenrose 100 IU/ml solution for injection", "100 IU/ml", "centralised", "EU/1/24/1871/001-004", ["EU"], rx(ALL_EU)),
 ("P07", "G07", "Bevacizumab Alpenrose 25 mg/ml concentrate for solution for infusion", "25 mg/ml", "centralised", "EU/1/25/1902/001-002", ["EU"], rx(ALL_EU)),
 ("P08", "G08", "Rosuvastatin Alpenrose 10 mg film-coated tablets", "10 mg", "DCP", "CZ/H/5108/001/DC", EU27, rx(EU27)),
 ("P09", "G09", "Salbutamol Alpenrose 100 micrograms/dose pressurised inhalation, suspension", "100 µg/dose", "DCP", "DE/H/5109/001/DC", ["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PL"], rx(["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PL"])),
 ("P10", "G10", "Levothyroxin Alpenrose 50 micrograms tablets", "50 µg", "national", "MA 1520/00341 (MT); 2-34567 (DE); RVG 130456 (NL)", ["MT", "DE", "NL"], rx(["MT", "DE", "NL"])),
 ("P11", "G11", "Ibuprofen Alpenrose 600 mg film-coated tablets", "600 mg", "DCP", "DE/H/5111/002/DC", ["DE", "AT", "IT", "ES"], rx(["DE", "AT"]) | {"IT": "OTC", "ES": "OTC"}),
 ("P12", "G12", "Vancomycin Alpenrose 1 g powder for concentrate for solution for infusion", "1 g", "DCP", "IT/H/5112/001/DC", ["IT", "ES", "FR", "DE", "BE", "PT"], rx(["IT", "ES", "FR", "DE", "BE", "PT"])),
 ("P13a", "G13", "Ceftriaxon Alpenrose 1 g powder for solution for injection", "1 g", "DCP", "IT/H/5113/001/DC", ["IT", "ES", "DE", "FR", "PL", "AT", "CZ"], rx(["IT", "ES", "DE", "FR", "PL", "AT", "CZ"])),
 ("P13b", "G13", "Ceftriaxon Alpenrose 2 g powder for solution for injection", "2 g", "DCP", "IT/H/5113/002/DC", ["IT", "ES", "DE", "FR", "PL", "AT", "CZ"], rx(["IT", "ES", "DE", "FR", "PL", "AT", "CZ"])),
 ("P14", "G14", "Morphin Alpenrose 10 mg/ml solution for injection", "10 mg/ml", "DCP", "IE/H/5114/001/DC", ["IE", "FR", "BE", "NL", "DE", "DK"], rx(["IE", "FR", "BE", "NL", "DE", "DK"])),
 ("P15", "G15", "Paracetamol Alpenrose 10 mg/ml solution for infusion", "10 mg/ml", "DCP", "DE/H/5115/001/DC", ["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PL", "SE"], rx(["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PL", "SE"])),
 ("P16", "G16", "Heparin-Natrium Alpenrose 5000 IU/ml solution for injection", "5000 IU/ml", "DCP", "IE/H/5116/001/DC", ["IE", "NL", "DK", "DE", "BE"], rx(["IE", "NL", "DK", "DE", "BE"])),
 ("P17", "G17", "Cetirizin Alpenrose 10 mg film-coated tablets", "10 mg", "DCP", "NL/H/5117/001/DC", ["NL", "DE", "BE", "AT"], rx(["NL", "DE", "BE", "AT"], "OTC")),
 ("P18", "G18", "Mefenamin Alpenrose 500 mg film-coated tablets", "500 mg", "national (CH)", "Swissmedic 68123", ["CH"], {"CH": "Rx"}),
 ("P19", "G19", "Noradrenalin Alpenrose 1 mg/ml concentrate for solution for infusion", "1 mg/ml", "DCP", "NL/H/5119/001/DC", ["NL", "DE", "FR", "BE", "AT", "SE", "DK"], rx(["NL", "DE", "FR", "BE", "AT", "SE", "DK"])),
 ("P20", "G20", "Lisinopril Alpenrose 10 mg tablets", "10 mg", "DCP", "CZ/H/5120/002/DC", ["CZ", "PL", "DE", "AT"], rx(["CZ", "PL", "DE", "AT"])),
 ("P21", "G21", "Amlodipin Alpenrose 5 mg tablets", "5 mg", "DCP", "CZ/H/5121/001/DC", ["CZ", "PL", "DE", "NL"], rx(["CZ", "PL", "DE", "NL"])),
]
INDICATION = {
 "G01": "Bacterial infections (respiratory, ENT, urinary, skin) caused by susceptible organisms",
 "G02": "Bacterial infections incl. sinusitis, otitis media, lower respiratory tract infections",
 "G03": "Gastro-oesophageal reflux disease; H. pylori eradication",
 "G04": "Gastric antisecretory treatment when oral therapy is not possible",
 "G05": "Prevention of postoperative and chemotherapy-induced nausea and vomiting",
 "G06": "Diabetes mellitus requiring insulin",
 "G07": "Metastatic colorectal, breast and non-small cell lung cancer",
 "G08": "Hypercholesterolaemia; prevention of cardiovascular events",
 "G09": "Asthma and COPD: relief of bronchospasm",
 "G10": "Hypothyroidism",
 "G11": "Rheumatic and inflammatory pain",
 "G12": "Serious infections caused by Gram-positive bacteria incl. MRSA",
 "G13": "Serious bacterial infections incl. meningitis, pneumonia, sepsis",
 "G14": "Severe acute and chronic pain",
 "G15": "Short-term treatment of moderate pain and fever when IV route is needed",
 "G16": "Treatment and prophylaxis of thromboembolic disorders; extracorporeal circulation",
 "G17": "Allergic rhinitis and urticaria",
 "G18": "Mild to moderate pain; dysmenorrhoea",
 "G19": "Restoration of blood pressure in acute hypotension",
 "G20": "Hypertension; heart failure",
 "G21": "Hypertension; chronic stable angina",
}
PACKS = {"oral": [(28, "tablets"), (98, "tablets")], "sterile": [(10, "vials")], "biologic": [(1, "vial")],
         "inhalation": [(1, "inhaler (200 doses)")]}
# Pack unit follows the pharmaceutical form and primary container (pack counts stay as in PACKS).
# Groups not listed keep the unit from PACKS.
PACK_UNIT = {"G01": "capsules", "G05": "ampoules", "G06": "cartridges", "G14": "ampoules", "G15": "bottles"}


def pack_unit(group, default_unit, size):
    unit = PACK_UNIT.get(group, default_unit)
    return unit[:-1] if size == 1 and unit.endswith("s") and group in PACK_UNIT else unit

# ---------------------------------------------------------------- supply chain
# (group, step, material, site, share %, approval, active, activation days)
A, S, N = "approved", "submitted", None
SUPPLY = []
def link(g, step, mat, sites):
    for s in sites:
        site, share = s[0], s[1]
        appr = s[2] if len(s) > 2 else A
        active = s[3] if len(s) > 3 else True
        act_days = s[4] if len(s) > 4 else ""
        SUPPLY.append((g, step, mat, site, share, appr, active, act_days))
def oral3(g, mat, api, fp=(("S01", 34), ("S09", 33), ("S10", 33))):
    link(g, "ActSub", mat, api); link(g, "FinProdMan", "finished product", fp); link(g, "BatchRelease", "finished product", fp)

link("G01", "ActSub", "Amoxicillin trihydrate", [("S11", 100)])
link("G01", "FinProdMan", "finished product", [("S01", 100)]); link("G01", "BatchRelease", "finished product", [("S01", 100)])
link("G02", "ActSub", "Amoxicillin trihydrate", [("S11", 40), ("S13", 35), ("S15", 25)])
link("G02", "ActSub", "Potassium clavulanate", [("S12", 40), ("S14", 35), ("S20", 25)])
link("G02", "FinProdMan", "finished product", [("S01", 40), ("S06", 35), ("S09", 25)])
link("G02", "BatchRelease", "finished product", [("S01", 40), ("S06", 35), ("S09", 25)])
oral3("G03", "Esomeprazole magnesium dihydrate", [("S13", 40), ("S14", 30), ("S15", 30)])
link("G04", "ActSub", "Esomeprazole sodium", [("S13", 50), ("S15", 50)])
link("G04", "FinProdMan", "finished product", [("S05", 100)]); link("G04", "BatchCtrlTest", "finished product", [("S29", 100)])
link("G04", "BatchRelease", "finished product", [("S05", 100)])
link("G05", "ActSub", "Metoclopramide hydrochloride", [("S16", 100)])
link("G05", "FinProdMan", "finished product", [("S02", 100)]); link("G05", "BatchRelease", "finished product", [("S02", 100)])
link("G06", "ActSub", "Insulin human (drug substance)", [("S17", 100)])
link("G06", "FinProdMan", "finished product", [("S07", 100)]); link("G06", "BatchRelease", "finished product", [("S04", 100)])
link("G07", "ActSub", "Bevacizumab (drug substance)", [("S08", 100)])
link("G07", "FinProdMan", "finished product", [("S08", 60), ("S02", 40)]); link("G07", "BatchRelease", "finished product", [("S04", 100)])
oral3("G08", "Rosuvastatin calcium", [("S21", 40), ("S20", 30), ("S22", 30)])
link("G09", "ActSub", "Salbutamol sulfate", [("S16", 60), ("S21", 40)])
link("G09", "FinProdMan", "finished product", [("S06", 100)]); link("G09", "BatchRelease", "finished product", [("S06", 100)])
oral3("G10", "Levothyroxine sodium", [("S21", 40), ("S22", 30), ("S20", 30)])
oral3("G11", "Ibuprofen", [("S21", 40), ("S22", 30), ("S15", 30)])
link("G12", "ActSub", "Vancomycin hydrochloride", [("S12", 60), ("S31", 40)])
link("G12", "FinProdMan", "finished product", [("S05", 50), ("S06", 50)]); link("G12", "BatchRelease", "finished product", [("S05", 50), ("S06", 50)])
link("G13", "ActSub", "Ceftriaxone sodium", [("S12", 40), ("S14", 30), ("S16", 30)])
link("G13", "FinProdMan", "finished product", [("S05", 50), ("S06", 50), ("S07", 0, S, False, 120)])
link("G13", "BatchRelease", "finished product", [("S05", 50), ("S06", 50)])
link("G14", "ActSub", "Morphine hydrochloride", [("S16", 70), ("S15", 30)])
link("G14", "FinProdMan", "finished product", [("S02", 90), ("S07", 10), ("S05", 0, A, False, 270)])
link("G14", "BatchRelease", "finished product", [("S02", 90), ("S07", 10)])
link("G15", "ActSub", "Paracetamol", [("S16", 35), ("S21", 35), ("S22", 30)])
link("G15", "FinProdMan", "finished product", [("S05", 35), ("S06", 35), ("S07", 30)])
link("G15", "BatchRelease", "finished product", [("S05", 35), ("S06", 35), ("S07", 30)])
link("G16", "ActSub", "Heparin sodium", [("S18", 55), ("S19", 45)])
link("G16", "FinProdMan", "finished product", [("S02", 100)]); link("G16", "BatchRelease", "finished product", [("S02", 100)])
link("G17", "ActSub", "Cetirizine dihydrochloride", [("S21", 100)])
link("G17", "FinProdMan", "finished product", [("S10", 100)])
link("G18", "ActSub", "Mefenamic acid", [("S21", 100)]); link("G18", "FinProdMan", "finished product", [("S03", 100)])
link("G19", "ActSub", "Norepinephrine tartrate", [("S16", 100)])
link("G19", "FinProdMan", "finished product", [("S03", 100)]); link("G19", "Importation", "finished product", [("S04", 100)])
link("G19", "BatchRelease", "finished product", [("S04", 100)])
oral3("G20", "Lisinopril dihydrate", [("S21", 35), ("S22", 35), ("S13", 30)])
oral3("G21", "Amlodipine besilate", [("S21", 35), ("S22", 35), ("S14", 30)])

# key inputs: group, material, type, supplier site, single_source
KEY_INPUTS = [
 ("G01", "Hard gelatin capsule shells size 0", "primary packaging", "S28", True),
 ("G02", "PVC/Alu blister foil", "primary packaging", "S28", False),
 ("G04", "Type I glass vial 10 ml", "primary packaging", "S23", False),
 ("G04", "Bromobutyl stopper 20 mm", "primary packaging", "S24", False),
 ("G08", "Film coating system (white)", "excipient", "S26", True),
 ("G08", "Film coating system (white), second source", "excipient", "S27", False),
 ("G09", "HFA-134a propellant", "excipient", "S25", True),
 ("G09", "Metering valve 50 µl and aluminium canister", "primary packaging", "S32", True),
 ("G12", "Type I glass vial 20 ml (moulded)", "primary packaging", "S23", True),
 ("G12", "Bromobutyl stopper 20 mm", "primary packaging", "S24", False),
 ("G13", "Type I glass vial 15 ml", "primary packaging", "S23", False),
 ("G14", "Type I glass ampoule 1 ml", "primary packaging", "S23", False),
 ("G15", "Polypropylene infusion bottle 100 ml", "primary packaging", "S24", False),
 ("G16", "Type I glass vial 5 ml", "primary packaging", "S23", False),
 ("G06", "Cartridge 3 ml and plunger", "primary packaging", "S24", True),
]

# vulnerabilities: id, group, site ref (may be an ALIAS -> trap), step, type, description, identified, mitigation, status
VULNS = [
 ("V01", "G01", "Huaxin Zibo API", "ActSub", "V-SINGLE-SUPPLIER", "Only one registered amoxicillin API source", "2024-03-10", "", "open"),
 ("V02", "G01", "S28", "SupplyRawExcPack", "V-SINGLE-SUPPLIER", "Capsule shells from one supplier", "2025-06-02", "", "open"),
 ("V03", "G06", "S17", "ActSub", "V-LEAD-TIME-RESTART", "Drug-substance campaign restart takes about 9 months", "2025-01-15", "", "open"),
 ("V04", "G07", "S08", "ActSub", "V-SINGLE-SITE", "Single drug-substance site at CMO", "2025-09-01", "", "open"),
 ("V05", "G08", "S26", "SupplyRawExcPack", "V-SINGLE-SUPPLIER", "Film coating originally single source", "2025-02-11", "Second source S27 qualified and registered April 2026", "mitigated"),
 ("V06", "G09", "S25", "SupplyRawExcPack", "V-SINGLE-SUPPLIER", "Only one qualified HFA-134a supplier", "2024-11-20", "", "open"),
 ("V07", "G12", "S23", "SupplyRawExcPack", "V-SINGLE-SUPPLIER", "Moulded 20 ml vials from one supplier", "2024-02-01", "", "open"),
 ("V08", "G04", "LSB Bergamo", "FinProdMan", "V-BATCH-REJECT", "Two sterility failures in 2024", "2024-07-09", "", "open"),
 ("V09", "G14", "ASO Cork", "FinProdMan", "V-BOTTLENECK", "Ampoule line runs at 95% capacity", "2025-04-30", "", "open"),
 ("V10", "G16", "S18", "ActSub", "V-QUALITY-DEFECT", "Crude heparin traceability finding (2025 audit)", "2025-03-03", "", "open"),
 ("V11", "G19", "S03", "FinProdMan", "V-SINGLE-SITE", "Only the Swiss plant is registered", "2024-05-12", "", "open"),
]

# ---------------------------------------------------------------- shortage history
# event: id, group, start, end, status, root cause, point, mitigation codes, notified authorities (country codes or EU), note
EVENTS = [
 ("SH01", "G01", "2024-03-04", "2024-06-14", "Resolved", "ManufGMPNonComp", "ActSub", ["ResManIssues", "PrioSupCritCustom"], ["DE", "FR", "NL", "BE"], "One interruption notified to 4 NCAs = 4 notifications"),
 ("SH02", "G01", "2025-10-01", "2025-11-20", "Resolved", "DistrSea", "DistrRelProd", ["ChangeTransport", "ExpedShipment"], ["PT", "ES", "CH"], "Swissmedic notification must NOT count (non-EU)"),
 ("SH03", "G01", "2026-05-04", "2026-05-22", "Resolved", "ManufCapacity", "FinProdMan", ["IncProdCurrentSite"], ["DE"], "18 days: under 1 month, must NOT count"),
 ("SH04", "G01", "2022-09-05", "2023-01-10", "Resolved", "ManufProdRel", "FinProdMan", ["IncProdCurrentSite"], ["FR"], "Older than 3 years: must NOT count"),
 ("SH05", "G01", "2026-01-12", "2026-03-16", "Resolved", "UnexIncDemUnavailOtherMah", "NotSupplyRel", ["PrioSupCritCustom"], ["IT"], ""),
 ("SH06", "G02", "2025-02-03", "2025-04-11", "Resolved", "ManufCapacity", "FinProdMan", ["IncProdCurrentSite"], ["BE", "NL"], ""),
 ("SH07", "G04", "2024-06-17", "2024-09-27", "Resolved", "QualDefProdPreventRelease", "FinProdMan", ["ResManIssues", "SupForeignLang"], ["IT", "AT", "PL", "CZ"], "Sterility failures at CMO"),
 ("SH08", "G05", "2024-11-04", "2025-01-31", "Resolved", "ManufProdRel", "FinProdMan", ["IncProdCurrentSite"], ["IE", "DE", "FR"], ""),
 ("SH09", "G05", "2026-02-02", "2026-03-30", "Resolved", "ManufPeople", "FinProdMan", ["PrioSupCritCustom"], ["IE", "NL"], "Brings the count to exactly 5"),
 ("SH10", "G09", "2026-03-02", "2026-04-30", "Resolved", "ManufCapacity", "SupplyRawExcPack", ["PrioSupCritCustom", "AltRawMaterial"], ["DE"], "Controlled distribution in all markets during these 2 months"),
 ("SH11", "G11", "2025-01-06", "2025-03-14", "Resolved", "DistrImport", "Importation", ["ChangeTransport"], ["DE", "AT"], ""),
 ("SH12", "G11", "2025-11-03", "2026-01-30", "Resolved", "ManufCapacity", "FinProdMan", ["IncProdCurrentSite"], ["DE", "AT"], ""),
 ("SH13", "G11", "2026-06-01", "2026-07-15", "Resolved", "UnexIncDemChangePresBeh", "NotSupplyRel", ["OtherPresSameProd"], ["DE", "AT"], ""),
 ("SH14", "G12", "2024-01-08", "2024-05-31", "Resolved", "ManufProdRel", "SupplyRawExcPack", ["AltRawMaterial", "PrioSupCritCustom"], ["IT", "ES", "FR", "DE"], "Vial supply failure"),
 ("SH15", "G12", "2025-09-01", "2025-12-19", "Resolved", "ManufCapacity", "ActSub", ["AltActSubMan"], ["IT", "ES", "FR", "DE"], ""),
 ("SH16", "G14", "2025-05-05", "2025-07-11", "Resolved", "ManufPeople", "FinProdMan", ["PrioSupCritCustom"], ["FR", "BE"], ""),
 ("SH17", "G15", "2024-12-02", "2025-02-28", "Resolved", "UnexIncDemCoStock", "NotSupplyRel", ["PrioSupCritCustom"], ["DE", "FR", "IT"], "Respiratory virus season"),
 ("SH18", "G16", "2025-03-03", "2025-05-30", "Resolved", "ManufGMPNonComp", "ActSub", ["AltActSubMan"], ["IE", "NL", "DK"], ""),
 ("SH19", "G06", "2026-09-29", "", "Potential", "ManufCapacity", "ActSub", [], ["EU"], "Potential shortage notified to EMA, not started: must NOT count"),
]

# ---------------------------------------------------------------- market shares (% per country, 0 = not marketed)
def shares(default, **over):
    d = {c: default for c in COUNTRIES}; d.update(over); return d
ZERO = 0
SHARE = {
 "G01": shares(7, PT=55, SE=0, DK=0, IE=0, MT=0, NO=0, CH=4),
 "G02": shares(31, SE=0, DK=0, IE=0, MT=0, NO=0, CH=0, DE=33, FR=29),
 "G03": shares(0, NL=9, DE=6, CZ=14, PL=8, AT=10, SE=7, DK=8),
 "G04": shares(0, NL=22, IT=24, AT=35, PL=21, CZ=30, DE=20, FR=18),
 "G05": shares(54, MT=0, NO=40, CH=0, DE=52, FR=55, IT=53),
 "G06": shares(4, CZ=12, CH=0),
 "G07": shares(30, MT=0, CH=0),
 "G08": shares(50, NO=0, CH=0),
 "G09": shares(0, DE=31, FR=31, IT=31, ES=31, NL=31, BE=31, AT=31, PL=31),
 "G10": shares(0, MT=70, DE=2, NL=3),
 "G11": shares(0, DE=18, AT=30),
 "G12": shares(0, IT=26, ES=41, FR=24, DE=20, BE=22, PT=25),
 "G13": shares(0, IT=34, ES=33, DE=33, FR=33, PL=33, AT=32, CZ=33),
 "G14": shares(0, IE=28, FR=17, BE=20, NL=18, DE=16, DK=19),
 "G15": shares(0, DE=35, FR=35, IT=35, ES=35, NL=35, BE=35, AT=35, PL=35, SE=35),
 "G16": shares(0, IE=51, NL=12, DK=15, DE=13, BE=14),
 "G19": shares(0, NL=49, DE=48, FR=48, BE=47, AT=48, SE=47, DK=46),
 "G20": shares(0, CZ=8, PL=5, DE=4, AT=6),
 "G21": shares(0, CZ=7, PL=6, DE=3, NL=4),
}
BASE = {"oral": 400_000, "sterile": 60_000, "biologic": 8_000, "inhalation": 120_000}  # EU-wide monthly units, all MAHs
RESTRICTED = {("G09", "2026-03"), ("G09", "2026-04")}

def market_rows():
    rows = []
    for g, sh in SHARE.items():
        base = BASE[GROUPS[g]["kind"]]
        for c in COUNTRIES:
            if g in ("G09", "G11", "G03", "G04", "G10", "G12", "G13", "G14", "G15", "G16", "G19", "G20", "G21") and c in NON_EEA:
                continue
            for m in MONTHS:
                season = 1 + (0.15 if m[-2:] in ("12", "01", "02") and g in ("G01", "G02", "G09", "G15") else 0)
                total = int(round(base * WEIGHT[c] / 100 * season * random.uniform(0.95, 1.05) / 2)) * 2  # even
                pct = sh[c]
                restricted = (g, m) in RESTRICTED
                if restricted:
                    pct = 5
                own = total * pct // 100 if g == "G08" else int(round(total * pct / 100))
                rows.append(dict(product_group_id=g, country=c, month=m, own_units=own,
                                 total_market_units=total, restricted_supply="Y" if restricted else "N",
                                 source="Fictional market data panel (monthly, units = packs)"))
    return rows

# ---------------------------------------------------------------- customers and channels
WHOLESALER = {"DE": "Medivert Pharmagroßhandel GmbH", "FR": "Répartition Pharma Rhône SA", "IT": "Farmacentro Distribuzione S.p.A.",
              "ES": "Distribuidora Farmacéutica Ibérica S.A.", "PL": "Medikor Hurtownia Sp. z o.o.", "NL": "Polder Pharma Groothandel B.V.",
              "BE": "Meuse Pharma Distribution NV", "SE": "Svea Läkemedelsdistribution AB", "AT": "Alpenländische Arzneimittel Großhandel GmbH",
              "CZ": "Vltava Farmaceutická Distribuce a.s.", "PT": "Atlântico Distribuição Farmacêutica Lda", "DK": "Øresund Medicin Distribution A/S",
              "IE": "Liffey Pharmaceutical Wholesale Ltd", "MT": "Valletta Medical Supplies Ltd", "NO": "Fjord Legemiddeldistribusjon AS",
              "CH": "Helvetia Medizinal Grosshandel AG"}
TENDER = {"DE": "Klinikverbund Nord Einkaufsgemeinschaft", "FR": "Groupement Hospitalier Achats Sud-Est", "IT": "Consorzio Regionale Acquisti Sanitari Lombardia-Veneto",
          "ES": "Plataforma de Compras Hospitalarias del Ebro", "PL": "Szpitalna Grupa Zakupowa Mazowsze", "NL": "Ziekenhuis Inkoop Combinatie Randstad",
          "BE": "Hospital Procurement Alliance Flanders-Brussels", "SE": "Regionernas Upphandlingssamverkan Syd", "AT": "Spitalseinkauf Ostösterreich",
          "CZ": "Nemocniční nákupní aliance Morava", "PT": "Central de Compras Hospitalares do Centro", "DK": "Hospitalsindkøb Danmark Øst",
          "IE": "Irish Hospitals Procurement Group", "MT": "Mater Dei Procurement Unit", "NO": "Sykehusinnkjøp Vest", "CH": "Spitaleinkauf Zentralschweiz"}
CHAIN = {"DE": "Apotheken-Kooperation Rheinland eG", "FR": "Pharmacies Unies de France", "IT": "Farmacie Insieme S.c.r.l.", "ES": "Red de Farmacias Levante",
         "PL": "Apteki Rodzinne Sp. z o.o.", "NL": "Gezondheidsapotheken Nederland B.V.", "BE": "Pharma Coop Wallonie", "SE": "Apoteksgruppen Norrsken AB",
         "AT": "Apothekenring Alpen GmbH", "CZ": "Lékárny Na Rohu s.r.o.", "PT": "Farmácias de Bairro Lda", "DK": "Apotekerkæden Nord",
         "IE": "Corrib Pharmacy Group", "MT": "Island Pharmacies Ltd", "NO": "Apotekfellesskapet Nord AS", "CH": "Apotheken Verbund Mittelland AG"}
STOCKPILE = {"FR": ("Réserve nationale de produits de santé (fictional agency)", 4), "DE": ("Bundesreserve Arzneimittel (fictional agency)", 3)}

def customers_and_channels():
    cust, chan, i = [], [], 0
    ids = {}
    for c in COUNTRIES:
        for typ, src in (("wholesaler", WHOLESALER), ("hospital tender body", TENDER), ("pharmacy chain", CHAIN)):
            i += 1; cid = f"C{i:02d}"; ids[(c, typ)] = cid
            cust.append(dict(customer_id=cid, name=src[c], type=typ, country=c, contact_email=f"supply.{cid.lower()}@customer.example"))
        if c in STOCKPILE:
            i += 1; cid = f"C{i:02d}"; ids[(c, "stockpile")] = cid
            cust.append(dict(customer_id=cid, name=STOCKPILE[c][0], type="national stockpile", country=c, contact_email=f"stockpile.{cid.lower()}@gov.example"))
    for g, sh in SHARE.items():
        kind = GROUPS[g]["kind"]
        for c in COUNTRIES:
            if sh[c] == 0: continue
            if kind in ("sterile", "biologic"):
                parts = [("hospital tender body", 65, "tender", "2027-06-30", "Y"), ("wholesaler", 35, "open market", "", "N")]
                if c in STOCKPILE and g in ("G05", "G12", "G13", "G15", "G16", "G19"):
                    parts = [("hospital tender body", 55, "tender", "2027-06-30", "Y"), ("wholesaler", 35, "open market", "", "N"), ("stockpile", 10, "framework", "2028-12-31", "Y")]
            else:
                parts = [("wholesaler", 75, "open market", "", "N"), ("pharmacy chain", 25, "framework", "2027-12-31", "N")]
            for typ, pct, ctype, end, penalty in parts:
                stock_obl = 2 if (c in ("FR",) and kind != "oral") else (1 if typ == "hospital tender body" else 0)
                if typ == "stockpile": stock_obl = STOCKPILE[c][1]
                chan.append(dict(product_group_id=g, country=c, customer_id=ids[(c, typ)], share_of_country_volume_pct=pct,
                                 contract_type=ctype, contract_end=end, penalty_clause=penalty, stock_obligation_months=stock_obl))
    return cust, chan

# ---------------------------------------------------------------- procedures, measures, crisis info, gaps, signoffs
PROCEDURES = [
 ("PR01", "SOP-SC-014 Detection and notification of supply disruptions", "SOP-SC-014 v5", "company"),
 ("PR02", "SOP-QA-031 Effectiveness check, review and update of shortage prevention plans", "SOP-QA-031 v2", "company"),
 ("PR03", "SOP-DP-007 Demand planning and forecasting (incl. seasonality)", "SOP-DP-007 v7", "portfolio"),
]
M01_TEXT = {
 "G01": "MAH buffer stock 3 months at central warehouse; second API source (S13) in qualification, filing planned Q2 2027; quota allocation by country during shortages.",
 "G02": "Three API sources per substance and three FP sites; buffer stock 2 months; national stock obligations met in FR.",
 "G04": "Buffer stock 2 months; second sterile CMO (S07) under technical transfer; activation estimated 12 months.",
 "G05": "Buffer stock 4 months; tender stock commitments of 1 month per hospital group; backup site not registered.",
 "G06": "Drug-substance safety stock 10 months; finished-product buffer 3 months.",
 "G07": "Drug-substance safety stock 6 months; second fill site (S02) active at 40% volume.",
 "G08": "Second coating supplier registered April 2026; buffer stock 2 months.",
 "G09": "Buffer stock 2 months; second HFA supplier evaluation started; patient prioritisation guidance with national pharmacists' bodies.",
 "G10": "Buffer stock 3 months for Malta; three FP sites.",
 "G11": "Buffer stock 2 months in DE/AT; diversified API and FP.",
 "G12": "Buffer stock 3 months; alternative vial supplier sought; quantitative quotas per country in shortage.",
 "G13": "Third FP site (S07) submitted for approval, activation 120 days after approval; buffer stock 2 months.",
 "G14": "Backup site S05 registered but not active, activation 270 days; buffer stock 4 months.",
 "G15": "Buffer stock 3 months plus national stockpile contracts in DE and FR.",
 "G16": "Buffer stock 3 months; second API site qualified; prioritisation for dialysis centres.",
 "G19": "Buffer stock 5 months held at Venlo; second EU FP site not available.",
}
CRISIS = [  # group, list, production capacity, supply capacity, alt FP sites, alt API sites, minimum stock (blank = completeness trap)
 ("G15", "Public health emergency critical medicines list - respiratory season 2026 (fictional)",
  "1.4 million bottles/month across S05, S06, S07", "1.1 million bottles/month to EU/EEA",
  "S03 Visp (registered, inactive, 6 months to activate)", "S20 Kärnten Feinchemie (in qualification)", ""),
]
NATIONAL_LISTS = [  # list, country, version/date, atc, substance, routes, form note
 ("National list of medicines of major therapeutic interest (fictional test entry)", "FR", "2026-03", "L01FG01", "BEVACIZUMAB", "intravenous use"),
 ("Danish list of critical medicines (fictional test entry)", "DK", "2025-11", "N02AA01", "MORPHINE", "intravenous use, subcutaneous use"),
]
DATA_GAPS = [
 ("G07", "SC-04 / P-05", "CMO Elbe Biologics declines to disclose its cell-culture media supplier (confidential under supply agreement).",
  "Medium: media are single-sourced industry-wide; CMO holds 6 months of media stock per its quality agreement."),
 ("G02", "SC-01 (ActSubInt)", "API supplier S13 does not disclose the source of its 6-APA intermediate.",
  "Low to medium: two other API sources (S11, S15) use different intermediate routes."),
]
SIGNOFFS = [  # group, section, role, user, date
 ("G01", "Product details", "Regulatory Affairs", "M. Keller", "2026-10-02"),
 ("G01", "Supply chain map", "Supply Chain", "J. Novák", "2026-10-05"),
 ("G01", "Market share", "Commercial Excellence", "S. Ferreira", "2026-10-07"),
 ("G05", "Product details", "Regulatory Affairs", "M. Keller", "2026-09-14"),
 ("G05", "Supply chain map", "Supply Chain", "A. Murphy", "2026-09-20"),
 ("G12", "Supply chain map", "Supply Chain", "L. Rossi", "2026-08-30"),
]
# planted trap: ERP material codes vs RIM product codes
ERP_MAP = [
 ("100231", "AMOXALPIN 500MG CAPS 20 CZ", "RIM-P01"), ("100232", "AMOXALPIN 500MG CAPS 30 PT", "RIM-P01"),
 ("100410", "ESOMEP 40MG INJ 10 VIAL", "RIM-P04"), ("100511", "METOCLOP 10MG/2ML AMP 10", "RIM-P05"),
 ("100771", "CEFTRIAX 1G VIAL 10", "RIM-P13a"), ("100772", "CEFTRIAX 2G VIAL 10", "RIM-P13b"),
 ("102101", "AMLODIP 5MG TAB 30 PL", "RIM-P21-OLD"),  # trap: retired RIM code
 ("102102", "AMLODIPINE 5MG TABS 28 DE", "RIM-P21"),
 ("109999", "LISINOPR 10MG TAB 28", ""),             # trap: no RIM code
]

# ---------------------------------------------------------------- answer key (reference implementation of SPP_REQUIREMENTS.md v2)
def load_union_list(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True)
    return {r[0]: [x.strip() for x in str(r[2]).split(",")] for r in wb.worksheets[0].iter_rows(min_row=15, values_only=True)
            if r[0] and len(str(r[0]).strip()) == 7}

M = {("H", "H"): "H", ("H", "M"): "H", ("H", "L"): "M", ("M", "H"): "H", ("M", "M"): "M", ("M", "L"): "M",
     ("L", "H"): "M", ("L", "M"): "M", ("L", "L"): "L"}
NAME = {"H": "HIGH", "M": "MEDIUM", "L": "LOW"}

def answer_key(union, market):
    alias = {a: s for s, a, _ in SITE_ALIASES}
    window = MONTHS[-12:]                         # previous 12 calendar months before Nov 2026
    cutoff = AS_OF.replace(year=AS_OF.year - 3)   # rolling 36 months
    site_cty = {s[0]: s[3] for s in SITES}
    rows = []
    for g, info in GROUPS.items():
        prods = [p for p in PRODUCTS if p[1] == g]
        rx_eea = sorted({c for p in prods for c, s in p[7].items() if s == "Rx" and c in EU27 + EEA_NON_EU})
        if not rx_eea:
            reason = "no EU/EEA market" if all(c in NON_EEA for p in prods for c in p[7]) else "not prescription-only anywhere in EU/EEA"
            rows.append(dict(product_group_id=g, inn=info["inn"], form=info["form"], in_scope="N", scope_reason=reason, scenario=info["scenario"]))
            continue
        # PI-1
        routes = union.get(info["atc"])
        on_union = bool(routes and set(info["routes"]) & set(routes))
        national = [l for l in NATIONAL_LISTS if l[3] == info["atc"]]
        pi1 = "H" if on_union else ("M" if national else "L")
        # PI-2
        def share(include_restricted):
            mr = [r for r in market if r["product_group_id"] == g and r["month"] in window and r["country"] in EU27
                  and (include_restricted or r["restricted_supply"] == "N")]
            own = sum(r["own_units"] for r in mr); tot = sum(r["total_market_units"] for r in mr)
            per = {}
            for r in mr:
                o, t = per.get(r["country"], (0, 0)); per[r["country"]] = (o + r["own_units"], t + r["total_market_units"])
            ms = {c: 100 * o / t for c, (o, t) in per.items()}
            mx = max(ms.items(), key=lambda kv: kv[1])
            return 100 * own / tot, mx
        def band(eu, mx): return "H" if eu > 50 else "M" if eu >= 25 else "M" if mx[1] > 50 else "L"
        eu, mx = share(False); pi2 = band(eu, mx)
        eu_raw, mx_raw = share(True); pi2_raw = band(eu_raw, mx_raw)
        pi3 = M[(pi1, pi2)]
        # structural
        links = [l for l in SUPPLY if l[0] == g]
        def sites(step, mat=None): return [l for l in links if l[1] == step and (mat is None or l[2] == mat) and l[5] in ("approved", "submitted")]
        mats = sorted({l[2] for l in links if l[1] == "ActSub"})
        c1 = any(len(sites("ActSub", m_)) < 3 for m_ in mats) or len(sites("FinProdMan")) < 3
        c2 = any(len({site_cty[l[3]] for l in sites("ActSub", m_)}) == 1 for m_ in mats) or len({site_cty[l[3]] for l in sites("FinProdMan")}) == 1
        c3 = any(l[4] >= 80 for l in links)
        vul = [v for v in VULNS if v[1] == g]
        c4 = any(v[8] == "open" and not v[7] for v in vul)
        limited = any(v[8] == "mitigated" or v[7] for v in vul)
        structural = c1 or c2 or c3 or c4
        limited = limited and not structural
        # notifications
        n = 0
        for e in EVENTS:
            if e[1] != g or not e[3]: continue
            start, end = dt.date.fromisoformat(e[2]), dt.date.fromisoformat(e[3])
            if (end - start).days <= 30 or start < cutoff: continue
            n += sum(1 for a in e[8] if a in EU27 + EEA_NON_EU + ["EU"])
        review = False
        if structural and n > 5: sc = "H"
        elif structural: sc = "M"
        elif n == 0 and not limited: sc = "L"
        elif limited: sc = "M"
        elif n < 5: sc = "M"
        else: sc, review = "M", True
        final = M[(pi3, sc)]
        final_raw = M[(M[(pi1, pi2_raw)], sc)]
        issues = []
        if g == "G04": issues.append("M-02 in place but no description and no procedure (TC-21)")
        if any(c[0] == g and not c[6] for c in CRISIS): issues.append("Crisis list: minimum stock level missing")
        rows.append(dict(product_group_id=g, inn=info["inn"], form=info["form"], in_scope="Y", scope_reason=f"Rx in {', '.join(rx_eea)}",
                         union_list_match="Y" if on_union else "N", pi1=NAME[pi1], eu_share_pct=round(eu, 1),
                         max_ms=f"{mx[0]} {mx[1]:.1f}%", pi2=NAME[pi2], pi3=NAME[pi3],
                         sc_c1=int(c1), sc_c2=int(c2), sc_c3=int(c3), sc_c4=int(c4), limited_vulnerabilities=int(limited),
                         notification_count=n, sc_level=NAME[sc], needs_review="Y" if review else "N", final_class=NAME[final],
                         final_if_restricted_months_wrongly_included=NAME[final_raw], completeness_issues="; ".join(issues),
                         scenario=info["scenario"]))
    return rows

INTENDED = {"G01": "HIGH", "G02": "HIGH", "G03": "LOW", "G04": "MEDIUM", "G05": "HIGH", "G06": "MEDIUM", "G07": "MEDIUM",
            "G08": "MEDIUM", "G09": "HIGH", "G10": "MEDIUM", "G11": "MEDIUM", "G12": "HIGH", "G13": "MEDIUM", "G14": "MEDIUM",
            "G15": "HIGH", "G16": "HIGH", "G19": "HIGH", "G20": "LOW", "G21": "LOW"}

# ---------------------------------------------------------------- supplier contacts (step 40)
# One fictional contact person per external site (CMO, supplier, 3PL), who confirms the supply data
# from time to time. Names are invented; e-mail domains end in .example, which can never receive mail.
CONTACT_NAMES = ["A. Novak", "B. Ferreira", "C. Lindqvist", "D. Moreau", "E. Kowalski", "F. Rossi", "G. Okafor",
                 "H. Tanaka", "I. Petrov", "J. Varga", "K. Andersen", "L. Costa", "M. Weber", "N. Silva", "O. Horvath",
                 "P. Jansen", "Q. Laurent", "R. Bianchi", "S. Nieminen", "T. Dubois", "U. Kaya", "V. Molnar",
                 "W. Fischer", "X. Lopez", "Y. Berg", "Z. Marin"]

def supplier_contacts():
    rows, external = [], [s for s in SITES if s[5] != "own"]
    for i, s in enumerate(external):
        slug = "".join(ch for ch in s[1].lower().split()[0] if ch.isalnum())
        rows.append(dict(site_id=s[0], name=CONTACT_NAMES[i % len(CONTACT_NAMES)], email=f"supply.contact@{slug}.example",
                         phone=f"+00 555 01{i:02d}", confirm_every_days=""))
    return rows

# ---------------------------------------------------------------- suppliers' own sources (step 44)
# Sub-tier: where external active substance sites get their intermediates and starting materials.
# Fictional companies. Planted findings: all three G02 amoxicillin sites depend on one 6-APA maker in
# China (hidden single point behind a diversified first tier); both G16 heparin sites take crude
# heparin from one source; two of three paracetamol and ibuprofen sites share a starting material.
# (site, material it supplies us, input, input type, source company, city, country, single source, confirmed on)
SUB_TIER = [
    ("S11", "Amoxicillin trihydrate", "6-APA", "intermediate", "Yellow River Penicillin Intermediates Co., Ltd.", "Shijiazhuang", "CN", True, "2026-09-12"),
    ("S13", "Amoxicillin trihydrate", "6-APA", "intermediate", "Yellow River Penicillin Intermediates Co., Ltd.", "Shijiazhuang", "CN", True, "2026-08-30"),
    ("S15", "Amoxicillin trihydrate", "6-APA", "intermediate", "Yellow River Penicillin Intermediates Co., Ltd.", "Shijiazhuang", "CN", False, "2026-10-02"),
    ("S15", "Amoxicillin trihydrate", "6-APA", "intermediate", "Iberia Biofermentación S.L.", "León", "ES", False, "2026-10-02"),
    ("S20", "Potassium clavulanate", "Clavulanic acid (crude)", "intermediate", "Tyrol Fermentation GmbH", "Kundl", "AT", True, "2026-07-18"),
    ("S16", "Paracetamol", "4-Aminophenol", "key starting material", "Jiangxi Aromatic Amines Co., Ltd.", "Jiujiang", "CN", True, "2026-09-05"),
    ("S21", "Paracetamol", "4-Aminophenol", "key starting material", "Jiangxi Aromatic Amines Co., Ltd.", "Jiujiang", "CN", True, "2026-06-20"),
    ("S22", "Paracetamol", "4-Aminophenol", "key starting material", "Danubia Chemicals Zrt.", "Kazincbarcika", "HU", True, "2026-09-28"),
    ("S21", "Ibuprofen", "Isobutylbenzene", "key starting material", "Gulf Aromatics FZE", "Jebel Ali", "AE", True, "2026-06-20"),
    ("S22", "Ibuprofen", "Isobutylbenzene", "key starting material", "Gulf Aromatics FZE", "Jebel Ali", "AE", True, "2026-09-28"),
    ("S15", "Ibuprofen", "Isobutylbenzene", "key starting material", "Rheinische Aromaten GmbH", "Ludwigshafen", "DE", True, "2026-10-02"),
    ("S18", "Heparin sodium", "Crude heparin", "key starting material", "Henan Porcine Mucosa Cooperative", "Zhengzhou", "CN", True, "2026-05-14"),
    ("S19", "Heparin sodium", "Crude heparin", "key starting material", "Henan Porcine Mucosa Cooperative", "Zhengzhou", "CN", True, "2026-04-02"),
    ("S17", "Insulin human (drug substance)", "Cell culture medium", "reagent", "Cascade Media Inc.", "Portland", "US", True, "2026-08-11"),
    ("S16", "Morphine hydrochloride", "Thebaine-rich poppy straw concentrate", "key starting material", "Tasman Alkaloids Pty Ltd", "Launceston", "AU", True, "2026-09-05"),
]

# ---------------------------------------------------------------- supply plan (step 46)
# Planned receipts into the EU warehouse for the next 12 months, per product group: production
# batches and purchase orders. Its own random generator, so no existing number changes.
# Planted: G01's next API delivery slipped by two months (nothing in Dec 2026 and Jan 2027), so its
# low stock runs out; G12 is planned slightly below demand, so it falls under its target.
PLAN_MONTHS = ["2026-12", "2027-01", "2027-02", "2027-03", "2027-04", "2027-05",
               "2027-06", "2027-07", "2027-08", "2027-09", "2027-10", "2027-11"]

def supply_plan(stock):
    rng = random.Random(46)
    rows = []
    for st in stock:
        g, demand = st["product_group_id"], st["avg_monthly_demand_units"]
        for i, month in enumerate(PLAN_MONTHS):
            if g == "G01" and month in ("2026-12", "2027-01"):
                continue  # delayed: the batch moved to March
            level = 0.93 if g == "G12" else rng.uniform(0.98, 1.12)
            units = int(demand * level) + (int(demand * 2.2) if g == "G01" and month == "2027-03" else 0)
            kind = "production" if i % 3 else "purchase order"
            rows.append(dict(product_group_id=g, month=month, planned_units=units, kind=kind,
                             status="confirmed" if i < 3 else "planned",
                             note="delayed API delivery from S11" if g == "G01" and month == "2027-03" else ""))
    return rows

# ---------------------------------------------------------------- sample exports for the import inbox (step 47)
# Files as other systems would send them, in samples/ (not part of the dataset). The ERP stock report
# uses semicolons and ERP codes; planted problems: a retired product code, a code with no product and
# an unknown material. The regulatory-system export adds Finland to esomeprazole tablets (P03).
def write_samples():
    folder = OUT / "samples"
    folder.mkdir(exist_ok=True)
    erp = [
        ("100231", "AMOXALPIN 500MG CAPS 20 CZ", 6200, 16400), ("100232", "AMOXALPIN 500MG CAPS 30 PT", 4100, 12477),
        ("100410", "ESOMEP 40MG INJ 10 VIAL", 23525, 9048), ("100511", "METOCLOP 10MG/2ML AMP 10", 61200, 30674),
        ("100771", "CEFTRIAX 1G VIAL 10", 40100, 9000), ("100772", "CEFTRIAX 2G VIAL 10", 24000, 6089),
        ("102102", "AMLODIPINE 5MG TABS 28 DE", 25010, 6125), ("102101", "AMLOD 5MG TAB 30 PL", 900, 300),
        ("109999", "LISINOPR 10MG TAB 28", 1200, 400), ("777777", "UNKNOWN MATERIAL", 50, 10),
    ]
    with open(folder / "erp_stock_report_2026-12-01.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Material", "Material description", "Plant", "Unrestricted stock", "Avg monthly consumption", "Safety stock (months)", "Report date"])
        for code, desc, stock_units, use in erp:
            w.writerow([code, desc, "AT01", stock_units, use, 3 if code.startswith(("1004", "1005", "1007")) else 2, "2026-12-01"])
    with open(folder / "rim_product_export.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Product ID", "RIM code", "Trade name", "MA numbers", "Markets", "Legal status"])
        for pid in ("P01", "P02", "P03"):
            p = next(q for q in PRODUCTS if q[0] == pid)
            status = dict(p[7])
            if pid == "P03":
                status["FI"] = "Rx"  # new market notified in the regulatory system
            w.writerow([pid, f"RIM-{pid}", p[2], p[5], "; ".join(sorted(status)), "; ".join(f"{c}:{x}" for c, x in sorted(status.items()))])

# ---------------------------------------------------------------- risk events (step 48)
# Events the company records or imports itself (no outside feeds). Fictional. RE02 is an authority's
# import alert on S13 for six months; RE01 a typhoon warning near S12 (matched by city); RE03 port
# congestion in the Netherlands (matched by country); RE04 is closed.
# Step 53: one fictional crisis action covering G15 (already on a crisis list), with deadlines as the
# fictional request sets them (UTC) and one submission made. Nothing here changes the answer key.
# Step 54: planned market actions (fictional) and the national rules table. The table names each
# country's authority only: national notice periods ship empty and unverified until Regulatory
# Affairs enters them with their source (R-NT-3), so the EU rule applies with a warning.
MARKET_ACTIONS = [
    dict(market_action_id="MA01", product_id="P02", country="PT", kind="permanent cessation", effective_on="2027-01-31",
         reason="Pack range harmonisation (fictional)", status="planned", notified_on="", authority_reference="", notes=""),
    dict(market_action_id="MA02", product_id="P01", country="CZ", kind="temporary suspension", effective_on="2026-12-31",
         reason="Artwork change at the packaging site (fictional)", status="planned", notified_on="", authority_reference="",
         notes=""),
    dict(market_action_id="MA03", product_id="P15", country="SE", kind="withdrawal", effective_on="2027-06-30",
         reason="Portfolio review (fictional)", status="planned", notified_on="", authority_reference="", notes=""),
]
NATIONAL_RULES = [
    dict(country=c, authority=a, portal="", reporting_format="", notice_months="", legal_source="", verified_by="",
         verified_on="", notes="Authority only: notice period, portal and source to be entered and verified by Regulatory Affairs.")
    for c, a in sorted(NCA.items()) if c not in ("CH", "EU")
]

CRISIS_ACTIONS = [
    dict(action_id="CA01", name="Respiratory season 2026 (fictional)", action_type="public health emergency",
         legal_basis="Regulation (EU) 2022/123, Articles 9 and 10", reference="EMA/MSSG/2026/014 (fictional)",
         launched_on="2026-11-09", reporting_start_month="2026-12", product_group_ids="G15", atc_codes="", routes="",
         rehearsal="N", closed_on=""),
]
CRISIS_DEADLINES = [
    dict(action_id="CA01", deadline_id="D1", what="Availability and supply data in ESMP", due_utc="2026-11-13T09:00Z",
         repeat_days=7, source_reference="EMA/MSSG/2026/014 (fictional), section 3", owner_role="SPP coordinator"),
    dict(action_id="CA01", deadline_id="D2", what="Demand and supply forecast, December 2026 to May 2027",
         due_utc="2026-11-27T16:00Z", repeat_days="", source_reference="EMA/MSSG/2026/014 (fictional), section 4",
         owner_role="SPP coordinator"),
]
CRISIS_SUBMISSIONS = [
    dict(action_id="CA01", deadline_id="D1", submitted_utc="2026-11-12T14:30Z", submitted_by="P. Costa",
         what_sent="Availability, marketing status and manufacturing data for G15 (fictional)"),
]

RISK_EVENTS = [
    ("RE01", "Typhoon warning, Zhejiang coast", "natural disaster", "CN", "Hangzhou", "", "2026-11-25", "2026-12-10", "medium", "news", "watching", "Fictional. Plants may close for a few days."),
    ("RE02", "Import alert on Hyderabad Synthon Unit III", "regulatory action", "IN", "Hyderabad", "S13", "2026-11-10", "2027-05-10", "high", "authority", "active", "Fictional. No EU release of material from this site until the alert is lifted."),
    ("RE03", "Port congestion, Rotterdam", "logistics", "NL", "", "", "2026-11-15", "2026-12-15", "low", "logistics partner", "watching", "Fictional. Inbound containers delayed by about two weeks."),
    ("RE04", "Power outage, Brno industrial park", "other", "CZ", "Brno", "S01", "2026-03-02", "2026-03-04", "medium", "site", "closed", "Fictional. Resolved; no supply impact."),
]

# ---------------------------------------------------------------- supplier documents (step 49)
# Certificates and agreements per external site (fictional references). Planted: S11's GMP certificate
# expires on 31 Dec 2026 (within 60 days of the assessment date), S31's expired on 30 Sep 2026, S13 has
# no quality agreement, S30 (logistics) holds a GDP certificate instead of a GMP one.
def supplier_documents():
    rows = []
    for i, s in enumerate(x for x in SITES if x[5] != "own"):
        sid, rel = s[0], s[5]
        cert = "GDP certificate" if rel == "3PL" else "GMP certificate"
        valid = {"S11": "2026-12-31", "S31": "2026-09-30"}.get(sid, f"{2027 + i % 3}-{(i % 12) + 1:02d}-15")
        rows.append(dict(site_id=sid, doc_type=cert, reference=f"{cert.split()[0]}-{sid}-{2024 + i % 3}", issued_on=f"{2024 + i % 3}-{(i % 12) + 1:02d}-15",
                         valid_until=valid, issued_by="national inspectorate (fictional)", note=""))
        if sid != "S13":
            rows.append(dict(site_id=sid, doc_type="quality agreement", reference=f"QA-{sid}", issued_on="2025-01-10",
                             valid_until="", issued_by="Alpenrose Quality Assurance", note="valid until terminated"))
    return rows

# ---------------------------------------------------------------- deliveries (step 51)
# What customers ordered and what was delivered, per product group, country and month, from the market
# data (ordered = own units). Its own random generator, so no existing number changes. Planted: G01
# delivered short during its sea-freight shortage (Oct-Nov 2025) and again in the last two months;
# G12 has delivered short for the last four months.
def deliveries(market):
    rng = random.Random(51)
    rows = []
    for r in market:
        ordered = r["own_units"]
        if not ordered or r["country"] not in EU27 + EEA_NON_EU:
            continue
        g, m = r["product_group_id"], r["month"]
        fill = rng.uniform(0.975, 1.0)
        if g == "G01" and m in ("2025-10", "2025-11", MONTHS[-2], MONTHS[-1]):
            fill = rng.uniform(0.70, 0.80)
        if g == "G12" and m in MONTHS[-4:]:
            fill = rng.uniform(0.82, 0.90)
        delivered = int(ordered * fill)
        on_time = int(delivered * rng.uniform(0.90, 0.99))
        rows.append(dict(product_group_id=g, country=r["country"], month=m, ordered_units=ordered,
                         delivered_units=delivered, on_time_units=on_time, backorder_units=ordered - delivered))
    return rows

# ---------------------------------------------------------------- write
def write(name, rows, fields=None):
    OUT.mkdir(exist_ok=True)
    fields = fields or list(rows[0].keys())
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    return name, fields, rows

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--union-list", required=True); a = ap.parse_args()
    union = load_union_list(a.union_list)
    market = market_rows()
    cust, chan = customers_and_channels()
    tables = []
    tables.append(write("legal_entities.csv", [dict(entity_id=e[0], name=e[1], role=e[2], country=e[3], address=e[4],
        ispoc_name=ISPOC[0] if e[0] == "E02" else "", ispoc_email=ISPOC[1] if e[0] == "E02" else "", ispoc_phone=ISPOC[2] if e[0] == "E02" else "") for e in ENTITIES]))
    tables.append(write("product_groups.csv", [dict(product_group_id=g, inn=i["inn"], pharmaceutical_form=i["form"], atc=i["atc"],
        routes="; ".join(i["routes"]), scenario=i["scenario"]) for g, i in GROUPS.items()]))
    tables.append(write("products.csv", [dict(product_id=p[0], product_group_id=p[1], rim_product_code=f"RIM-{p[0]}", trade_name=p[2],
        inn=GROUPS[p[1]]["inn"], atc=GROUPS[p[1]]["atc"], pharmaceutical_form=GROUPS[p[1]]["form"], strength=p[3],
        routes="; ".join(GROUPS[p[1]]["routes"]), therapeutic_indication=INDICATION[p[1]], ma_procedure=p[4], ma_numbers=p[5],
        member_states_involved="; ".join(p[6]), markets="; ".join(sorted(p[7].keys())),
        legal_status_by_country="; ".join(f"{c}:{s}" for c, s in sorted(p[7].items())),
        mah_entity_id="E01" if p[1] == "G18" else "E02") for p in [(q[0], q[1], q[2], q[3], q[4], q[5], q[6], q[7]) for q in PRODUCTS]]))
    packs = []
    for p in PRODUCTS:
        for c, s in sorted(p[7].items()):
            for size, unit in PACKS[GROUPS[p[1]]["kind"]]:
                packs.append(dict(product_id=p[0], country=c, pack_size=size, unit=pack_unit(p[1], unit, size)))
    tables.append(write("pack_sizes.csv", packs))
    tables.append(write("sites.csv", [dict(site_id=s[0], name=s[1], city=s[2], country=s[3], role=s[4], relationship=s[5], gmp_status=s[6]) for s in SITES]))
    tables.append(write("site_aliases.csv", [dict(site_id=s, alias=a_, used_in=u) for s, a_, u in SITE_ALIASES]))
    tables.append(write("supplier_contacts.csv", supplier_contacts()))
    tables.append(write("supplier_documents.csv", supplier_documents()))
    tables.append(write("sub_tier_sources.csv", [dict(site_id=t[0], material=t[1], input=t[2], input_type=t[3], source_name=t[4],
        source_city=t[5], source_country=t[6], single_source="Y" if t[7] else "N", confirmed_on=t[8]) for t in SUB_TIER]))
    tables.append(write("supply_links.csv", [dict(product_group_id=l[0], step_code=l[1], material=l[2], site_id=l[3], volume_share_pct=l[4],
        approval_status=l[5], active="Y" if l[6] else "N", activation_time_days=l[7]) for l in SUPPLY]))
    tables.append(write("key_inputs.csv", [dict(product_group_id=k[0], material=k[1], input_type=k[2], supplier_site_id=k[3],
        single_source="Y" if k[4] else "N") for k in KEY_INPUTS]))
    tables.append(write("vulnerabilities.csv", [dict(vulnerability_id=v[0], product_group_id=v[1], site_ref=v[2], step_code=v[3], type=v[4],
        description=v[5], identified_on=v[6], mitigation=v[7], status=v[8]) for v in VULNS]))
    tables.append(write("shortage_events.csv", [dict(event_id=e[0], product_group_id=e[1], start_date=e[2], end_date=e[3], status=e[4],
        root_cause_code=e[5], point_in_supply_chain_code=e[6], mitigation_codes="; ".join(e[7]), notes=e[9]) for e in EVENTS]))
    notes = []
    for e in EVENTS:
        for k, a_ in enumerate(e[8]):
            d = dt.date.fromisoformat(e[2]) - dt.timedelta(days=14 - k)
            notes.append(dict(notification_id=f"{e[0]}-{k+1}", event_id=e[0], authority=NCA[a_], country=a_, notified_on=d.isoformat(),
                              authority_reference=""))
    tables.append(write("shortage_notifications.csv", notes))
    tables.append(write("market_volumes.csv", market))
    tables.append(write("deliveries.csv", deliveries(market)))
    tables.append(write("national_critical_lists.csv", [dict(list_name=l[0], country=l[1], version=l[2], atc=l[3], substance=l[4], routes=l[5]) for l in NATIONAL_LISTS]))
    tables.append(write("crisis_list_info.csv", [dict(product_group_id=c[0], crisis_list=c[1], production_capacity=c[2], supply_capacity=c[3],
        alternative_fp_sites=c[4], alternative_api_sites=c[5], minimum_stock_level=c[6]) for c in CRISIS]))
    tables.append(write("procedures.csv", [dict(procedure_id=p[0], title=p[1], doc_ref=p[2], scope=p[3]) for p in PROCEDURES]))
    meas = []
    for g in GROUPS:
        if g in ("G17", "G18"): continue
        low = g in ("G03", "G20", "G21")
        for code in ("M-01", "M-02", "M-03", "M-04"):
            desc, proc = "", ""
            if not low:
                if code == "M-01": desc = M01_TEXT.get(g, "")
                else: proc = {"M-02": "PR01", "M-03": "PR02", "M-04": "PR03"}[code]
            if g == "G04" and code == "M-02": proc = ""   # completeness trap
            meas.append(dict(product_group_id=g, measure_code=code, in_place="Y", description=desc, procedure_id=proc))
    tables.append(write("management_measures.csv", meas))
    tables.append(write("data_gaps.csv", [dict(product_group_id=d[0], field_id=d[1], justification=d[2], qualitative_risk=d[3]) for d in DATA_GAPS]))
    tables.append(write("signoffs.csv", [dict(product_group_id=s[0], section=s[1], owner_role=s[2], user=s[3], signed_at=s[4]) for s in SIGNOFFS]))
    tables.append(write("customers.csv", cust))
    tables.append(write("sales_channels.csv", chan))
    stock = []
    for g, sh in SHARE.items():
        recent = [r for r in market if r["product_group_id"] == g and r["month"] in MONTHS[-3:] and r["country"] in EU27 + EEA_NON_EU]
        demand = sum(r["own_units"] for r in recent) / 3
        if demand == 0: continue
        cover = {"G01": 0.6, "G12": 1.1, "G09": 1.4}.get(g, round(random.uniform(2.0, 4.5), 1))
        target = 3 if GROUPS[g]["kind"] != "oral" else 2
        stock.append(dict(product_group_id=g, location_site_id="S30", as_of=AS_OF.isoformat(), on_hand_units=int(demand * cover),
                          avg_monthly_demand_units=int(demand), months_of_cover=cover, safety_stock_target_months=target))
    tables.append(write("stock_positions.csv", stock))
    tables.append(write("supply_plan.csv", supply_plan(stock)))
    tables.append(write("risk_events.csv", [dict(event_id=e[0], title=e[1], kind=e[2], country=e[3], city=e[4], site_ids=e[5],
        starts_on=e[6], expected_end=e[7], severity=e[8], source=e[9], status=e[10], notes=e[11]) for e in RISK_EVENTS]))
    tables.append(write("market_actions.csv", MARKET_ACTIONS))
    tables.append(write("national_notification_rules.csv", NATIONAL_RULES))
    tables.append(write("crisis_actions.csv", CRISIS_ACTIONS))
    tables.append(write("crisis_deadlines.csv", CRISIS_DEADLINES))
    tables.append(write("crisis_submissions.csv", CRISIS_SUBMISSIONS))
    tables.append(write("erp_material_map.csv", [dict(erp_material=e[0], erp_description=e[1], rim_product_code=e[2]) for e in ERP_MAP]))
    write_samples()
    key = answer_key(union, market)
    fields = list(key[2].keys())
    tables.append(write("expected_results.csv", key, fields))
    # verify intended outcomes
    bad = [(r["product_group_id"], r.get("final_class"), INTENDED.get(r["product_group_id"])) for r in key
           if r["in_scope"] == "Y" and r["final_class"] != INTENDED[r["product_group_id"]]]
    assert not bad, f"Scenario mismatch: {bad}"
    # workbook
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    for name, fields, rows in tables:
        ws = wb.create_sheet(name.replace(".csv", "")[:31]); ws.append(fields)
        for c in ws[1]: c.font = Font(bold=True)
        for r in rows: ws.append([r.get(f, "") for f in fields])
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col[:200]) + 2))
    wb.save(OUT / "alpenrose_dataset.xlsx")
    print(f"Wrote {len(tables)} tables; {len(market)} market rows; all {len(INTENDED)} in-scope scenarios match.")

if __name__ == "__main__":
    main()
