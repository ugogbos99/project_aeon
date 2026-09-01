# project_aeon

## VSG Assistant

A tool that answers natural-language questions about the [HPE Aruba Networking
Validated Solution Guide (VSG)](https://arubanetworking.hpe.com/techdocs/VSG/)
documentation site by reading it live: it discovers page URLs from the site's
`sitemap.xml` (falling back to following in-page links if needed), fetches
only the handful of pages relevant to each question over HTTP, and ranks
them with an in-memory index. The site is never downloaded or indexed in
bulk, and nothing is persisted to disk.

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Usage

See [HOW_TO_USE.md](HOW_TO_USE.md) for a detailed walkthrough.

```bash
# Ask a one-off question (fetches only the relevant pages, live)
python -m vsg_assistant.cli ask "How do I design a campus wireless deployment?"

# or start an interactive session
python -m vsg_assistant.cli chat
```

Retrieval works over the live site via keyword-based page selection plus
TF-IDF ranking of the fetched content — no local copy of the site is kept.
If an `OPENAI_API_KEY` environment variable is set, retrieved passages are
additionally sent to an LLM to produce a synthesized, cited natural-language
answer (set `VSG_LLM_MODEL` to override the default model).

### Project layout

- `vsg_assistant/crawler.py` – discovers page URLs under `techdocs/VSG` via
  `sitemap.xml` and fetches individual pages live, on demand
- `vsg_assistant/indexer.py` – chunks fetched page text and builds an
  in-memory TF-IDF index
- `vsg_assistant/qa.py` – picks candidate pages for a question, fetches them,
  ranks the results, and answers questions
- `vsg_assistant/cli.py` – command-line entry point

