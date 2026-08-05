import asyncio
from playwright.async_api import async_playwright
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import random
import re
from tqdm import tqdm

def extract_salary(text: str) -> str:
    pattern = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?(?:\s*/\s*(hr|hour|year))?"
    match = re.search(pattern, text)
    return match.group(0) if match else ""

# ============================================================
# EXPERIENCE KEYWORDS FOR FRESHERS
# ============================================================
EXPERIENCE_KEYWORDS = [
    "fresher", "intern", "internship", "entry level",
    "0-1 years", "1-2 years", "0-2 years", "graduate",
    "trainee", "junior", "associate"
]

def has_experience_keyword(text: str) -> bool:
    if not text:
        return False
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in EXPERIENCE_KEYWORDS)

async def human_like_scroll(page, times=3):
    for _ in range(times):
        await page.mouse.wheel(0, 2500)
        await asyncio.sleep(random.uniform(1, 2))

async def scrape_job_detail(browser, job_url, idx, total):
    salary, all_text = "", ""
    try:
        page = await browser.new_page()
        await page.goto(job_url, wait_until='domcontentloaded')
        await asyncio.sleep(random.uniform(1.5, 3))
        await human_like_scroll(page, times=2)
        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")
        desc_el = soup.select_one("div.show-more-less-html__markup")
        if desc_el:
            all_text = desc_el.get_text(separator=" ", strip=True)
            salary = extract_salary(all_text)
        await page.close()
    except Exception as e:
        print(f"\n  ⚠️ Failed to scrape {job_url}: {e}")
    return salary, all_text

