import io
import os
import re
import tarfile
import urllib.request
import arxiv
import pandas as pd

# Regex patterns covering common JWST / LRD survey naming conventions
LRD_PATTERNS = [
    r"\b(?:LRD|lrd)[-\s_]?\d+[a-zA-Z0-9\-]*\b",
    r"\b(?:CEERS|JADES|UNCOVER|GLASS|RUBIES|COSMOS|PRIMER|SMACS|MACS|A2744|Abell\s?2744|EGS|UDS|GOODS-[NS]|GND|GSD)[-\s_](?:[A-Z]{1,4}[-\s_])?\d+(?:[\.\-]\d+)?[a-zA-Z]?\b",
    r"\b(?:ID|Source)[-\s_]?\d{4,7}\b",  # Common catalog IDs in LRD sample tables
]

COMPILED_PATTERNS = [re.compile(p) for p in LRD_PATTERNS]


def extract_text_from_arxiv_source(result: arxiv.Result) -> str:
    """Downloads the arXiv source tarball and extracts all .tex content."""
    arxiv_id = result.get_short_id()
    src_url = f"https://arxiv.org/e-print/{arxiv_id}"
    req = urllib.request.Request(src_url, headers={"User-Agent": "Mozilla/5.0"})

    with urllib.request.urlopen(req, timeout=20) as response:
        raw_bytes = response.read()

    tex_chunks = []
    try:
        with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:*") as tar:
            for member in tar.getmembers():
                if member.isfile() and member.name.endswith(".tex"):
                    f = tar.extractfile(member)
                    if f:
                        tex_chunks.append(f.read().decode("utf-8", errors="ignore"))
    except tarfile.ReadError:
        # Sometimes single-file submissions are plain gzipped or raw .tex
        tex_chunks.append(raw_bytes.decode("utf-8", errors="ignore"))

    return "\n".join(tex_chunks)


def extract_lrd_names(text: str) -> list[str]:
    """Finds unique LRD/galaxy catalog identifiers in the paper text."""
    # Remove LaTeX comments
    clean_text = re.sub(r"(?<!\\)%.*", "", text)

    found = set()
    for pattern in COMPILED_PATTERNS:
        for match in pattern.findall(clean_text):
            cleaned = re.sub(r"\s+", "-", match.strip())
            found.add(cleaned)

    return sorted(found)


def fetch_papers_and_lrds(
    existing_papers_csv="Tool Files/reviewPapers.csv",
    output_csv="New_LRD_Papers.csv",
    max_results=20,
):
    try:
        existing_df = pd.read_csv(existing_papers_csv)
        known_titles = set(existing_df["Title"].str.lower().str.strip())
    except Exception:
        known_titles = set()

    # Refined query specifically targeting Little Red Dots
    query = (
        'cat:astro-ph.GA AND (abs:"little red dot" OR abs:"little red dots" OR abs:"LRDs") '
        'AND (abs:"black hole" OR abs:"AGN" OR abs:"quasar" OR abs:"JWST")'
    )

    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
    )

    client = arxiv.Client()
    records = []

    for result in client.results(search):
        title_clean = result.title.strip()
        if title_clean.lower() in known_titles:
            continue

        arxiv_id = result.get_short_id()
        print(f"Processing {arxiv_id}: {title_clean}")

        try:
            tex_content = extract_text_from_arxiv_source(result)
            lrd_names = extract_lrd_names(tex_content)
        except Exception as e:
            print(f"  [Warning] Could not parse source for {arxiv_id}: {e}")
            lrd_names = []

        records.append(
            {
                "ArXiv_ID": arxiv_id,
                "Title": title_clean,
                "Published": result.published.strftime("%Y-%m-%d"),
                "PDF_URL": result.pdf_url,
                "LRD_Count": len(lrd_names),
                "LRD_Names": "; ".join(lrd_names),
            }
        )

    df = pd.DataFrame(records)
    df.to_csv(output_csv, index=False)
    print(f"\nSaved {len(df)} papers to {output_csv}")
    return df


if __name__ == "__main__":
    fetch_papers_and_lrds(max_results=15)