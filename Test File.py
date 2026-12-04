import io
import re
import tarfile
import urllib.request
import pandas as pd

# Matches standard JWST / LRD identifiers (e.g., Abell2744-QSO1, UNCOVER-20466, JADES-GS-z11-0, CEERS-1019, LRD-1)
LRD_PATTERNS = [
    r"\b(?:LRD|lrd)[-\s_]?\d+[a-zA-Z0-9\-]*\b",
    r"\b(?:Abell\s?2744|A2744|CEERS|JADES|UNCOVER|GLASS|RUBIES|COSMOS|PRIMER|SMACS|MACS|EGS|UDS|GOODS-[NS]|GND|GSD)[-\s_](?:[A-Z]{1,4}[-\s_])?[a-zA-Z0-9\-\.]+\b",
    r"\b(?:ID|Source)[-\s_]?\d{4,7}\b",
]
COMPILED_PATTERNS = [re.compile(p) for p in LRD_PATTERNS]

# Exclude false positives like years (e.g., ID-2024) or survey names without IDs
IGNORE_EXACT = {"GOODS-N", "GOODS-S", "COSMOS-Web", "JWST-NIRSpec", "JWST-MIRI"}


def extract_lrd_names_from_text(text: str) -> list[str]:
    # Strip LaTeX comments and normalize whitespace/math dashes
    clean = re.sub(r"(?<!\\)%.*", "", text)
    clean = clean.replace("$-$", "-").replace("~", " ")

    found = set()
    for pattern in COMPILED_PATTERNS:
        for match in pattern.findall(clean):
            name = re.sub(r"\s+", "-", match.strip(".,;:()[]{}$"))
            # Skip bare 4-digit years like 2024, 2025, 2026
            if re.search(r"-(?:19|20)\d{2}$", name):
                continue
            if name not in IGNORE_EXACT and len(name) >= 4:
                found.add(name)
    return sorted(found)


def fetch_tex_source(arxiv_id: str) -> str:
    """Downloads the arXiv .tar.gz source and concatenates all .tex files."""
    # Strip version suffix if needed, though e-print handles both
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


def add_lrd_column_to_existing_csv(
    input_csv="New Paper.csv",
    output_csv="New Paper.csv",
    only_lrd_papers=True,
):
    df = pd.read_csv(input_csv)

    lrd_col = []
    for idx, row in df.iterrows():
        arxiv_id = str(row.iloc[0]).strip()
        title = str(row.iloc[1])
        abstract = str(row.iloc[3])

        # Check if paper is actually about LRDs before downloading source
        combined_meta = f"{title} {abstract}".lower()
        is_lrd_paper = ("little red dot" in combined_meta) or bool(
            re.search(r"\blrds?\b", combined_meta)
        )

        if only_lrd_papers and not is_lrd_paper:
            lrd_col.append("")
            continue

        print(f"Fetching LaTeX source for {arxiv_id}...")
        names = set(extract_lrd_names_from_text(f"{title}\n{abstract}"))

        try:
            tex = fetch_tex_source(arxiv_id)
            names.update(extract_lrd_names_from_text(tex))
        except Exception as e:
            print(f"  Could not fetch source for {arxiv_id}: {e}")

        lrd_col.append("; ".join(sorted(names)))

    df["LRD_Names"] = lrd_col
    df.to_csv(output_csv, index=False)
    print(f"Updated {output_csv} with LRD_Names column.")
    return df


if __name__ == "__main__":
    add_lrd_column_to_existing_csv("New Paper.csv", "New Paper.csv")