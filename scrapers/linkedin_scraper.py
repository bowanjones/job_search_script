import asyncio
from playwright.async_api import async_playwright
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import random
import re

def extract_salary(text: str) -> str:
    pattern = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?(?:\s*/\s*(hr|hour|year))?"
    match = re.search(pattern, text)
    return match.group(0) if match else ""

async def human_like_scroll(page, times=3):
    """Scroll a few times to load more job cards."""
    for _ in range(times):
        await page.mouse.wheel(0, 2500)
        await asyncio.sleep(random.uniform(1, 2))

async def scrape_job_detail(browser, job_url):
    """Open a job URL and scrape full text (and optional salary)."""
    salary, all_text = "", ""
    try:
        page = await browser.new_page()
        await page.goto(job_url)
        await asyncio.sleep(random.uniform(1.5, 3))
        # Scroll to ensure full description loads
        await human_like_scroll(page, times=2)
        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")
        desc_el = soup.select_one("div.show-more-less-html__markup")
        if desc_el:
            all_text = desc_el.get_text(separator=" ", strip=True)
            salary = extract_salary(all_text)
        await page.close()
    except Exception as e:
        print(f"⚠️ Failed to scrape {job_url}: {e}")
    return salary, all_text

async def scrape_linkedin(role: str, location: str, max_jobs: int = 50):
    results = []
    semaphore = asyncio.Semaphore(5)  # limit concurrent job detail pages

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        url = f"https://www.linkedin.com/jobs/search/?keywords={role.replace(' ', '%20')}&location={location.replace(' ', '%20')}&f_TPR=r86400"
        await page.goto(url)
        await asyncio.sleep(random.uniform(2, 4))
        await human_like_scroll(page, times=3)

        cards = await page.query_selector_all("ul.jobs-search__results-list li")
        print(f"✅ Found {len(cards)} LinkedIn job cards")
        cards = cards[:max_jobs]  # limit for speed

        job_entries = []
        for card in cards:
            title_el = await card.query_selector("h3.base-search-card__title")
            company_el = await card.query_selector("h4.base-search-card__subtitle")
            location_el = await card.query_selector("span.job-search-card__location")
            link_el = await card.query_selector("a.base-card__full-link")

            job_url = ""
            if link_el:
                job_url = await link_el.get_attribute("href")
                job_url = urljoin("https://www.linkedin.com", job_url.split("?")[0])

            job_entries.append({
                "Job Title": (await title_el.inner_text()).strip() if title_el else "",
                "Company": (await company_el.inner_text()).strip() if company_el else "",
                "Location": (await location_el.inner_text()).strip() if location_el else "",
                "URL": job_url,
                "Salary Extracted": "",
                "All Text": "",
                "Source": "LinkedIn"
            })

        async def fetch_details(job):
            if job["URL"]:
                async with semaphore:
                    salary, all_text = await scrape_job_detail(browser, job["URL"])
                    job["Salary Extracted"] = salary
                    job["All Text"] = all_text
            return job

        tasks = [fetch_details(job) for job in job_entries]
        results = await asyncio.gather(*tasks)

        await browser.close()

    return results

# Example usage
if __name__ == "__main__":
    async def main():
        jobs = await scrape_linkedin("Data Engineer", "Austin, TX", max_jobs=20)
        for job in jobs:
            print(job["Job Title"], "-", job["URL"], "-", job["Salary Extracted"][:20], "...")  # preview salary text
    asyncio.run(main())
