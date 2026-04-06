from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx


@dataclass
class PubMedRecord:
    pmid: str
    title: str
    journal: str | None
    pubdate: str | None
    authors: list[str]
    doi: str | None
    url: str
    abstract: str | None = None


def _rate_sleep(last_ts: float, qps: float) -> float:
    if qps <= 0:
        return time.time()
    min_interval = 1.0 / qps
    now = time.time()
    dt = now - last_ts
    if dt < min_interval:
        time.sleep(min_interval - dt)
    return time.time()


def search_pmids(query: str, retmax: int, years: int, tool: str, email: str, qps: float) -> list[str]:
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    params = {
        "db": "pubmed",
        "term": query,
        "retmode": "json",
        "retmax": str(retmax),
        "sort": "relevance",
        "tool": tool,
    }
    if email:
        params["email"] = email

    if years and years > 0:
        params["mindate"] = str(datetime.now().year - years)
        params["maxdate"] = str(datetime.now().year)
        params["datetype"] = "pdat"

    last = 0.0
    last = _rate_sleep(last, qps)
    with httpx.Client(timeout=30.0) as client:
        r = client.get(base, params=params)
        r.raise_for_status()
        data = r.json()

    ids = data.get("esearchresult", {}).get("idlist", []) or []
    return [str(x) for x in ids]


def fetch_abstracts(pmids: list[str], tool: str, email: str, qps: float) -> dict[str, str]:
    """Fetch PubMed abstracts via efetch XML and return pmid->abstract text.

    This is best-effort; many records do not have an abstract.
    """

    if not pmids:
        return {}

    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
        "tool": tool,
    }
    if email:
        params["email"] = email

    last = 0.0
    last = _rate_sleep(last, qps)
    with httpx.Client(timeout=60.0) as client:
        r = client.get(base, params=params)
        r.raise_for_status()
        xml_text = r.text

    import xml.etree.ElementTree as ET

    out: dict[str, str] = {}

    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return out

    # PubmedArticleSet/PubmedArticle
    for art in root.findall(".//PubmedArticle"):
        pmid_el = art.find(".//MedlineCitation/PMID")
        if pmid_el is None or not (pmid_el.text or "").strip():
            continue
        pmid = (pmid_el.text or "").strip()

        abs_el = art.find(".//Article/Abstract")
        if abs_el is None:
            continue

        parts: list[str] = []
        for at in abs_el.findall("AbstractText"):
            seg = (at.text or "").strip()
            label = (at.attrib.get("Label") or "").strip()
            if not seg:
                continue
            if label:
                parts.append(f"{label}: {seg}")
            else:
                parts.append(seg)

        if parts:
            out[pmid] = "\n".join(parts).strip()

    return out


def fetch_summaries(pmids: list[str], tool: str, email: str, qps: float) -> list[PubMedRecord]:
    if not pmids:
        return []
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json",
        "tool": tool,
    }
    if email:
        params["email"] = email

    last = 0.0
    last = _rate_sleep(last, qps)
    with httpx.Client(timeout=30.0) as client:
        r = client.get(base, params=params)
        r.raise_for_status()
        data = r.json()

    result = data.get("result", {}) or {}
    out: list[PubMedRecord] = []
    for pmid in pmids:
        item: dict[str, Any] = result.get(pmid) or {}
        title = (item.get("title") or "").strip().rstrip(".")
        journal = item.get("fulljournalname") or item.get("source")
        pubdate = item.get("pubdate")
        authors = [a.get("name") for a in (item.get("authors") or []) if a.get("name")]

        doi = None
        for aid in item.get("articleids") or []:
            if aid.get("idtype") == "doi":
                doi = aid.get("value")
                break

        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        out.append(
            PubMedRecord(
                pmid=str(pmid),
                title=title,
                journal=str(journal) if journal else None,
                pubdate=str(pubdate) if pubdate else None,
                authors=authors,
                doi=str(doi) if doi else None,
                url=url,
            )
        )

    return out
