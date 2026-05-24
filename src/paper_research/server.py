#!/usr/bin/env python3
"""MCP server for paper search across preprint and SE-friendly scholarly APIs."""

from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from mcp.server.fastmcp import FastMCP
from paper_search_mcp.server import (
    download_arxiv,
    download_biorxiv,
    download_medrxiv,
    download_pubmed,
    read_arxiv_paper,
    read_biorxiv_paper,
    read_medrxiv_paper,
    read_pubmed_paper,
    search_arxiv,
    search_biorxiv,
    search_google_scholar,
    search_medrxiv,
    search_pubmed,
)


mcp = FastMCP("research_paper_search_server")


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 30) -> dict[str, Any]:
    request = Request(
        url,
        headers={
            "User-Agent": "paper-research-mcp/0.1 (mailto:research@example.com)",
            **(headers or {}),
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body[:500]}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error: {exc}") from exc


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    doi = doi.strip().lower()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)


def openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, indexes in inverted_index.items():
        for index in indexes:
            positions.append((index, word))
    return " ".join(word for _, word in sorted(positions))


def year_filter(from_year: int | None, to_year: int | None) -> str:
    filters = []
    if from_year:
        filters.append(f"from_publication_date:{from_year}-01-01")
    if to_year:
        filters.append(f"to_publication_date:{to_year}-12-31")
    return ",".join(filters)


def source_result(
    *,
    title: str = "",
    abstract: str = "",
    authors: str = "",
    year: str = "",
    venue: str = "",
    doi: str = "",
    url: str = "",
    source: str,
    source_ids: dict[str, str] | None = None,
    citation_count: str = "",
    open_access_pdf: str = "",
    tldr: str = "",
) -> dict[str, Any]:
    return {
        "title": title,
        "abstract": abstract,
        "authors": authors,
        "year": year,
        "venue": venue,
        "doi": normalize_doi(doi),
        "url": url,
        "source": source,
        "source_ids": source_ids or {},
        "citation_count": citation_count,
        "open_access_pdf": open_access_pdf,
        "tldr": tldr,
    }


@mcp.tool()
async def search_openalex(
    query: str,
    max_results: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
) -> list[dict[str, Any]]:
    """Search scholarly works from OpenAlex."""
    params = {
        "search": query,
        "per-page": str(max_results),
        "sort": "relevance_score:desc",
    }
    filters = year_filter(from_year, to_year)
    if filters:
        params["filter"] = filters

    data = http_get_json("https://api.openalex.org/works?" + urlencode(params))
    results: list[dict[str, Any]] = []
    for item in data.get("results", []):
        authors = "; ".join(
            authorship.get("author", {}).get("display_name", "")
            for authorship in item.get("authorships", [])
            if authorship.get("author", {}).get("display_name")
        )
        location = item.get("primary_location") or {}
        venue_source = location.get("source") or {}
        best_oa = item.get("best_oa_location") or {}
        results.append(
            source_result(
                title=item.get("title") or "",
                abstract=openalex_abstract(item.get("abstract_inverted_index")),
                authors=authors,
                year=str(item.get("publication_year") or ""),
                venue=venue_source.get("display_name") or "",
                doi=item.get("doi") or "",
                url=item.get("id") or "",
                source="openalex",
                source_ids={"openalex": item.get("id") or ""},
                citation_count=str(item.get("cited_by_count") or ""),
                open_access_pdf=best_oa.get("pdf_url") or "",
            )
        )
    return results


@mcp.tool()
async def search_dblp(
    query: str,
    max_results: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
) -> list[dict[str, Any]]:
    """Search computer science publications from DBLP."""
    params = {"q": query, "format": "json", "h": str(max_results)}
    data = http_get_json("https://dblp.org/search/publ/api?" + urlencode(params))
    hits = data.get("result", {}).get("hits", {}).get("hit", [])
    results: list[dict[str, Any]] = []
    for hit in hits:
        info = hit.get("info", {})
        year = str(info.get("year") or "")
        if from_year and year.isdigit() and int(year) < from_year:
            continue
        if to_year and year.isdigit() and int(year) > to_year:
            continue
        authors_data = info.get("authors", {}).get("author", [])
        if isinstance(authors_data, dict):
            authors_data = [authors_data]
        authors = "; ".join(author.get("text", "") for author in authors_data if author.get("text"))
        results.append(
            source_result(
                title=re.sub(r"<[^>]+>", "", info.get("title") or ""),
                authors=authors,
                year=year,
                venue=info.get("venue") or "",
                doi=info.get("doi") or "",
                url=info.get("ee") or info.get("url") or "",
                source="dblp",
                source_ids={"dblp": info.get("key") or ""},
            )
        )
    return results


@mcp.tool()
async def search_semantic_scholar(
    query: str,
    max_results: int = 10,
    from_year: int | None = None,
    to_year: int | None = None,
) -> list[dict[str, Any]]:
    """Search papers from Semantic Scholar Graph API."""
    fields = ",".join(
        [
            "title",
            "abstract",
            "year",
            "venue",
            "authors",
            "externalIds",
            "url",
            "citationCount",
            "openAccessPdf",
            "tldr",
        ]
    )
    params = {"query": query, "limit": str(max_results), "fields": fields}
    if from_year or to_year:
        params["year"] = f"{from_year or ''}-{to_year or ''}"
    headers = {}
    if os.environ.get("SEMANTIC_SCHOLAR_API_KEY"):
        headers["x-api-key"] = os.environ["SEMANTIC_SCHOLAR_API_KEY"]

    data = http_get_json("https://api.semanticscholar.org/graph/v1/paper/search?" + urlencode(params), headers=headers)
    results: list[dict[str, Any]] = []
    for item in data.get("data", []):
        external_ids = item.get("externalIds") or {}
        authors = "; ".join(author.get("name", "") for author in item.get("authors", []) if author.get("name"))
        open_access = item.get("openAccessPdf") or {}
        tldr = item.get("tldr") or {}
        source_ids = {"semantic_scholar": item.get("paperId") or ""}
        if external_ids.get("ArXiv"):
            source_ids["arxiv"] = external_ids["ArXiv"]
        results.append(
            source_result(
                title=item.get("title") or "",
                abstract=item.get("abstract") or "",
                authors=authors,
                year=str(item.get("year") or ""),
                venue=item.get("venue") or "",
                doi=external_ids.get("DOI") or "",
                url=item.get("url") or "",
                source="semantic_scholar",
                source_ids=source_ids,
                citation_count=str(item.get("citationCount") or ""),
                open_access_pdf=open_access.get("url") or "",
                tldr=tldr.get("text") or "",
            )
        )
    return results


for tool in [
    search_arxiv,
    search_pubmed,
    search_biorxiv,
    search_medrxiv,
    search_google_scholar,
    download_arxiv,
    download_pubmed,
    download_biorxiv,
    download_medrxiv,
    read_arxiv_paper,
    read_pubmed_paper,
    read_biorxiv_paper,
    read_medrxiv_paper,
]:
    mcp.tool()(tool)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
