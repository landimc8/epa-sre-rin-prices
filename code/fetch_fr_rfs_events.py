"""
Download every EPA Federal Register document about the Renewable Fuel Standard (2010 -> today),
label each one by its title, and save the table.

Output:  data/raw/fr_rfs_documents.csv   one row per document, with a `category` column

No API key is needed. Run it from anywhere:
    python code/fetch_fr_rfs_events.py              download everything again (needs internet)
    python code/fetch_fr_rfs_events.py --offline    re-label the saved documents (no internet; use after editing RULES)

The weekly counts are built in 02_build_weekly.py, on the same weeks as the RIN prices.

Origin: drafted with Claude (Anthropic); the category rules were built from the document titles and
corrected after a title-by-title review by the author (E15 rules and E15 waivers are not RFS actions).
"""
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

BASE = "https://www.federalregister.gov/api/v1/documents.json"
START = "2010-01-01"
OUT = Path(__file__).resolve().parents[1] / "data" / "raw"      # relative to the project, wherever you run from

SEARCH_TERMS = [
    '"renewable fuel standard"',
    '"renewable identification number"',
    '"small refinery" exemption',
    '"renewable volume obligation"',
]

FIELDS = [
    "document_number", "publication_date", "type", "title", "action",
    "abstract", "html_url", "cfr_references",
]


def fetch_term(term: str) -> list[dict]:
    """Fetch every EPA document matching one search term, following pagination."""
    params = {
        "conditions[term]": term,
        "conditions[agencies][]": "environmental-protection-agency",
        "conditions[publication_date][gte]": START,
        "per_page": 1000,
        "order": "oldest",
        "fields[]": FIELDS,
    }
    rows, url = [], BASE
    while url:
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        payload = r.json()
        rows.extend(payload.get("results", []))
        url = payload.get("next_page_url")  # already carries the query string
        params = None
        time.sleep(0.5)  # be polite to the API
    print(f"{term:45s} -> {len(rows)} documents")
    return rows


# Ordered rules: the first match wins. Built from the actual document titles.
RULES = [
    ("off_topic", r"light-duty vehicle|fuel economy label|tier 3|cross-state air pollution|landfill"
                  r"|hydrofluorocarbon|ozone|endangerment finding|reformulated gasoline|transmix"
                  r"|delay of effective date|heavy-duty|medium-duty|storage vessel|oil and natural gas sector"
                  r"|multi-pollutant|tsca|ocean acidification"
                  r"|regulation to mitigate the misfueling|clean air act waiver application"),   # E15 rules and E15 waivers are not RFS actions
    # Extensions of RFS compliance / reporting deadlines move when RINs must be retired, so they are policy news, not admin
    ("compliance_deadline", r"^(?!.*waiver).*extension of .*compliance.*deadline"),   # a waiver that also extends a deadline stays "waiver"
    ("admin", r"confidential business information|unified agenda|information collection|reporting deadline"
              r"|attest engagement|forms and procedures|webinar|workshop|science advisory board|peer review"
              r"|triennial report|virtual meeting|section 610 review|periodic reviews"),
    ("litigation", r"consent decree|settlement agreement"),
    ("sre", r"small refiner|exemption"),
    # Rules that SET the volumes keep this label even when the title also mentions a waiver
    ("volumes", r"standards for 20\d\d|annual rules|standards for the renewable fuel standard program|set rule"),
    ("waiver", r"waiver"),
    ("volumes", r"\d{4} renewable fuel standards|cellulosic biofuel standard|volume|\brvo"),
    ("program_rule", r"point of obligation|reconsideration of regulation of fuels and fuel additives: changes to renewable fuel standard"),
    ("pathway", r"supplemental determination|data availability concerning renewable fuels"
                r"|greenhouse gas emissions attributable|lifecycle greenhouse|allocating greenhouse gas"
                r"|pathway|petition|separation"),
    ("program_rule", r"modifications to (the )?renewable fuel standard|changes to renewable fuel standard"
                     r"|quality assurance program|rin market|point of obligation|renewables enhancement"
                     r"|biogas regulatory reform|biointermediate|regulatory streamlining|anti-backsliding"),
]
RELEVANT = ["volumes", "sre", "waiver", "pathway", "program_rule", "litigation", "compliance_deadline", "other_rfs"]


def categorize(title: str) -> str:
    t = (title or "").lower()
    for label, pattern in RULES:
        if re.search(pattern, t):
            return label
    return "other_rfs"


def label_and_save(df: pd.DataFrame) -> None:
    """Label the documents and save the table. Needs no network."""
    df = df.copy()
    df["publication_date"] = pd.to_datetime(df["publication_date"])
    df["category"] = df["title"].apply(categorize)
    df["doc_type"] = df["type"].map(
        {"Rule": "final_rule", "Proposed Rule": "proposed_rule", "Notice": "notice"}
    ).fillna("other_type")
    df = df.sort_values("publication_date", kind="stable")   # stable: documents of the same day keep their order
    df.to_csv(OUT / "fr_rfs_documents.csv", index=False)
    print(f"\nUnique documents: {len(df)}")
    print(df["category"].value_counts(), "\n")
    print(df["doc_type"].value_counts(), "\n")

    leftovers = df[df["category"] == "other_rfs"]
    if len(leftovers):
        print("Still unclassified (check these):")
        print(leftovers[["publication_date", "title"]].to_string(max_colwidth=110), "\n")
    relevant = df["category"].isin(RELEVANT).sum()
    print(f"Policy-relevant documents: {relevant} (dropped {len(df) - relevant} admin/off-topic)")
    print(f"Saved {OUT / 'fr_rfs_documents.csv'}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if "--offline" in sys.argv:
        df = pd.read_csv(OUT / "fr_rfs_documents.csv")          # re-label what is already on disk
    else:
        docs = []
        for term in SEARCH_TERMS:
            docs.extend(fetch_term(term))
        df = pd.DataFrame(docs).drop_duplicates("document_number")
    label_and_save(df)


if __name__ == "__main__":
    main()
