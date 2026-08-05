import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin
from tqdm import tqdm
import random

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

async def scrape_indeed(role: str, location: str, max_pages: int = 1, time_filter: float = 1):
    """Scrape Indeed with time filter (in days)"""
    results = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False, 
            slow_mo=100,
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

        page_pbar = tqdm(
            total=max_pages,
            desc="  📄 Indeed pages",
            position=2,
            leave=False,
            bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
        )

        for page_num in range(max_pages):
            start = page_num * 10
            # Use the time_filter parameter for fromage
            url = (
                f"https://www.indeed.com/jobs?"
                f"q={role.replace(' ', '+')}"
                f"&l={location.replace(' ', '+')}"
                f"&fromage={int(time_filter)}"
                f"&start={start}"
            )
            
            await page.goto(url, wait_until='domcontentloaded')
            await asyncio.sleep(random.uniform(2, 4))

            page_content = await page.content()
            if "Ray ID" in page_content or "Additional Verification Required" in page_content:
                print(f"\n  ⚠️ Cloudflare detected! Waiting...")
                await asyncio.sleep(10)
                continue

            try:
                await page.wait_for_selector("div.job_seen_beacon", timeout=15000)
            except:
                try:
                    await page.wait_for_selector("div[class*='job']", timeout=10000)
                except:
                    try:
                        await page.wait_for_selector("a.jcs-JobTitle", timeout=8000)
                    except:
                        print(f"\n  ⚠️ Timeout on page {page_num + 1}")
                        page_pbar.update(1)
                        continue

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            
            cards = soup.select("div.job_seen_beacon")
            if not cards:
                cards = soup.select("div[class*='job_seen_beacon']")
            
            job_pbar = tqdm(
                total=len(cards),
                desc=f"    📝 Page {page_num + 1} jobs",
                position=3,
                leave=False,
                bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
            )

            for card in cards:
                title_el = card.select_one("h2.jobTitle span")
                company_el = card.select_one("span[data-testid='company-name']")
                location_el = card.select_one("div[data-testid='text-location']")
                link_el = card.select_one("a.jcs-JobTitle")
                all_text = card.get_text(separator=" ", strip=True)

                job_url = ""
                if link_el and link_el.get("href"):
                    job_url = urljoin("https://www.indeed.com", link_el["href"].split("?")[0])

                title = title_el.text.strip() if title_el else ""
                is_fresher = has_experience_keyword(f"{title} {all_text}")
                
                experience_level = "Unknown"
                if is_fresher:
                    experience_level = "Fresher/Entry Level"
                elif "senior" in (title + " " + all_text).lower():
                    experience_level = "Senior (Skip)"
                else:
                    experience_level = "Mid Level (Check)"

                results.append({
                    "Job Title": title,
                    "Company": company_el.text.strip() if company_el else "",
                    "Location": location_el.text.strip() if location_el else "",
                    "Salary Extracted": extract_salary(all_text),
                    "URL": job_url,
                    "Source": "Indeed",
                    "Experience Level": experience_level,
                    "All Text": all_text[:500]
                })
                
                job_pbar.update(1)

            job_pbar.close()
            page_pbar.update(1)
            await asyncio.sleep(random.uniform(2, 5))

        page_pbar.close()
        await browser.close()

    fresher_jobs = [j for j in results if has_experience_keyword(j.get("Job Title", "") + " " + j.get("All Text", ""))]
    
    if not fresher_jobs:
        print("  ⚠️ No fresher-specific jobs found, returning all results")
        return results
    
    return fresher_jobs






# old 




# import asyncio
# from playwright.async_api import async_playwright
# from bs4 import BeautifulSoup
# import re
# from urllib.parse import urljoin
# from tqdm import tqdm

# def extract_salary(text: str) -> str:
#     """Extracts salary info from text, including ranges and hourly/yearly rates."""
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

# async def scrape_indeed(role: str, location: str, max_pages: int = 2):
#     """Scrape Indeed for job info including direct job URL."""
#     results = []