async def scrape_linkedin(role: str, location: str, max_jobs: int = 15, time_filter: str = "r86400"):
    """Scrape LinkedIn with time filter"""
    results = []
    semaphore = asyncio.Semaphore(3)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox'
            ]
        )
        
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            viewport={'width': 1920, 'height': 1080},
            locale='en-US',
            timezone_id='America/New_York'
        )
        
        page = await context.new_page()
        
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
        """)

        # Use the time_filter parameter for f_TPR
        url = f"https://www.linkedin.com/jobs/search/?keywords={role.replace(' ', '%20')}&location={location.replace(' ', '%20')}&f_TPR={time_filter}"
        await page.goto(url, wait_until='domcontentloaded')
        await asyncio.sleep(random.uniform(3, 5))
        
        page_content = await page.content()
        if "Ray ID" in page_content or "Additional Verification Required" in page_content:
            print(f"\n  ⚠️ LinkedIn Cloudflare detected! Waiting...")
            await asyncio.sleep(15)
        
        await human_like_scroll(page, times=3)

        try:
            await page.wait_for_selector("ul.jobs-search__results-list li", timeout=15000)
            cards = await page.query_selector_all("ul.jobs-search__results-list li")
        except:
            try:
                await page.wait_for_selector("div[data-job-id]", timeout=10000)
                cards = await page.query_selector_all("div[data-job-id]")
            except:
                try:
                    await page.wait_for_selector("li[data-occludable-job-id]", timeout=8000)
                    cards = await page.query_selector_all("li[data-occludable-job-id]")
                except:
                    print(f"\n  ⚠️ No LinkedIn job cards found")
                    cards = []

        print(f"\n  📊 Found {len(cards)} LinkedIn job cards")
        cards = cards[:max_jobs]

        job_entries = []
        
        extract_pbar = tqdm(
            total=len(cards),
            desc="  📋 Extracting entries",
            position=2,
            leave=False,
            bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
        )

        for card in cards:
            try:
                title_el = await card.query_selector("h3.base-search-card__title")
                company_el = await card.query_selector("h4.base-search-card__subtitle")
                location_el = await card.query_selector("span.job-search-card__location")
                link_el = await card.query_selector("a.base-card__full-link")

                job_url = ""
                if link_el:
                    job_url = await link_el.get_attribute("href")
                    if job_url:
                        job_url = urljoin("https://www.linkedin.com", job_url.split("?")[0])

                title = (await title_el.inner_text()).strip() if title_el else ""
                is_fresher_title = has_experience_keyword(title)
                
                job_entries.append({
                    "Job Title": title,
                    "Company": (await company_el.inner_text()).strip() if company_el else "",
                    "Location": (await location_el.inner_text()).strip() if location_el else "",
                    "URL": job_url,
                    "Salary Extracted": "",
                    "Experience Level": "Unknown",
                    "All Text": "",
                    "Source": "LinkedIn",
                    "_is_fresher_title": is_fresher_title
                })
            except Exception as e:
                print(f"\n  ⚠️ Error extracting job: {e}")
            
            extract_pbar.update(1)

        extract_pbar.close()

        detail_pbar = tqdm(
            total=len(job_entries),
            desc="  🔍 Fetching details",
            position=2,
            leave=False,
            bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
        )

        async def fetch_details(job):
            if job["URL"]:
                async with semaphore:
                    idx = job_entries.index(job) if job in job_entries else 0
                    total = len(job_entries)
                    salary, all_text = await scrape_job_detail(browser, job["URL"], idx, total)
                    job["Salary Extracted"] = salary
                    job["All Text"] = all_text[:500]
                    
                    is_fresher_desc = has_experience_keyword(all_text)
                    is_fresher_title = job.get("_is_fresher_title", False)
                    
                    if is_fresher_title or is_fresher_desc:
                        job["Experience Level"] = "Fresher/Entry Level"
                    elif "senior" in (job["Job Title"] + " " + all_text).lower():
                        job["Experience Level"] = "Senior (Skip)"
                    else:
                        job["Experience Level"] = "Mid Level (Check)"
            detail_pbar.update(1)
            return job

        tasks = [fetch_details(job) for job in job_entries]
        results = await asyncio.gather(*tasks)
        detail_pbar.close()

        await browser.close()
    
    fresher_jobs = [j for j in results if j.get("Experience Level") == "Fresher/Entry Level"]
    
    if not fresher_jobs:
        print("  ⚠️ No fresher-specific jobs found, returning all results")
        return results
    
    return fresher_jobs




























# import asyncio
# from playwright.async_api import async_playwright
# from urllib.parse import urljoin
# from bs4 import BeautifulSoup
# import random
# import re
# from tqdm import tqdm

# def extract_salary(text: str) -> str:
#     pattern = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?(?:\s*/\s*(hr|hour|year))?"
#     match = re.search(pattern, text)
#     return match.group(0) if match else ""

# # ============================================================
# # EXPERIENCE KEYWORDS FOR FRESHERS
# # ============================================================
# EXPERIENCE_KEYWORDS = [
#     "fresher", "intern", "internship", "entry level",
#     "0-1 years", "1-2 years", "0-2 years", "graduate",
#     "trainee", "junior", "associate"
# ]

# def has_experience_keyword(text: str) -> bool:
#     """Check if job text contains experience keywords"""
#     if not text:
#         return False
#     text_lower = text.lower()
#     return any(keyword in text_lower for keyword in EXPERIENCE_KEYWORDS)

# async def human_like_scroll(page, times=3):
#     """Scroll a few times to load more job cards."""
#     for _ in range(times):
#         await page.mouse.wheel(0, 2500)
#         await asyncio.sleep(random.uniform(1, 2))

# async def scrape_job_detail(browser, job_url, idx, total):
#     """Open a job URL and scrape full text (and optional salary)."""
#     salary, all_text = "", ""
#     try:
#         page = await browser.new_page()
#         await page.goto(job_url)
#         await asyncio.sleep(random.uniform(1.5, 3))
#         await human_like_scroll(page, times=2)
#         html = await page.content()
#         soup = BeautifulSoup(html, "html.parser")
#         desc_el = soup.select_one("div.show-more-less-html__markup")
#         if desc_el:
#             all_text = desc_el.get_text(separator=" ", strip=True)
#             salary = extract_salary(all_text)
#         await page.close()
#     except Exception as e:
#         print(f"\n  ⚠️ Failed to scrape {job_url}: {e}")
#     return salary, all_text

# async def scrape_linkedin(role: str, location: str, max_jobs: int = 20):
#     """Scrape LinkedIn for job info including direct job URL."""
#     results = []
#     semaphore = asyncio.Semaphore(5)

#     async with async_playwright() as p:
#         browser = await p.chromium.launch(headless=True)
#         page = await browser.new_page()

#         url = f"https://www.linkedin.com/jobs/search/?keywords={role.replace(' ', '%20')}&location={location.replace(' ', '%20')}&f_TPR=r259200"  # Last 3 days
#         await page.goto(url)
#         await asyncio.sleep(random.uniform(2, 4))
#         await human_like_scroll(page, times=3)

#         # Try multiple selectors for LinkedIn jobs
#         try:
#             await page.wait_for_selector("ul.jobs-search__results-list li", timeout=15000)
#             cards = await page.query_selector_all("ul.jobs-search__results-list li")
#         except:
#             try:
#                 await page.wait_for_selector("div[data-job-id]", timeout=10000)
#                 cards = await page.query_selector_all("div[data-job-id]")
#             except:
#                 try:
#                     await page.wait_for_selector("li[data-occludable-job-id]", timeout=8000)
#                     cards = await page.query_selector_all("li[data-occludable-job-id]")
#                 except:
#                     print(f"\n  ⚠️ No LinkedIn job cards found")
#                     cards = []

#         print(f"\n  📊 Found {len(cards)} LinkedIn job cards")
#         cards = cards[:max_jobs]

#         job_entries = []
        
#         # Progress bar for extracting job entries
#         extract_pbar = tqdm(
#             total=len(cards),
#             desc="  📋 Extracting entries",
#             position=2,
#             leave=False,
#             bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#         )

#         for card in cards:
#             try:
#                 title_el = await card.query_selector("h3.base-search-card__title")
#                 company_el = await card.query_selector("h4.base-search-card__subtitle")
#                 location_el = await card.query_selector("span.job-search-card__location")
#                 link_el = await card.query_selector("a.base-card__full-link")

#                 job_url = ""
#                 if link_el:
#                     job_url = await link_el.get_attribute("href")
#                     if job_url:
#                         job_url = urljoin("https://www.linkedin.com", job_url.split("?")[0])

#                 title = (await title_el.inner_text()).strip() if title_el else ""
                
#                 # Check if it's fresher-friendly from title
#                 is_fresher_title = has_experience_keyword(title)
                
#                 job_entries.append({
#                     "Job Title": title,
#                     "Company": (await company_el.inner_text()).strip() if company_el else "",
#                     "Location": (await location_el.inner_text()).strip() if location_el else "",
#                     "URL": job_url,
#                     "Salary Extracted": "",
#                     "Experience Level": "Unknown",
#                     "All Text": "",
#                     "Source": "LinkedIn",
#                     "_is_fresher_title": is_fresher_title
#                 })
#             except Exception as e:
#                 print(f"\n  ⚠️ Error extracting job: {e}")
            
#             extract_pbar.update(1)

#         extract_pbar.close()

#         # Progress bar for fetching details
#         detail_pbar = tqdm(
#             total=len(job_entries),
#             desc="  🔍 Fetching details",
#             position=2,
#             leave=False,
#             bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#         )

#         async def fetch_details(job):
#             if job["URL"]:
#                 async with semaphore:
#                     idx = job_entries.index(job) if job in job_entries else 0
#                     total = len(job_entries)
#                     salary, all_text = await scrape_job_detail(browser, job["URL"], idx, total)
#                     job["Salary Extracted"] = salary
#                     job["All Text"] = all_text[:500]
                    
#                     # Check if it's fresher-friendly from description
#                     is_fresher_desc = has_experience_keyword(all_text)
#                     is_fresher_title = job.get("_is_fresher_title", False)
                    
#                     if is_fresher_title or is_fresher_desc:
#                         job["Experience Level"] = "Fresher/Entry Level"
#                     elif "senior" in (job["Job Title"] + " " + all_text).lower():
#                         job["Experience Level"] = "Senior (Skip)"
#                     else:
#                         job["Experience Level"] = "Mid Level (Check)"
#             detail_pbar.update(1)
#             return job

#         tasks = [fetch_details(job) for job in job_entries]
#         results = await asyncio.gather(*tasks)
#         detail_pbar.close()

#         await browser.close()
    
#     # Filter to fresher-friendly jobs only
#     fresher_jobs = [j for j in results if j.get("Experience Level") == "Fresher/Entry Level"]
    
#     # If no fresher jobs found, return all results (but user should filter)
#     if not fresher_jobs:
#         print("  ⚠️ No fresher-specific jobs found, returning all results")
#         return results
    
#     return fresher_jobs

# # Example usage
# if __name__ == "__main__":
#     async def main():
#         jobs = await scrape_linkedin("Data Analyst", "Bengaluru", max_jobs=10)
#         for job in jobs:
#             print(job["Job Title"], "-", job["Company"], "-", job["Experience Level"])
#     asyncio.run(main())