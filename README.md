# paper-research

`paper-research` is a local Model Context Protocol (MCP) server for academic paper discovery.

It wraps `paper-search-mcp` and adds software-engineering-friendly search sources:

- OpenAlex
- DBLP
- Semantic Scholar
- arXiv
- PubMed
- bioRxiv
- medRxiv
- Google Scholar

## Install

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
```

## Run

```bash
.venv/bin/python -m paper_research.server
```

The server uses MCP stdio transport.

## Codex MCP Config

```json
{
  "mcpServers": {
    "research_paper_search": {
      "command": "/absolute/path/to/paper-research/.venv/bin/python",
      "args": [
        "-m",
        "paper_research.server"
      ]
    }
  }
}
```

## Tools

Search tools:

- `search_openalex`
- `search_dblp`
- `search_semantic_scholar`
- `search_arxiv`
- `search_pubmed`
- `search_biorxiv`
- `search_medrxiv`
- `search_google_scholar`

Download/read tools from `paper-search-mcp`:

- `download_arxiv`
- `download_pubmed`
- `download_biorxiv`
- `download_medrxiv`
- `read_arxiv_paper`
- `read_pubmed_paper`
- `read_biorxiv_paper`
- `read_medrxiv_paper`

## API Keys

OpenAlex and DBLP do not require API keys.

Semantic Scholar can run without a key, but anonymous requests are heavily rate-limited. To improve reliability:

```bash
export SEMANTIC_SCHOLAR_API_KEY="your-key"
```

## Example Queries

Ask your MCP-capable agent:

```text
Search DBLP, OpenAlex, and Semantic Scholar for papers about
"large language models software engineering" from 2020 to 2026.
```

```text
Find software testing papers related to LLMs. Prefer DBLP and OpenAlex,
then use Semantic Scholar for citation counts and summaries.
```
