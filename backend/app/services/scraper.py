# TDNET robots.txt findings (checked 2026-03-18):
# -----------------------------------------------
# User-agent: *
# Disallow: /
#
# TDNET disallows all crawling for all user agents.
# This scraper is intended for personal/research use only.
# Requests are rate-limited with polite delays to minimise server impact.

import asyncio
import re
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

import httpx
from bs4 import BeautifulSoup


@dataclass
class TdnetDisclosure:
    doc_id: str
    stock_code: str
    stock_name: str
    title: str
    pdf_url: str
    disclosed_at: datetime


TDNET_BASE_URL = "https://www.release.tdnet.info/inbs"
REQUEST_DELAY_SECONDS = 1.0
USER_AGENT = "TDNETSummarizer/1.0 (personal use)"
MAX_RETRIES = 3

JST = timezone(timedelta(hours=9))


def parse_disclosure_list(html: str) -> list[TdnetDisclosure]:
    """Parse TDNET disclosure list HTML and extract disclosure metadata.

    TDNET uses a table with id="main-list-table". Each <tr> contains <td> cells
    with classes: kjTime, kjCode, kjName, kjTitle (with an <a> linking to the PDF).
    Rows alternate between oddnew-* and evennew-* CSS class prefixes.
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[TdnetDisclosure] = []

    table = soup.find("table", id="main-list-table")
    if not table:
        return results

    today = datetime.now(JST).date()

    for row in table.find_all("tr"):
        time_td = row.find("td", class_="kjTime")
        code_td = row.find("td", class_="kjCode")
        name_td = row.find("td", class_="kjName")
        title_td = row.find("td", class_="kjTitle")

        if not all([time_td, code_td, name_td, title_td]):
            continue

        link = title_td.find("a")
        if not link or not link.get("href"):
            continue

        pdf_href = link["href"]
        # Extract doc_id from PDF filename like "140120260318500001.pdf"
        doc_id_match = re.match(r"^(\d+)\.pdf$", pdf_href)
        if not doc_id_match:
            continue
        doc_id = doc_id_match.group(1)

        # Build full PDF URL
        pdf_url = f"{TDNET_BASE_URL}/{pdf_href}"

        # Parse time
        time_str = time_td.get_text(strip=True)
        try:
            hour, minute = int(time_str[:2]), int(time_str[3:5])
            disclosed_at = datetime(
                today.year, today.month, today.day,
                hour, minute, tzinfo=JST,
            )
        except (ValueError, IndexError):
            disclosed_at = datetime(
                today.year, today.month, today.day, tzinfo=JST,
            )

        results.append(TdnetDisclosure(
            doc_id=doc_id,
            stock_code=code_td.get_text(strip=True),
            stock_name=name_td.get_text(strip=True),
            title=link.get_text(strip=True),
            pdf_url=pdf_url,
            disclosed_at=disclosed_at,
        ))

    return results


async def fetch_disclosure_list(date_str: str | None = None) -> list[TdnetDisclosure]:
    """Fetch all disclosure pages from TDNET for the given date."""
    target_date = date_str or _today_str()
    all_disclosures: list[TdnetDisclosure] = []
    page = 1

    while True:
        url = f"{TDNET_BASE_URL}/I_list_{page:03d}_{target_date}.html"

        for attempt in range(MAX_RETRIES):
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.get(url, headers={"User-Agent": USER_AGENT})
                    if response.status_code == 404:
                        return all_disclosures
                    response.raise_for_status()
                break
            except httpx.HTTPError:
                if attempt == MAX_RETRIES - 1:
                    raise
                await asyncio.sleep(2 ** attempt)

        page_results = parse_disclosure_list(response.text)
        if not page_results:
            break

        all_disclosures.extend(page_results)
        page += 1
        await asyncio.sleep(REQUEST_DELAY_SECONDS)  # polite delay between pages

    return all_disclosures


async def fetch_pdf(pdf_url: str) -> bytes:
    """Download a PDF from TDNET with polite delay."""
    await asyncio.sleep(REQUEST_DELAY_SECONDS)

    async with httpx.AsyncClient() as client:
        response = await client.get(pdf_url, headers={"User-Agent": USER_AGENT})
        response.raise_for_status()

    return response.content


def _today_str() -> str:
    return datetime.now(JST).strftime("%Y%m%d")
