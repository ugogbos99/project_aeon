# How To Use the VSG Assistant

This tool answers questions about the [HPE Aruba Networking Validated Solution
Guide (VSG)](https://arubanetworking.hpe.com/techdocs/VSG/) by reading the
site live: it discovers page URLs from `sitemap.xml`, picks the pages most
relevant to your question, fetches just those over HTTP, and ranks the
result in memory. Nothing is downloaded in bulk or cached to disk — every
question triggers a fresh, targeted read of the live site.

## 1. Prerequisites

- Python 3.9+
- Internet access to `arubanetworking.hpe.com` (needed for every question,
  since content is fetched live rather than downloaded up front)

## 2. Install

```bash
cd project_aeon
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Ask questions

**One-off question:**

```bash
python -m vsg_assistant.cli ask "How do I design a campus wireless deployment?"
```

Example output:

```
$ python -m vsg_assistant.cli ask "What design considerations does the campus design guide cover?"
Discovered 480 VSG page URLs
Top matches for: "What design considerations does the campus design guide cover?"

- Campus Design (https://arubanetworking.hpe.com/techdocs/VSG/docs/010-campus-design/esp-campus-design-000/)
  This guide is intended to help IT professionals understand the following design
  considerations for a campus environment: Hardware selection, Software selection,
  Topology, High availability, Scalability, Application performance, Security...
```

Each result shows the source page title, a link back to the original VSG page,
and a relevant excerpt — so you can click through for the full detail. Behind
the scenes, only the small set of pages matching your question's keywords are
fetched — not the whole site.

**Interactive chat session** (keeps asking until you type `exit` or `quit`):

```bash
python -m vsg_assistant.cli chat
```

Example session:

```
$ python -m vsg_assistant.cli chat
Discovered 480 VSG page URLs
VSG assistant ready. Type a question (or 'exit').

> What are the volumes in the VSG program?
Top matches for: "What are the volumes in the VSG program?"
- About the Validated Solution Guide Program (https://arubanetworking.hpe.com/techdocs/VSG/)
  ... Design: Determine the solution design to meet a set of requirements. Deploy: ...

> exit
```

In a chat session, the list of page URLs is discovered once at startup and
reused for every question; each question still fetches its own relevant
pages fresh from the live site.

## 4. (Optional) Enable LLM-generated answers

By default, answers are extractive: the tool returns the most relevant
excerpts and their source links, with no external API calls required.

To get a synthesized, natural-language answer (still grounded only in the
live-fetched VSG excerpts, with citations), set an OpenAI API key before
asking:

```bash
export OPENAI_API_KEY="sk-..."
# optional: override the default model (gpt-4o-mini)
export VSG_LLM_MODEL="gpt-4o-mini"

python -m vsg_assistant.cli ask "How do I migrate from a legacy campus architecture?"
```

If `OPENAI_API_KEY` is not set, or the `openai` package isn't installed, the
tool automatically falls back to the extractive answer mode above.

## 5. Troubleshooting

- **"I couldn't find anything relevant..."** — try rephrasing the question
  with terms closer to the VSG's section names (e.g. "campus design",
  "SD-Branch deploy") so the keyword-based page selection can find good
  candidate pages.
- **0 pages fetched / 403 errors** — the site may be temporarily blocking
  automated requests from your network; wait and retry, or run the tool from
  a different network/machine.
- **Slow first answer** — the very first question in a session discovers the
  full sitemap (URLs only, not content); subsequent questions in the same
  `chat` session reuse that list.
