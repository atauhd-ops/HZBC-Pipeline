import io
import re
import tarfile
import urllib.request
import arxiv
import pandas as pd

# Strict regex patterns that require actual catalog numbers/designations (no prose words like "COSMOS-and")
LRD_PATTERNS = [
    # Direct LRD labels: LRD-1, LRD 12a, lrd_04
    r"\b(?:LRD|lrd)[-\s_]?\d+[a-zA-Z0-9\-]*\b",
    # Survey + optional subfield + numeric/QSO/z ID:
    # e.g. A2744-QSO1, Abell2744-QSO1, UNCOVER-20466, UNCOVER-A1, JADES-GS-z11-0, CEERS-1019, RUBIES-EGS-12345
    r"\b(?:Abell\s?2744|A2744|CEERS|JADES|UNCOVER|GLASS|RUBIES|COSMOS|PRIMER|SMACS|MACS|EGS|UDS|GOODS-[NS]|GND|GSD)"
    r"[-\s_](?:[A-Z]{1,3}[-\s_])?(?:QSO\d+|z\d+(?:[\.\-]\d+)?|[A-Z]\d+|\d{3,8}[a-zA-Z]?)\b",
    # Generic catalog IDs in tables: ID-171973, Source-840065
    r"\b(?:ID|Source)[-\s_]?\d{4,8}\b",
    # Coordinate-based names: e.g. J132216.25+052446.3
    r"\bJ\d{6}(?:\.\d+)?[+-]\d{6}(?:\.\d+)?\b",
]
COMPILED_PATTERNS = [re.compile(p) for p in LRD_PATTERNS]

# Common instrument/survey false positives
IGNORE_EXACT = {
    "GOODS-N",
    "GOODS-S",
    "GTO-4540",
}


def extract_lrd_names_from_text(text: str) -> list[str]:
    """Extracts clean LRD/galaxy catalog identifiers from text or LaTeX source."""
    clean = re.sub(r"(?<!\\)%.*", "", text)  # Strip LaTeX comments
    clean = clean.replace("$-$", "-").replace("~", " ")

    found = set()
    for pattern in COMPILED_PATTERNS:
        for match in pattern.findall(clean):
            name = re.sub(r"\s+", "-", match.strip(".,;:()[]{}$"))
            # Exclude 4-digit years (e.g., ID-2024, COSMOS-2025)
            if re.search(r"-(?:19|20)\d{2}$", name):
                continue
            if name not in IGNORE_EXACT and len(name) >= 4:
                found.add(name)

    return sorted(found)


def fetch_tex_source(arxiv_id: str) -> str:
    """Downloads the arXiv .tar.gz source in memory and extracts all .tex text."""
    url = f"https://arxiv.org/e-print/{arxiv_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read()

    chunks = []
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tar:
            for member in tar.getmembers():
                if member.isfile() and member.name.endswith(".tex"):
                    f = tar.extractfile(member)
                    if f:
                        chunks.append(f.read().decode("utf-8", errors="ignore"))
    except tarfile.ReadError:
        chunks.append(raw.decode("utf-8", errors="ignore"))

    return "\n".join(chunks)


def build_lrd_papers_table(
    output_csv: str = "New Paper.csv",
    max_results: int = 50,
    only_lrd_papers: bool = True,
) -> pd.DataFrame:
    """Queries arXiv, extracts LRD object names from LaTeX source, and saves the CSV."""
    query = (
        'cat:astro-ph.GA AND (abs:"little red dot" OR abs:"little red dots" OR abs:"LRDs")'
    )

    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
    )

    client = arxiv.Client()
    rows = []

    for result in client.results(search):
        arxiv_id = result.get_short_id()
        title = " ".join(result.title.split())
        published = result.published.strftime("%Y-%m-%d")
        abstract = " ".join(result.summary.split())
        pdf_url = result.pdf_url

        # Check if the paper is genuinely about LRDs
        meta_lower = f"{title} {abstract}".lower()
        is_lrd = ("little red dot" in meta_lower) or bool(
            re.search(r"\blrds?\b", meta_lower)
        )

        if only_lrd_papers and not is_lrd:
            continue

        print(f"Fetching LaTeX source for {arxiv_id}...")
        names = set(extract_lrd_names_from_text(f"{title}\n{abstract}"))

        try:
            tex = fetch_tex_source(arxiv_id)
            names.update(extract_lrd_names_from_text(tex))
        except Exception as e:
            print(f"  Could not fetch source for {arxiv_id}: {e}")

        rows.append(
            {
                "arxiv_id": arxiv_id,
                "title": title,
                "published": published,
                "abstract": abstract,
                "pdf_url": pdf_url,
                "LRD_Names": "; ".join(sorted(names)),
            }
        )

    df = pd.DataFrame(
        rows,
        columns=["arxiv_id", "title", "published", "abstract", "pdf_url", "LRD_Names"],
    )
    df.to_csv(output_csv, index=False)
    print(f"\nSaved {len(df)} rows to {output_csv}")
    return df


if __name__ == "__main__":
    build_lrd_papers_table(output_csv="New Paper.csv", max_results=50, only_lrd_papers=True)