#     async with async_playwright() as p:
#         browser = await p.chromium.launch(headless=False, slow_mo=50)
#         page = await browser.new_page()

#         # Progress bar for pages
#         page_pbar = tqdm(
#             total=max_pages,
#             desc="  📄 Indeed pages",
#             position=2,
#             leave=False,
#             bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#         )

#         for page_num in range(max_pages):
#             start = page_num * 10
#             date_posted_days = 3  # Last 3 days
#             url = (
#                 f"https://www.indeed.com/jobs?"
#                 f"q={role.replace(' ', '+')}"
#                 f"&l={location.replace(' ', '+')}"
#                 f"&fromage={date_posted_days}"
#                 f"&start={start}"
#             )
#             await page.goto(url)

#             try:
#                 # Indeed's main selector
#                 await page.wait_for_selector("div.job_seen_beacon", timeout=15000)
#             except:
#                 try:
#                     # Try alternative Indeed selector
#                     await page.wait_for_selector("div[class*='job']", timeout=10000)
#                 except:
#                     try:
#                         # Try generic job card selector
#                         await page.wait_for_selector("a.jcs-JobTitle", timeout=8000)
#                     except:
#                         print(f"\n  ⚠️ Timeout on page {page_num + 1}")
#                         page_pbar.update(1)
#                         continue

#             html = await page.content()
#             soup = BeautifulSoup(html, "html.parser")
            
#             # Try different selectors
#             cards = soup.select("div.job_seen_beacon")
#             if not cards:
#                 cards = soup.select("div[class*='job_seen_beacon']")
#             if not cards:
#                 cards = soup.select("div[data-testid='job-card']")
            
#             # Progress bar for jobs on this page
#             job_pbar = tqdm(
#                 total=len(cards),
#                 desc=f"    📝 Page {page_num + 1} jobs",
#                 position=3,
#                 leave=False,
#                 bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#             )

#             for card in cards:
#                 title_el = card.select_one("h2.jobTitle span")
#                 company_el = card.select_one("span[data-testid='company-name']")
#                 location_el = card.select_one("div[data-testid='text-location']")
#                 link_el = card.select_one("a.jcs-JobTitle")
#                 all_text = card.get_text(separator=" ", strip=True)

#                 # Extract job URL
#                 job_url = ""
#                 if link_el and link_el.get("href"):
#                     job_url = urljoin("https://www.indeed.com", link_el["href"].split("?")[0])

#                 # Check if it's fresher-friendly
#                 title = title_el.text.strip() if title_el else ""
#                 is_fresher = has_experience_keyword(f"{title} {all_text}")
                
#                 # Determine experience level
#                 experience_level = "Unknown"
#                 if is_fresher:
#                     experience_level = "Fresher/Entry Level"
#                 elif "senior" in (title + " " + all_text).lower():
#                     experience_level = "Senior (Skip)"
#                 else:
#                     experience_level = "Mid Level (Check)"

#                 results.append({
#                     "Job Title": title,
#                     "Company": company_el.text.strip() if company_el else "",
#                     "Location": location_el.text.strip() if location_el else "",
#                     "Salary Extracted": extract_salary(all_text),
#                     "URL": job_url,
#                     "Source": "Indeed",
#                     "Experience Level": experience_level,
#                     "All Text": all_text[:500]
#                 })
                
#                 job_pbar.update(1)

#             job_pbar.close()
#             page_pbar.update(1)

#         page_pbar.close()
#         await browser.close()

#     # Filter to fresher-friendly jobs only (keep ones that mention experience keywords)
#     fresher_jobs = [j for j in results if has_experience_keyword(j.get("Job Title", "") + " " + j.get("All Text", ""))]
    
#     # If no fresher jobs found, return all results (but user should filter)
#     if not fresher_jobs:
#         print("  ⚠️ No fresher-specific jobs found, returning all results")
#         return results
    
#     return fresher_jobs