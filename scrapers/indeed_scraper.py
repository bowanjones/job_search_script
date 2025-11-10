import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin

def extract_salary(text: str) -> str:
    """Extracts salary info from text, including ranges and hourly/yearly rates."""
    pattern = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?(?:\s*/\s*(hr|hour|year))?"
    match = re.search(pattern, text)
    return match.group(0) if match else ""

async def scrape_indeed(role: str, location: str, max_pages: int = 1):
    """Scrape Indeed for job info including direct job URL."""
    results = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, slow_mo=50)
        page = await browser.new_page()

        for page_num in range(max_pages):
            start = page_num * 10
            date_posted_days = 1
            url = (
                f"https://www.indeed.com/jobs?"
                f"q={role.replace(' ', '+')}&l={location.replace(' ', '+')}&fromage={date_posted_days}&start={start}"
            )
            await page.goto(url)

            try:
                await page.wait_for_selector("div.job_seen_beacon", timeout=10000)
            except:
                print("⚠️ Timeout waiting for job cards — page may have blocked or redirected")
                continue

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select("div.job_seen_beacon")
            print(f"Found {len(cards)} job cards on page {page_num + 1}")

            for card in cards:
                title_el = card.select_one("h2.jobTitle span")
                company_el = card.select_one("span[data-testid='company-name']")
                location_el = card.select_one("div[data-testid='text-location']")
                link_el = card.select_one("a.jcs-JobTitle")
                all_text = card.get_text(separator=" ", strip=True)

                # Extract job URL
                job_url = ""
                if link_el and link_el.get("href"):
                    job_url = urljoin("https://www.indeed.com", link_el["href"].split("?")[0])

                results.append({
                    "Job Title": title_el.text.strip() if title_el else "",
                    "Company": company_el.text.strip() if company_el else "",
                    "Location": location_el.text.strip() if location_el else "",
                    "Salary Extracted": extract_salary(all_text),
                    "URL": job_url,
                    "Source": "Indeed",
                    "All Text": all_text
                })

        await browser.close()

    return results
