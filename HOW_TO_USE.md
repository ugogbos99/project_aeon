# How To Use the VSG Assistant

This tool downloads the entire [HPE Aruba Networking Validated Solution Guide (VSG)](https://arubanetworking.hpe.com/techdocs/VSG/)
site, indexes it locally, and lets you ask questions about its contents from
the command line.

## 1. Prerequisites

- Python 3.9+
- Internet access to `arubanetworking.hpe.com` (needed only for the `crawl` step)

## 2. Install

```bash
cd project_aeon
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Download the documentation

This step visits every page of the VSG site (Design, Deploy, Migrate, Companion
Guides, Resources, etc.) and saves the text content locally under `data/pages/`.

```bash
python -m vsg_assistant.cli crawl
```

Options:

| Flag | Purpose |
|---|---|
| `--max-pages N` | Limit how many pages to download (default: 2000) |
| `--refresh` | Re-download pages even if they're already cached locally |

This step only needs to be repeated when you want to refresh the content
(e.g. the guide has been updated). Already-downloaded pages are skipped on
subsequent runs unless `--refresh` is passed.

## 4. Build the search index

Turns the downloaded pages into a local TF-IDF search index used to find
relevant content for a question.

```bash
python -m vsg_assistant.cli index
```

Re-run this any time you re-crawl with new/updated content.

## 5. Ask questions

**One-off question:**

```bash
python -m vsg_assistant.cli ask "How do I design a campus wireless deployment?"
```

Example output:

```
$ python -m vsg_assistant.cli ask "What design considerations does the campus design guide cover?"
Top matches for: "What design considerations does the campus design guide cover?"

- Campus Design (https://arubanetworking.hpe.com/techdocs/VSG/docs/010-campus-design/esp-campus-design-000/)
  This guide is intended to help IT professionals understand the following design
  considerations for a campus environment: Hardware selection, Software selection,
  Topology, High availability, Scalability, Application performance, Security...
```

Each result shows the source page title, a link back to the original VSG page,
and a relevant excerpt — so you can click through for the full detail.

**Interactive chat session** (keeps asking until you type `exit` or `quit`):

```bash
python -m vsg_assistant.cli chat
```

Example session:

```
$ python -m vsg_assistant.cli chat
VSG assistant ready. Type a question (or 'exit').

> What are the volumes in the VSG program?
Top matches for: "What are the volumes in the VSG program?"
- About the Validated Solution Guide Program (https://arubanetworking.hpe.com/techdocs/VSG/)
  ... Design: Determine the solution design to meet a set of requirements. Deploy: ...

> exit
```

Each answer lists the source page title and URL so you can click through to
the original documentation for full detail.

## 6. (Optional) Enable LLM-generated answers

By default, answers are extractive: the tool returns the most relevant
excerpts and their source links, with no external API calls required.

To get a synthesized, natural-language answer (still grounded only in the
retrieved VSG excerpts, with citations), set an OpenAI API key before asking:

```bash
export OPENAI_API_KEY="sk-..."
# optional: override the default model (gpt-4o-mini)
export VSG_LLM_MODEL="gpt-4o-mini"

python -m vsg_assistant.cli ask "How do I migrate from a legacy campus architecture?"
```

If `OPENAI_API_KEY` is not set, or the `openai` package isn't installed, the
tool automatically falls back to the extractive answer mode above.

## 7. Typical first-time workflow

Run everything in one line — pick the variant that matches the output you want:

**Option A — Interactive chat (default, recommended for exploring the docs):**

```bash
source .venv/bin/activate && python -m vsg_assistant.cli crawl && python -m vsg_assistant.cli index && python -m vsg_assistant.cli chat
```

**Option B — One-off question, extractive excerpts (no API key, fully local):**

```bash
source .venv/bin/activate && python -m vsg_assistant.cli crawl && python -m vsg_assistant.cli index && python -m vsg_assistant.cli ask "How do I design a campus wireless deployment?"
```

**Option C — One-off question, LLM-synthesized answer with citations (requires `OPENAI_API_KEY`):**

```bash
source .venv/bin/activate && export OPENAI_API_KEY="sk-..." && python -m vsg_assistant.cli crawl && python -m vsg_assistant.cli index && python -m vsg_assistant.cli ask "How do I design a campus wireless deployment?"
```

`crawl` and `index` only need to be re-run when you want to refresh the
content, so on subsequent runs you can drop them and just run the `ask`/`chat`
step on its own.

## 8. Troubleshooting

- **`RuntimeError: No crawled pages found`** when running `index` — run
  `crawl` first.
- **Crawl fetches 0 pages / 403 errors** — the site may be temporarily
  blocking automated requests from your network; wait and retry, or run the
  crawl from a different network/machine.
- **Stale answers after the guide is updated** — re-run `crawl --refresh`
  followed by `index`.
