import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin
from tqdm import tqdm
import random

def extract_salary(text: str) -> str:
    """Extracts salary info from text."""
    pattern = r"₹\d[\d,]*\.?\d*\s*(L|l|K|k)?(?:\s*[-–]\s*₹?\d[\d,]*\.?\d*\s*(L|l|K|k)?)?(?:\s*/\s*(month|year|yr))?"
    match = re.search(pattern, text)
    if match:
        return match.group(0)
    
    pattern2 = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?"
    match2 = re.search(pattern2, text)
    return match2.group(0) if match2 else ""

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

async def scrape_naukri(role: str, location: str, max_pages: int = 1, time_filter: int = 1):
    """Scrape Naukri.com with time filter (in days)"""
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
            desc="  📄 Naukri pages",
            position=2,
            leave=False,
            bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
        )

        for page_num in range(max_pages):
            # Naukri doesn't have a simple time filter like Indeed/LinkedIn
            # We'll use the search with role and location
            url = (
                f"https://www.naukri.com/{role.replace(' ', '-')}-jobs-in-{location.replace(' ', '-')}"
                f"?page={page_num + 1}"
            )
            
            await page.goto(url, wait_until='domcontentloaded')
            await asyncio.sleep(random.uniform(2, 4))

            page_content = await page.content()
            if "Ray ID" in page_content or "Additional Verification Required" in page_content:
                print(f"\n  ⚠️ Cloudflare detected on Naukri! Waiting...")
                await asyncio.sleep(10)
                continue

            try:
                await page.wait_for_selector("div.jobTuple", timeout=15000)
            except:
                try:
                    await page.wait_for_selector("article.jobTuple", timeout=10000)
                except:
                    try:
                        await page.wait_for_selector("div[class*='job-card']", timeout=8000)
                    except:
                        print(f"\n  ⚠️ Timeout on page {page_num + 1}")
                        page_pbar.update(1)
                        continue

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            
            cards = soup.select("div.jobTuple")
            if not cards:
                cards = soup.select("article.jobTuple")
            if not cards:
                cards = soup.select("div[class*='job-card']")
            
            job_pbar = tqdm(
                total=len(cards),
                desc=f"    📝 Page {page_num + 1} jobs",
                position=3,
                leave=False,
                bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
            )

            for card in cards:
                try:
                    title_el = card.select_one("a.title")
                    if not title_el:
                        title_el = card.select_one("h2 a")
                    
                    title = title_el.text.strip() if title_el else ""
                    if not title:
                        job_pbar.update(1)
                        continue

                    company_el = card.select_one("a.subTitle")
                    if not company_el:
                        company_el = card.select_one("span[class*='company']")
                    
                    company = company_el.text.strip() if company_el else ""

                    location_el = card.select_one("span[class*='loc']")
                    if not location_el:
                        location_el = card.select_one("li[class*='location']")
                    
                    job_location = location_el.text.strip() if location_el else ""

                    # Check for posted date on Naukri
                    date_el = card.select_one("span[class*='date']")
                    if not date_el:
                        date_el = card.select_one("span[class*='posted']")
                    posted_date = date_el.text.strip() if date_el else ""

                    salary_el = card.select_one("span.sal")
                    if not salary_el:
                        salary_el = card.select_one("span[class*='salary']")
                    
                    salary = salary_el.text.strip() if salary_el else ""

                    link_el = card.select_one("a.title")
                    job_url = ""
                    if link_el and link_el.get("href"):
                        job_url = urljoin("https://www.naukri.com", link_el["href"])

                    all_text = card.get_text(separator=" ", strip=True)
                    if not salary:
                        salary = extract_salary(all_text)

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
                        "Company": company,
                        "Location": job_location,
                        "Salary Extracted": salary,
                        "URL": job_url,
                        "Source": "Naukri",
                        "Experience Level": experience_level,
                        "Posted Date": posted_date,
                        "All Text": all_text[:500]
                    })
                    
                    job_pbar.update(1)

                except Exception as e:
                    print(f"\n  ⚠️ Error: {e}")
                    job_pbar.update(1)
                    continue

            job_pbar.close()
            page_pbar.update(1)
            await asyncio.sleep(random.uniform(2, 5))

        page_pbar.close()
        await browser.close()

    # Filter fresher jobs
    fresher_jobs = [j for j in results if has_experience_keyword(j.get("Job Title", "") + " " + j.get("All Text", ""))]
    
    if not fresher_jobs:
        print("  ⚠️ No fresher-specific jobs found, returning all results")
        return results
    
    return fresher_jobs


















# import asyncio
# from playwright.async_api import async_playwright
# from bs4 import BeautifulSoup
# import re
# from urllib.parse import urljoin
# from tqdm import tqdm

