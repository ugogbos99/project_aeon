# project_aeon

## VSG Assistant

A tool that crawls the [HPE Aruba Networking Validated Solution Guide (VSG)](https://arubanetworking.hpe.com/techdocs/VSG/)
documentation site (using its `sitemap.xml` to discover every page and section,
falling back to following in-page links if needed), indexes the content
locally, and answers natural-language questions about it with source links.

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Usage

See [HOW_TO_USE.md](HOW_TO_USE.md) for a detailed walkthrough.

```bash
# 1. Download all pages of the VSG site (only needs to be re-run to refresh content)
python -m vsg_assistant.cli crawl

# 2. Build the local search index from the downloaded pages
python -m vsg_assistant.cli index

# 3. Ask a question
python -m vsg_assistant.cli ask "How do I design a campus wireless deployment?"

# or start an interactive session
python -m vsg_assistant.cli chat
```

Answering works fully offline/locally via TF-IDF retrieval over the crawled
content. If an `OPENAI_API_KEY` environment variable is set, retrieved
passages are additionally sent to an LLM to produce a synthesized,
cited natural-language answer (set `VSG_LLM_MODEL` to override the default
model).

### Project layout

- `vsg_assistant/crawler.py` – discovers and downloads every page under
  `techdocs/VSG` (design, deploy, migrate, companion guides, resources, etc.)
- `vsg_assistant/indexer.py` – chunks page text and builds a TF-IDF search index
- `vsg_assistant/qa.py` – retrieves relevant chunks and answers questions
- `vsg_assistant/cli.py` – command-line entry point
- `data/` – downloaded pages and the generated index (git-ignored)

