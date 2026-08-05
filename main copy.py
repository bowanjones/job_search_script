# main copy.py
import pandas as pd
import asyncio
from scrapers.indeed_scraper import scrape_indeed
# from scrapers.wellfound_scraper import scrape_wellfound  # ADD THIS
import yaml
import os
from datetime import datetime

async def main():
    # Load YAML inputs
    with open("inputs.yaml", "r") as f:
        inputs = yaml.safe_load(f)

    all_jobs = []

    for entry in inputs:
        role = entry["role"]
        for location in entry["locations"]:
            print(f"\n📥 Scraping Indeed for {role} jobs in {location}...")
            indeed_jobs = await scrape_indeed(role, location, max_pages=1)
            print(f"✅ Indeed returned {len(indeed_jobs)} jobs")
            all_jobs.extend(indeed_jobs)

            # print(f"\n📥 Scraping Wellfound for {role} jobs in {location}...")
            # wellfound_jobs = await scrape_wellfound(role, location, max_pages=1)
            # print(f"✅ Wellfound returned {len(wellfound_jobs)} jobs")
            # all_jobs.extend(wellfound_jobs)

    if not all_jobs:
        print("⚠️ No jobs found for any roles/locations.")
        return

    scraper_source = all_jobs[0]["Source"] if all_jobs else "jobs"

    # Ensure results folder exists
    os.makedirs("results", exist_ok=True)

    df = pd.DataFrame(all_jobs)
    timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M")
    role_sanitized = role.replace(" ", "_")
    output_file = f"results/{role_sanitized}_{timestamp}_{scraper_source}_jobs.xlsx"
    df.to_excel(output_file, index=False)
    print(f"\n✅ Saved {len(df)} jobs to {output_file}")

if __name__ == "__main__":
    asyncio.run(main())