# def extract_salary(text: str) -> str:
#     """Extracts salary info from text."""
#     pattern = r"₹\d[\d,]*\.?\d*\s*(L|l|K|k)?(?:\s*[-–]\s*₹?\d[\d,]*\.?\d*\s*(L|l|K|k)?)?(?:\s*/\s*(month|year|yr))?"
#     match = re.search(pattern, text)
#     if match:
#         return match.group(0)
    
#     # Alternative: $ or USD for remote global jobs
#     pattern2 = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?"
#     match2 = re.search(pattern2, text)
#     return match2.group(0) if match2 else ""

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

# async def scrape_naukri(role: str, location: str, max_pages: int = 2):
#     """Scrape Naukri.com for job info with progress bars and experience filtering."""
#     results = []

#     async with async_playwright() as p:
#         browser = await p.chromium.launch(headless=False, slow_mo=50)
#         page = await browser.new_page()

#         # Progress bar for pages
#         page_pbar = tqdm(
#             total=max_pages,
#             desc="  📄 Naukri pages",
#             position=2,
#             leave=False,
#             bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#         )

#         for page_num in range(max_pages):
#             # Naukri URL format
#             url = (
#                 f"https://www.naukri.com/{role.replace(' ', '-')}-jobs-in-{location.replace(' ', '-')}"
#                 f"?page={page_num + 1}"
#             )
            
#             await page.goto(url)

#             try:
#                 # Try Naukri's main job card selector
#                 await page.wait_for_selector("div.jobTuple", timeout=15000)
#             except:
#                 try:
#                     # Try alternative Naukri selector
#                     await page.wait_for_selector("article.jobTuple", timeout=10000)
#                 except:
#                     try:
#                         # Try generic job card selector
#                         await page.wait_for_selector("div[class*='job-card']", timeout=8000)
#                     except:
#                         print(f"\n  ⚠️ Timeout on page {page_num + 1}")
#                         page_pbar.update(1)
#                         continue

#             html = await page.content()
#             soup = BeautifulSoup(html, "html.parser")
            
#             # Try different selectors
#             cards = soup.select("div.jobTuple")
#             if not cards:
#                 cards = soup.select("article.jobTuple")
#             if not cards:
#                 cards = soup.select("div[class*='job-card']")
            
#             # Progress bar for jobs on this page
#             job_pbar = tqdm(
#                 total=len(cards),
#                 desc=f"    📝 Page {page_num + 1} jobs",
#                 position=3,
#                 leave=False,
#                 bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#             )

#             for card in cards:
#                 try:
#                     # Title
#                     title_el = card.select_one("a.title")
#                     if not title_el:
#                         title_el = card.select_one("h2 a")
                    
#                     title = title_el.text.strip() if title_el else ""
#                     if not title:
#                         job_pbar.update(1)
#                         continue

#                     # Company
#                     company_el = card.select_one("a.subTitle")
#                     if not company_el:
#                         company_el = card.select_one("span[class*='company']")
                    
#                     company = company_el.text.strip() if company_el else ""

#                     # Location
#                     location_el = card.select_one("span[class*='loc']")
#                     if not location_el:
#                         location_el = card.select_one("li[class*='location']")
                    
#                     job_location = location_el.text.strip() if location_el else ""

#                     # Salary
#                     salary_el = card.select_one("span.sal")
#                     if not salary_el:
#                         salary_el = card.select_one("span[class*='salary']")
                    
#                     salary = salary_el.text.strip() if salary_el else ""

#                     # URL
#                     link_el = card.select_one("a.title")
#                     job_url = ""
#                     if link_el and link_el.get("href"):
#                         job_url = urljoin("https://www.naukri.com", link_el["href"])

#                     # If salary not found, extract from all text
#                     all_text = card.get_text(separator=" ", strip=True)
#                     if not salary:
#                         salary = extract_salary(all_text)

#                     # Check if it's fresher-friendly
#                     is_fresher = has_experience_keyword(f"{title} {all_text}")
                    
#                     # Determine experience level
#                     experience_level = "Unknown"
#                     if is_fresher:
#                         experience_level = "Fresher/Entry Level"
#                     elif "senior" in (title + " " + all_text).lower():
#                         experience_level = "Senior (Skip)"
#                     else:
#                         experience_level = "Mid Level (Check)"

#                     results.append({
#                         "Job Title": title,
#                         "Company": company,
#                         "Location": job_location,
#                         "Salary Extracted": salary,
#                         "URL": job_url,
#                         "Source": "Naukri",
#                         "Experience Level": experience_level,
#                         "All Text": all_text[:500]
#                     })
                    
#                     job_pbar.update(1)

#                 except Exception as e:
#                     print(f"\n  ⚠️ Error: {e}")
#                     job_pbar.update(1)
#                     continue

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