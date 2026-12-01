import arxiv
import pandas as pd

columnNames = ["Paper"]

def fetch_new_papers(existing_papers_csv="Tool Files/reviewPapers.csv", max_results=50):
    # Load existing papers to avoid re-processing
    try:
        existing_df = pd.read_csv(existing_papers_csv)
        known_titles = set(existing_df["Title"].str.lower().str.strip())
    except Exception:
        known_titles = set()

    # Query arXiv for recent high-z SMBH/quasar papers
    search = arxiv.Search(
        query='cat:astro-ph.GA AND (abs:"black hole" OR abs:"quasar" OR abs:"AGN") AND (abs:"z > 4" OR abs:"JWST" OR abs:"high-redshift")',
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate
    )

    client = arxiv.Client()
    new_papers = []

    for result in client.results(search):
        clean_title = result.title.lower().strip()
        if clean_title not in known_titles:
            new_papers.append({
                "arxiv_id": result.get_short_id(),
                "title": result.title,
                "published": result.published.strftime("%Y-%m-%d"),
                "abstract": result.summary,
                "pdf_url": result.pdf_url
            })

    return pd.DataFrame(new_papers)

# Example usage
papers_df = fetch_new_papers()
print(f"Found {len(papers_df)} new candidate papers.")
print(papers_df)

papers_df.to_csv("New Paper.csv", index=False)
