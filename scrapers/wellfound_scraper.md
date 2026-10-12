import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin
import time

def extract_salary(text: str) -> str:
    """Extracts salary info from text, including ranges and hourly/yearly rates."""
    pattern = r"\$\d[\d,]*\.?\d*\s*(k|K|m|M)?(?:\s*[-–]\s*\$?\d[\d,]*\.?\d*\s*(k|K|m|M)?)?(?:\s*/\s*(hr|hour|year))?"
    match = re.search(pattern, text)
    return match.group(0) if match else ""

async def scrape_wellfound(role: str, location: str, max_pages: int = 3):
    """Scrape Wellfound (AngelList) for job info including direct job URL."""
    results = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, slow_mo=50)
        page = await browser.new_page()

        for page_num in range(max_pages):
            # Wellfound URL format
            url = (
                f"https://wellfound.com/jobs?"
                f"q={role.replace(' ', '%20')}"
                f"&location={location.replace(' ', '%20')}"
                f"&page={page_num + 1}"
            )
            
            print(f"🌐 Wellfound URL: {url}")
            await page.goto(url, wait_until="networkidle")
            await asyncio.sleep(3)  # Wait for dynamic content

            try:
                # Try different selectors
                selectors = [
                    "div[data-test='job-card']",
                    "div.startup_js",
                    "li[data-test='job-card']",
                    "div[class*='job']",
                    "a[data-test='job-title']"
                ]
                
                found = False
                for selector in selectors:
                    try:
                        await page.wait_for_selector(selector, timeout=5000)
                        found = True
                        print(f"✅ Found selector: {selector}")
                        break
                    except:
                        continue
                
                if not found:
                    print("⚠️ No job cards found on page")
                    continue
                    
            except Exception as e:
                print(f"⚠️ Error waiting for jobs: {e}")
                continue

            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            
            # Try all possible job card selectors
            cards = []
            for selector in ["div[data-test='job-card']", "div.startup_js", "li[data-test='job-card']"]:
                cards = soup.select(selector)
                if cards:
                    print(f"✅ Found {len(cards)} cards using selector: {selector}")
                    break
            
            if not cards:
                # Fallback: find all links with job titles
                job_links = soup.select("a[data-test='job-title']")
                if job_links:
                    print(f"✅ Found {len(job_links)} job links")
                    # Create cards from links
                    for link in job_links:
                        parent = link.parent
                        while parent and parent.name != 'div':
                            parent = parent.parent
                        if parent:
                            cards.append(parent)
            
            if not cards:
                print(f"⚠️ No job cards found on page {page_num + 1}")
                continue

            print(f"📊 Processing {len(cards)} job cards on page {page_num + 1}")

            for card in cards:
                try:
                    # Extract job title
                    title_el = (
                        card.select_one("a[data-test='job-title']") or 
                        card.select_one("a[class*='job-title']") or
                        card.select_one("h3 a") or
                        card.select_one("h2 a")
                    )
                    
                    title = title_el.text.strip() if title_el else ""
                    
                    # If no title found, skip this card
                    if not title:
                        continue

                    # Extract company
                    company_el = (
                        card.select_one("a[data-test='startup-name']") or
                        card.select_one("a[class*='startup-name']") or
                        card.select_one("div[class*='company'] a") or
                        card.select_one("span[class*='company']")
                    )
                    company = company_el.text.strip() if company_el else ""

                    # Extract location
                    location_el = (
                        card.select_one("div[data-test='location']") or
                        card.select_one("span[data-test='location']") or
                        card.select_one("div[class*='location']")
                    )
                    job_location = location_el.text.strip() if location_el else ""

                    # Extract URL
                    link_el = (
                        card.select_one("a[data-test='job-title']") or
                        card.select_one("a[class*='job-title']") or
                        card.select_one("a[href*='/jobs/']")
                    )
                    
                    job_url = ""
                    if link_el and link_el.get("href"):
                        href = link_el["href"]
                        if href.startswith("/"):
                            job_url = urljoin("https://wellfound.com", href)
                        else:
                            job_url = href

                    # Extract salary
                    salary_el = (
                        card.select_one("span[data-test='salary']") or
                        card.select_one("div[data-test='salary']") or
                        card.select_one("span[class*='salary']")
                    )
                    
                    all_text = card.get_text(separator=" ", strip=True)
                    
                    salary = ""
                    if salary_el:
                        salary = salary_el.text.strip()
                    if not salary:
                        salary = extract_salary(all_text)

                    # Add to results
                    job_data = {
                        "Job Title": title,
                        "Company": company,
                        "Location": job_location,
                        "Salary Extracted": salary,
                        "URL": job_url,
                        "Source": "Wellfound",
                        "All Text": all_text[:500]  # Limit text length
                    }
                    
                    results.append(job_data)
                    print(f"✅ Found job: {title} at {company}")

                except Exception as e:
                    print(f"⚠️ Error processing card: {e}")
                    continue

        await browser.close()

    print(f"🎯 Total Wellfound jobs scraped: {len(results)}")
    return results