# main.py
import pandas as pd
import asyncio
import yaml
import os
from datetime import datetime, timedelta
from tqdm import tqdm
import time
import sys
import signal

from scrapers.linkedin_scraper import scrape_linkedin
from scrapers.indeed_scraper import scrape_indeed
from scrapers.naukri_scraper import scrape_naukri

# ============================================================
# GLOBAL VARIABLES FOR STOP HANDLING
# ============================================================
STOP_SCRAPING = False
CURRENT_JOBS = []
CURRENT_TIER_RESULTS = {}
START_TIME = datetime.now()

def signal_handler(sig, frame):
    """Handle CTRL+C - Save results and exit gracefully"""
    global STOP_SCRAPING
    print("\n\n" + "=" * 70)
    print("⏹️  STOP SIGNAL RECEIVED! Saving current progress...")
    print("=" * 70)
    STOP_SCRAPING = True
    
    # Save whatever we have
    save_results(CURRENT_JOBS, CURRENT_TIER_RESULTS, partial=True)
    
    print("\n✅ Progress saved! You can run again to continue.")
    print("=" * 70)
    sys.exit(0)

# Register the signal handler
signal.signal(signal.SIGINT, signal_handler)

# ============================================================
# CONFIGURATION
# ============================================================
MAX_RUN_TIME_MINUTES = 30

# ============================================================
# TIME FILTER MAPPING
# ============================================================
TIME_FILTERS = {
    1: {"label": "Last 1 hour", "linkedin": "r3600", "indeed": 0.041},
    2: {"label": "Last 3 hours", "linkedin": "r10800", "indeed": 0.125},
    3: {"label": "Last 6 hours", "linkedin": "r21600", "indeed": 0.25},
    4: {"label": "Last 12 hours", "linkedin": "r43200", "indeed": 0.5},
    5: {"label": "Last 24 hours", "linkedin": "r86400", "indeed": 1},
    6: {"label": "Last 2 days", "linkedin": "r172800", "indeed": 2},
}

# ============================================================
# EXPERIENCE FILTERING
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

def filter_fresher_jobs(jobs: list) -> list:
    filtered = []
    for job in jobs:
        all_text = job.get("All Text", "") or ""
        title = job.get("Job Title", "") or ""
        combined = f"{title} {all_text}".lower()
        
        if any(keyword in combined for keyword in EXPERIENCE_KEYWORDS):
            filtered.append(job)
        else:
            job["Experience Level"] = "Unknown - Check manually"
            filtered.append(job)
    
    return filtered

# ============================================================
# SAVE RESULTS FUNCTION (with partial support)
# ============================================================
def save_results(all_jobs, tier_results, partial=False):
    """Save results to Excel files"""
    timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M")
    partial_label = "_PARTIAL" if partial else ""
    
    os.makedirs("results", exist_ok=True)
    
    # Save combined results
    if all_jobs:
        df_all = pd.DataFrame(all_jobs)
        output_file = f"results/all_jobs_{timestamp}{partial_label}.xlsx"
        df_all.to_excel(output_file, index=False)
        print(f"✅ All jobs saved: {output_file} ({len(df_all)} jobs)")
    
    # Save tier-wise results
    for tier_key, jobs in tier_results.items():
        if jobs:
            df_tier = pd.DataFrame(jobs)
            output_file = f"results/{tier_key}_{timestamp}{partial_label}.xlsx"
            df_tier.to_excel(output_file, index=False)
            print(f"✅ {tier_key.upper()}: {output_file} ({len(df_tier)} jobs)")
    
    return timestamp

# ============================================================
# INTERACTIVE FUNCTIONS
# ============================================================
def ask_tier():
    """Ask user which tier to scrape"""
    print("\n" + "=" * 70)
    print("📌 SELECT TIER TO SCRAPE")
    print("=" * 70)
    print("  1. Tier 1 (Perfect Match) - 8 roles")
    print("     → Data Analyst, Junior Data Analyst, Business Analyst, etc.")
    print()
    print("  2. Tier 2 (Strong Fit) - 13 roles")
    print("     → Data Scientist, ML Trainee, Data Engineer Trainee, etc.")
    print()
    print("  3. Tier 3 (Stretch) - 9 roles")
    print("     → ML Engineer, AI Engineer, GenAI Engineer, etc.")
    print()
    print("  4. All Tiers - 30 roles (Everything)")
    print("=" * 70)
    print("💡 Press CTRL+C anytime to stop and save progress")
    print("=" * 70)
    
    while True:
        try:
            choice = input("Enter your choice (1-4): ").strip()
            choice = int(choice)
            if 1 <= choice <= 4:
                tier_map = {1: "tier1", 2: "tier2", 3: "tier3", 4: "all"}
                return tier_map[choice]
            else:
                print("⚠️ Please enter a number between 1 and 4")
        except ValueError:
            print("⚠️ Please enter a valid number")

def ask_time_filter():
    """Ask user which time filter to use"""
    print("\n" + "=" * 70)
    print("📌 SELECT TIME FILTER")
    print("=" * 70)
    for key, value in TIME_FILTERS.items():
        label = value["label"]
        if key == 6:
            print(f"  {key}. {label}  ← RECOMMENDED")
        else:
            print(f"  {key}. {label}")
    print("=" * 70)
    
    while True:
        try:
            choice = input("Enter your choice (1-6): ").strip()
            choice = int(choice)
            if 1 <= choice <= 6:
                return choice
            else:
                print("⚠️ Please enter a number between 1 and 6")
        except ValueError:
            print("⚠️ Please enter a valid number")

# ============================================================
# MAIN SCRAPING FUNCTION
# ============================================================
async def main():
    global START_TIME, CURRENT_JOBS, CURRENT_TIER_RESULTS, STOP_SCRAPING
    START_TIME = datetime.now()
    STOP_SCRAPING = False
    
    print("\n" + "=" * 70)
    print("🚀 JOB SCRAPER")
    print("💡 Press CTRL+C anytime to stop and save progress")
    print("=" * 70)
    
    # Load YAML inputs
    with open("inputs.yaml", "r", encoding="utf-8") as f:
        config_data = yaml.safe_load(f)

    # ============================================================
    # ASK USER QUESTIONS
    # ============================================================
    tier_choice = ask_tier()
    time_choice = ask_time_filter()
    
    # ============================================================
    # PROCESS USER CHOICES
    # ============================================================
    if tier_choice == "all":
        tier_keys = ["tier1", "tier2", "tier3"]
        tier_label = "All Tiers"
    else:
        tier_keys = [tier_choice]
        tier_label = tier_choice.upper()
    
    time_filter = TIME_FILTERS[time_choice]
    time_label = time_filter["label"]
    linkedin_time = time_filter["linkedin"]
    indeed_time = time_filter["indeed"]
    
    # ============================================================
    # DISPLAY SUMMARY
    # ============================================================
    total_roles = 0
    total_locations = set()
    for tier_key in tier_keys:
        if tier_key in config_data:
            tier = config_data[tier_key]
            total_roles += len(tier.get("roles", []))
            for loc in tier.get("locations", []):
                total_locations.add(loc)
    
    # Get platforms from config
    platforms = config_data.get("config", {}).get("platforms", ["linkedin", "indeed", "naukri"])
    
    print("\n" + "=" * 70)
    print("📊 SCRAPING CONFIGURATION")
    print("=" * 70)
    print(f"📌 Tier Selected    : {tier_label}")
    print(f"📌 Time Filter      : {time_label}")
    print(f"📌 Platforms        : {', '.join([p.capitalize() for p in platforms])}")
    print(f"📌 Roles            : {total_roles}")
    print(f"📌 Locations        : {len(total_locations)}")
    print(f"📌 Max Run Time     : {MAX_RUN_TIME_MINUTES} minutes")
    print("=" * 70)
    print("💡 Press CTRL+C anytime to stop and save progress")
    print("=" * 70)
    
    # ============================================================
    # START SCRAPING
    # ============================================================
    all_jobs = []
    tier_results = {
        "tier1": [],
        "tier2": [],
        "tier3": []
    }
    
    # Update globals for stop handler
    CURRENT_JOBS = all_jobs
    CURRENT_TIER_RESULTS = tier_results
    
    # Count total searches
    total_searches = 0
    for tier_key in tier_keys:
        if tier_key in config_data:
            tier = config_data[tier_key]
            roles = tier.get("roles", [])
            locations = tier.get("locations", [])
            total_searches += len(roles) * len(locations) * len(platforms)
    
    print(f"\n📊 Total searches planned: {total_searches}")
    print(f"⏱️  Started at: {START_TIME.strftime('%H:%M:%S')}")
    print("=" * 70)
    print()

    def time_remaining():
        elapsed = (datetime.now() - START_TIME).total_seconds() / 60
        return MAX_RUN_TIME_MINUTES - elapsed

    def should_stop():
        return STOP_SCRAPING or time_remaining() <= 0

    # Overall progress bar
    overall_pbar = tqdm(
        total=total_searches,
        desc="🎯 Overall Progress",
        position=0,
        bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
    )

    # Process each tier
    for tier_key in tier_keys:
        if tier_key not in config_data:
            continue
            
        tier = config_data[tier_key]
        roles = tier.get("roles", [])
        locations = tier.get("locations", [])
        
        tier_name = tier_key.upper().replace("_", " ")
        
        print(f"\n{'=' * 70}")
        print(f"📌 {tier_name}")
        print(f"   Roles: {len(roles)}  |  Locations: {len(locations)}")
        print("=" * 70)
        
        for role in roles:
            if should_stop():
                break
                
            for location in locations:
                if should_stop():
                    break
                
                remaining = time_remaining()
                print(f"\n🔍 [{tier_key.upper()}] {role} in {location}  (⏱️ {remaining:.1f} min left)")
                
                # Scraper progress bar
                scraper_pbar = tqdm(
                    total=len(platforms),
                    desc="  🔄 Platforms",
                    position=1,
                    leave=False,
                    bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
                )
                
                # LinkedIn
                if "linkedin" in platforms:
                    scraper_pbar.set_description("  📥 LinkedIn")
                    try:
                        linkedin_jobs = await scrape_linkedin(
                            role, location, 
                            max_jobs=15, 
                            time_filter=linkedin_time
                        )
                        filtered_jobs = filter_fresher_jobs(linkedin_jobs)
                        print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
                        tier_results[tier_key].extend(filtered_jobs)
                        all_jobs.extend(filtered_jobs)
                        CURRENT_JOBS = all_jobs
                        CURRENT_TIER_RESULTS = tier_results
                    except Exception as e:
                        print(f"     ❌ Error: {e}")
                    scraper_pbar.update(1)
                
                # Indeed
                if "indeed" in platforms:
                    scraper_pbar.set_description("  📥 Indeed")
                    try:
                        indeed_jobs = await scrape_indeed(
                            role, location, 
                            max_pages=1, 
                            time_filter=indeed_time
                        )
                        filtered_jobs = filter_fresher_jobs(indeed_jobs)
                        print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
                        tier_results[tier_key].extend(filtered_jobs)
                        all_jobs.extend(filtered_jobs)
                        CURRENT_JOBS = all_jobs
                        CURRENT_TIER_RESULTS = tier_results
                    except Exception as e:
                        print(f"     ❌ Error: {e}")
                    scraper_pbar.update(1)
                
                # Naukri
                if "naukri" in platforms:
                    scraper_pbar.set_description("  📥 Naukri")
                    try:
                        naukri_jobs = await scrape_naukri(
                            role, location, 
                            max_pages=1, 
                            time_filter=int(indeed_time)  # Naukri uses days
                        )
                        filtered_jobs = filter_fresher_jobs(naukri_jobs)
                        print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
                        tier_results[tier_key].extend(filtered_jobs)
                        all_jobs.extend(filtered_jobs)
                        CURRENT_JOBS = all_jobs
                        CURRENT_TIER_RESULTS = tier_results
                    except Exception as e:
                        print(f"     ❌ Error: {e}")
                    scraper_pbar.update(1)
                
                scraper_pbar.close()
                overall_pbar.update(len(platforms))
                
                # Delay between requests
                if not should_stop():
                    await asyncio.sleep(5)
            
            if should_stop():
                break

    overall_pbar.close()

    # ============================================================
    # SAVE COMPLETE RESULTS
    # ============================================================
    print("\n" + "=" * 70)
    print("💾 SAVING COMPLETE RESULTS")
    print("=" * 70)
    
    save_results(all_jobs, tier_results, partial=False)
    
    # ============================================================
    # SUMMARY
    # ============================================================
    print("\n" + "=" * 70)
    print("📊 FINAL SUMMARY")
    print("=" * 70)
    
    print("\n📌 Jobs by Tier:")
    for tier_key, jobs in tier_results.items():
        count = len(jobs)
        bar = "█" * min(30, count) + "░" * (30 - min(30, count))
        print(f"  {tier_key.upper()}: {bar} {count} jobs")
    
    if all_jobs:
        print("\n📌 Jobs by Source:")
        sources = {}
        for job in all_jobs:
            source = job.get("Source", "Unknown")
            sources[source] = sources.get(source, 0) + 1
        for source, count in sorted(sources.items()):
            bar = "█" * min(30, count) + "░" * (30 - min(30, count))
            print(f"  {source:12}: {bar} {count} jobs")
    
    elapsed = (datetime.now() - START_TIME).total_seconds() / 60
    print(f"\n📌 Time taken: {elapsed:.1f} minutes")
    print(f"📌 Total jobs: {len(all_jobs)}")
    print(f"📌 Time Filter: {time_label}")
    
    print("\n" + "=" * 70)
    if STOP_SCRAPING:
        print("⏹️  SCRAPING STOPPED EARLY (Progress saved!)")
    else:
        print("✅ SCRAPING COMPLETE!")
    print("=" * 70)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⏹️  Interrupted by user. Progress already saved!")
        sys.exit(0)








# # main.py
# import pandas as pd
# import asyncio
# import yaml
# import os
# from datetime import datetime, timedelta
# from tqdm import tqdm
# import time
# import sys

# from scrapers.linkedin_scraper import scrape_linkedin
# from scrapers.indeed_scraper import scrape_indeed

# # ============================================================
# # CONFIGURATION
# # ============================================================
# MAX_RUN_TIME_MINUTES = 30
# START_TIME = datetime.now()

# # ============================================================
# # TIME FILTER MAPPING
# # ============================================================
# TIME_FILTERS = {
#     1: {"label": "Last 1 hour", "linkedin": "r3600", "indeed": 0.041},
#     2: {"label": "Last 3 hours", "linkedin": "r10800", "indeed": 0.125},
#     3: {"label": "Last 6 hours", "linkedin": "r21600", "indeed": 0.25},
#     4: {"label": "Last 12 hours", "linkedin": "r43200", "indeed": 0.5},
#     5: {"label": "Last 24 hours", "linkedin": "r86400", "indeed": 1},
#     6: {"label": "Last 2 days", "linkedin": "r172800", "indeed": 2},
# }

# # ============================================================
# # EXPERIENCE FILTERING
# # ============================================================
# EXPERIENCE_KEYWORDS = [
#     "fresher", "intern", "internship", "entry level",
#     "0-1 years", "1-2 years", "0-2 years", "graduate",
#     "trainee", "junior", "associate"
# ]

# def has_experience_keyword(text: str) -> bool:
#     if not text:
#         return False
#     text_lower = text.lower()
#     return any(keyword in text_lower for keyword in EXPERIENCE_KEYWORDS)

# def filter_fresher_jobs(jobs: list) -> list:
#     filtered = []
#     for job in jobs:
#         all_text = job.get("All Text", "") or ""
#         title = job.get("Job Title", "") or ""
#         combined = f"{title} {all_text}".lower()
        
#         if any(keyword in combined for keyword in EXPERIENCE_KEYWORDS):
#             filtered.append(job)
#         else:
#             job["Experience Level"] = "Unknown - Check manually"
#             filtered.append(job)
    
#     return filtered

# # ============================================================
# # INTERACTIVE FUNCTIONS
# # ============================================================
# def ask_tier():
#     """Ask user which tier to scrape"""
#     print("\n" + "=" * 70)
#     print("📌 SELECT TIER TO SCRAPE")
#     print("=" * 70)
#     print("  1. Tier 1 (Perfect Match) - 8 roles")
#     print("     → Data Analyst, Junior Data Analyst, Business Analyst, etc.")
#     print()
#     print("  2. Tier 2 (Strong Fit) - 13 roles")
#     print("     → Data Scientist, ML Trainee, Data Engineer Trainee, etc.")
#     print()
#     print("  3. Tier 3 (Stretch) - 9 roles")
#     print("     → ML Engineer, AI Engineer, GenAI Engineer, etc.")
#     print()
#     print("  4. All Tiers - 30 roles (Everything)")
#     print("=" * 70)
    
#     while True:
#         try:
#             choice = input("Enter your choice (1-4): ").strip()
#             choice = int(choice)
#             if 1 <= choice <= 4:
#                 tier_map = {1: "tier1", 2: "tier2", 3: "tier3", 4: "all"}
#                 return tier_map[choice]
#             else:
#                 print("⚠️ Please enter a number between 1 and 4")
#         except ValueError:
#             print("⚠️ Please enter a valid number")

# def ask_time_filter():
#     """Ask user which time filter to use"""
#     print("\n" + "=" * 70)
#     print("📌 SELECT TIME FILTER")
#     print("=" * 70)
#     for key, value in TIME_FILTERS.items():
#         label = value["label"]
#         if key == 6:
#             print(f"  {key}. {label}  ← RECOMMENDED")
#         else:
#             print(f"  {key}. {label}")
#     print("=" * 70)
    
#     while True:
#         try:
#             choice = input("Enter your choice (1-6): ").strip()
#             choice = int(choice)
#             if 1 <= choice <= 6:
#                 return choice
#             else:
#                 print("⚠️ Please enter a number between 1 and 6")
#         except ValueError:
#             print("⚠️ Please enter a valid number")

# # ============================================================
# # MAIN SCRAPING FUNCTION
# # ============================================================
# async def main():
#     global START_TIME
#     START_TIME = datetime.now()
    
#     # Load YAML inputs
#     with open("inputs.yaml", "r", encoding="utf-8") as f:
#         config_data = yaml.safe_load(f)

#     # ============================================================
#     # ASK USER QUESTIONS
#     # ============================================================
#     print("\n" + "=" * 70)
#     print("🚀 JOB SCRAPER")
#     print("=" * 70)
    
#     # Question 1: Which tier?
#     tier_choice = ask_tier()
    
#     # Question 2: Which time filter?
#     time_choice = ask_time_filter()
    
#     # ============================================================
#     # PROCESS USER CHOICES
#     # ============================================================
#     # Get tier data
#     if tier_choice == "all":
#         tier_keys = ["tier1", "tier2", "tier3"]
#         tier_label = "All Tiers"
#     else:
#         tier_keys = [tier_choice]
#         tier_label = tier_choice.upper()
    
#     # Get time filter
#     time_filter = TIME_FILTERS[time_choice]
#     time_label = time_filter["label"]
#     linkedin_time = time_filter["linkedin"]
#     indeed_time = time_filter["indeed"]
    
#     # ============================================================
#     # DISPLAY SUMMARY
#     # ============================================================
#     print("\n" + "=" * 70)
#     print("📊 SCRAPING CONFIGURATION")
#     print("=" * 70)
#     print(f"📌 Tier Selected    : {tier_label}")
#     print(f"📌 Time Filter      : {time_label}")
#     print(f"📌 Platforms        : LinkedIn, Indeed")
    
#     # Count total roles and locations
#     total_roles = 0
#     total_locations = set()
#     for tier_key in tier_keys:
#         if tier_key in config_data:
#             tier = config_data[tier_key]
#             total_roles += len(tier.get("roles", []))
#             for loc in tier.get("locations", []):
#                 total_locations.add(loc)
    
#     print(f"📌 Roles            : {total_roles}")
#     print(f"📌 Locations        : {len(total_locations)}")
#     print(f"📌 Max Run Time     : {MAX_RUN_TIME_MINUTES} minutes")
#     print("=" * 70)
    
#     # ============================================================
#     # START SCRAPING
#     # ============================================================
#     all_jobs = []
#     tier_results = {
#         "tier1": [],
#         "tier2": [],
#         "tier3": []
#     }
    
#     # Count total searches
#     total_searches = 0
#     for tier_key in tier_keys:
#         if tier_key in config_data:
#             tier = config_data[tier_key]
#             roles = tier.get("roles", [])
#             locations = tier.get("locations", [])
#             total_searches += len(roles) * len(locations) * 2  # 2 platforms
    
#     print(f"\n📊 Total searches planned: {total_searches}")
#     print(f"⏱️  Started at: {START_TIME.strftime('%H:%M:%S')}")
#     print("=" * 70)
#     print()

#     def time_remaining():
#         elapsed = (datetime.now() - START_TIME).total_seconds() / 60
#         return MAX_RUN_TIME_MINUTES - elapsed

#     def should_stop():
#         return time_remaining() <= 0

#     # Overall progress bar
#     overall_pbar = tqdm(
#         total=total_searches,
#         desc="🎯 Overall Progress",
#         position=0,
#         bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
#     )

#     # Process each tier
#     for tier_key in tier_keys:
#         if tier_key not in config_data:
#             continue
            
#         tier = config_data[tier_key]
#         roles = tier.get("roles", [])
#         locations = tier.get("locations", [])
        
#         tier_name = tier_key.upper().replace("_", " ")
        
#         print(f"\n{'=' * 70}")
#         print(f"📌 {tier_name}")
#         print(f"   Roles: {len(roles)}  |  Locations: {len(locations)}")
#         print("=" * 70)
        
#         for role in roles:
#             if should_stop():
#                 print(f"\n⏱️  Time limit reached! Stopping...")
#                 break
                
#             for location in locations:
#                 if should_stop():
#                     print(f"\n⏱️  Time limit reached! Stopping...")
#                     break
                
#                 remaining = time_remaining()
#                 print(f"\n🔍 [{tier_key.upper()}] {role} in {location}  (⏱️ {remaining:.1f} min left)")
                
#                 # Scraper progress bar
#                 scraper_pbar = tqdm(
#                     total=2,
#                     desc="  🔄 Platforms",
#                     position=1,
#                     leave=False,
#                     bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
#                 )
                
#                 # LinkedIn
#                 scraper_pbar.set_description("  📥 LinkedIn")
#                 try:
#                     linkedin_jobs = await scrape_linkedin(
#                         role, location, 
#                         max_jobs=15, 
#                         time_filter=linkedin_time
#                     )
#                     filtered_jobs = filter_fresher_jobs(linkedin_jobs)
#                     print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
#                     tier_results[tier_key].extend(filtered_jobs)
#                     all_jobs.extend(filtered_jobs)
#                 except Exception as e:
#                     print(f"     ❌ Error: {e}")
#                 scraper_pbar.update(1)
                
#                 # Indeed
#                 scraper_pbar.set_description("  📥 Indeed")
#                 try:
#                     indeed_jobs = await scrape_indeed(
#                         role, location, 
#                         max_pages=1, 
#                         time_filter=indeed_time
#                     )
#                     filtered_jobs = filter_fresher_jobs(indeed_jobs)
#                     print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
#                     tier_results[tier_key].extend(filtered_jobs)
#                     all_jobs.extend(filtered_jobs)
#                 except Exception as e:
#                     print(f"     ❌ Error: {e}")
#                 scraper_pbar.update(1)
                
#                 scraper_pbar.close()
#                 overall_pbar.update(2)
                
#                 # Delay between requests
#                 if not should_stop():
#                     await asyncio.sleep(5)
            
#             if should_stop():
#                 break

#     overall_pbar.close()

#     # ============================================================
#     # SAVE RESULTS
#     # ============================================================
#     print("\n" + "=" * 70)
#     print("💾 SAVING RESULTS")
#     print("=" * 70)
    
#     os.makedirs("results", exist_ok=True)
    
#     timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M")
    
#     # Save combined results
#     if all_jobs:
#         df_all = pd.DataFrame(all_jobs)
#         output_file = f"results/all_jobs_{timestamp}.xlsx"
#         df_all.to_excel(output_file, index=False)
#         print(f"✅ All jobs saved: {output_file} ({len(df_all)} jobs)")
    
#     # Save tier-wise results
#     for tier_key, jobs in tier_results.items():
#         if jobs:
#             df_tier = pd.DataFrame(jobs)
#             output_file = f"results/{tier_key}_{timestamp}.xlsx"
#             df_tier.to_excel(output_file, index=False)
#             print(f"✅ {tier_key.upper()}: {output_file} ({len(df_tier)} jobs)")
#         else:
#             print(f"⚠️ {tier_key.upper()}: No jobs found")

#     # ============================================================
#     # SUMMARY
#     # ============================================================
#     print("\n" + "=" * 70)
#     print("📊 FINAL SUMMARY")
#     print("=" * 70)
    
#     print("\n📌 Jobs by Tier:")
#     for tier_key, jobs in tier_results.items():
#         count = len(jobs)
#         bar = "█" * min(30, count) + "░" * (30 - min(30, count))
#         print(f"  {tier_key.upper()}: {bar} {count} jobs")
    
#     if all_jobs:
#         print("\n📌 Jobs by Source:")
#         sources = {}
#         for job in all_jobs:
#             source = job.get("Source", "Unknown")
#             sources[source] = sources.get(source, 0) + 1
#         for source, count in sorted(sources.items()):
#             bar = "█" * min(30, count) + "░" * (30 - min(30, count))
#             print(f"  {source:12}: {bar} {count} jobs")
    
#     elapsed = (datetime.now() - START_TIME).total_seconds() / 60
#     print(f"\n📌 Time taken: {elapsed:.1f} minutes")
#     print(f"📌 Total jobs: {len(all_jobs)}")
#     print(f"📌 Time Filter: {time_label}")
    
#     print("\n" + "=" * 70)
#     print("✅ SCRAPING COMPLETE!")
#     print("=" * 70)

# if __name__ == "__main__":
#     asyncio.run(main())






# # # main.py
# # import pandas as pd
# # import asyncio
# # import yaml
# # import os
# # from datetime import datetime, timedelta
# # from tqdm import tqdm
# # import time

# # from scrapers.linkedin_scraper import scrape_linkedin
# # from scrapers.indeed_scraper import scrape_indeed
# # from scrapers.naukri_scraper import scrape_naukri  # ADD THIS

# # # ============================================================
# # # CONFIGURATION
# # # ============================================================
# # MAX_RUN_TIME_MINUTES = 55
# # START_TIME = datetime.now()

# # def time_remaining():
# #     """Calculate remaining time before stopping"""
# #     elapsed = (datetime.now() - START_TIME).total_seconds() / 60
# #     remaining = MAX_RUN_TIME_MINUTES - elapsed
# #     return remaining

# # def should_stop():
# #     """Check if we should stop scraping"""
# #     return time_remaining() <= 0

# # # ============================================================
# # # EXPERIENCE FILTERING
# # # ============================================================
# # EXPERIENCE_KEYWORDS = [
# #     "fresher", "intern", "internship", "entry level",
# #     "0-1 years", "1-2 years", "0-2 years", "graduate",
# #     "trainee", "junior", "associate"
# # ]

# # def has_experience_keyword(text: str) -> bool:
# #     """Check if job text contains experience keywords"""
# #     if not text:
# #         return False
# #     text_lower = text.lower()
# #     return any(keyword in text_lower for keyword in EXPERIENCE_KEYWORDS)

# # def filter_fresher_jobs(jobs: list) -> list:
# #     """Filter jobs that mention fresher/internship/entry level"""
# #     filtered = []
# #     for job in jobs:
# #         all_text = job.get("All Text", "") or ""
# #         title = job.get("Job Title", "") or ""
# #         combined = f"{title} {all_text}".lower()
        
# #         # Check if it has any experience keyword
# #         if any(keyword in combined for keyword in EXPERIENCE_KEYWORDS):
# #             filtered.append(job)
# #         else:
# #             # Keep it anyway but mark as "needs review"
# #             job["Experience Level"] = "Unknown - Check manually"
# #             filtered.append(job)
    
# #     return filtered

# # # ============================================================
# # # MAIN SCRAPING FUNCTION
# # # ============================================================
# # async def main():
# #     global START_TIME
# #     START_TIME = datetime.now()
    
# #     with open("inputs.yaml", "r", encoding="utf-8") as f:
# #         config_data = yaml.safe_load(f)

# #     all_jobs = []
# #     tier_results = {
# #         "tier1": [],
# #         "tier2": [],
# #         "tier3": []
# #     }
    
# #     # Get config values
# #     max_run_minutes = config_data.get("config", {}).get("max_run_time_minutes", MAX_RUN_TIME_MINUTES)
# #     max_pages = config_data.get("config", {}).get("max_pages", 2)
# #     delay = config_data.get("config", {}).get("delay_between_requests", 3)
# #     platforms = config_data.get("config", {}).get("platforms", ["linkedin", "indeed", "naukri"])
# #     experience_keywords = config_data.get("config", {}).get("experience_levels", EXPERIENCE_KEYWORDS)
    
# #     # Count total searches
# #     total_searches = 0
# #     for tier_key in ["tier1", "tier2", "tier3"]:
# #         if tier_key in config_data:
# #             tier = config_data[tier_key]
# #             roles = tier.get("roles", [])
# #             locations = tier.get("locations", [])
# #             total_searches += len(roles) * len(locations) * len(platforms)
    
# #     print("=" * 70)
# #     print("🚀 JOB SCRAPER STARTING")
# #     print("=" * 70)
# #     print(f"📊 Total searches planned: {total_searches}")
# #     print(f"⏱️  Max run time: {max_run_minutes} minutes")
# #     print(f"⏱️  Started at: {START_TIME.strftime('%H:%M:%S')}")
# #     print(f"📋 Experience filter: {', '.join(experience_keywords[:3])}...")
# #     print(f"📋 Platforms: {', '.join(platforms)}")
# #     print("=" * 70)
# #     print()

# #     # Overall progress bar
# #     overall_pbar = tqdm(
# #         total=total_searches,
# #         desc="🎯 Overall Progress",
# #         position=0,
# #         bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
# #     )

# #     # Process each tier
# #     for tier_key in ["tier1", "tier2", "tier3"]:
# #         if tier_key not in config_data:
# #             continue
            
# #         tier = config_data[tier_key]
# #         roles = tier.get("roles", [])
# #         locations = tier.get("locations", [])
        
# #         tier_name = tier_key.upper().replace("_", " ")
        
# #         print(f"\n{'=' * 70}")
# #         print(f"📌 TIER {tier_key[-1]} - {tier_name}")
# #         print(f"   Roles: {len(roles)}  |  Locations: {len(locations)}")
# #         print("=" * 70)
        
# #         for role in roles:
# #             # Check if we should stop
# #             if should_stop():
# #                 print(f"\n⏱️  Time limit reached! Stopping...")
# #                 break
                
# #             for location in locations:
# #                 # Check if we should stop
# #                 if should_stop():
# #                     print(f"\n⏱️  Time limit reached! Stopping...")
# #                     break
                
# #                 remaining = time_remaining()
# #                 print(f"\n🔍 [{tier_key.upper()}] {role} in {location}  (⏱️ {remaining:.1f} min left)")
                
# #                 # Scraper progress bar for this combination
# #                 scraper_pbar = tqdm(
# #                     total=len(platforms),
# #                     desc="  🔄 Platforms",
# #                     position=1,
# #                     leave=False,
# #                     bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}'
# #                 )
                
# #                 # LinkedIn
# #                 if "linkedin" in platforms:
# #                     scraper_pbar.set_description("  📥 LinkedIn")
# #                     try:
# #                         linkedin_jobs = await scrape_linkedin(role, location, max_jobs=20)
# #                         filtered_jobs = filter_fresher_jobs(linkedin_jobs)
# #                         print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
# #                         tier_results[tier_key].extend(filtered_jobs)
# #                         all_jobs.extend(filtered_jobs)
# #                     except Exception as e:
# #                         print(f"     ❌ Error: {e}")
# #                     scraper_pbar.update(1)
                
# #                 # Indeed
# #                 if "indeed" in platforms:
# #                     scraper_pbar.set_description("  📥 Indeed")
# #                     try:
# #                         indeed_jobs = await scrape_indeed(role, location, max_pages=max_pages)
# #                         filtered_jobs = filter_fresher_jobs(indeed_jobs)
# #                         print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
# #                         tier_results[tier_key].extend(filtered_jobs)
# #                         all_jobs.extend(filtered_jobs)
# #                     except Exception as e:
# #                         print(f"     ❌ Error: {e}")
# #                     scraper_pbar.update(1)
                
# #                 # Naukri - ADD THIS
# #                 if "naukri" in platforms:
# #                     scraper_pbar.set_description("  📥 Naukri")
# #                     try:
# #                         naukri_jobs = await scrape_naukri(role, location, max_pages=max_pages)
# #                         filtered_jobs = filter_fresher_jobs(naukri_jobs)
# #                         print(f"     ✅ {len(filtered_jobs)} fresher-friendly jobs found")
# #                         tier_results[tier_key].extend(filtered_jobs)
# #                         all_jobs.extend(filtered_jobs)
# #                     except Exception as e:
# #                         print(f"     ❌ Error: {e}")
# #                     scraper_pbar.update(1)
                
# #                 scraper_pbar.close()
# #                 overall_pbar.update(len(platforms))
                
# #                 # Smart delay between requests (to avoid getting banned)
# #                 if not should_stop():
# #                     await asyncio.sleep(delay)
            
# #             if should_stop():
# #                 break

# #     overall_pbar.close()

# #     # ============================================================
# #     # SAVE RESULTS
# #     # ============================================================
# #     print("\n" + "=" * 70)
# #     print("💾 SAVING RESULTS")
# #     print("=" * 70)
    
# #     # Create results folder
# #     os.makedirs("results", exist_ok=True)
    
# #     timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M")
    
# #     # Save combined results
# #     if all_jobs:
# #         df_all = pd.DataFrame(all_jobs)
# #         output_file = f"results/all_jobs_{timestamp}.xlsx"
# #         df_all.to_excel(output_file, index=False)
# #         print(f"✅ All jobs saved: {output_file} ({len(df_all)} jobs)")
    
# #     # Save tier-wise results
# #     for tier_key, jobs in tier_results.items():
# #         if jobs:
# #             df_tier = pd.DataFrame(jobs)
# #             output_file = f"results/{tier_key}_{timestamp}.xlsx"
# #             df_tier.to_excel(output_file, index=False)
# #             print(f"✅ {tier_key.upper()}: {output_file} ({len(df_tier)} jobs)")
# #         else:
# #             print(f"⚠️ {tier_key.upper()}: No jobs found")

# #     # ============================================================
# #     # SUMMARY
# #     # ============================================================
# #     print("\n" + "=" * 70)
# #     print("📊 FINAL SUMMARY")
# #     print("=" * 70)
    
# #     # Jobs by tier
# #     print("\n📌 Jobs by Tier:")
# #     for tier_key, jobs in tier_results.items():
# #         count = len(jobs)
# #         bar = "█" * min(30, count) + "░" * (30 - min(30, count))
# #         print(f"  {tier_key.upper()}: {bar} {count} jobs")
    
# #     # Jobs by source
# #     if all_jobs:
# #         print("\n📌 Jobs by Source:")
# #         sources = {}
# #         for job in all_jobs:
# #             source = job.get("Source", "Unknown")
# #             sources[source] = sources.get(source, 0) + 1
# #         for source, count in sorted(sources.items()):
# #             bar = "█" * min(30, count) + "░" * (30 - min(30, count))
# #             print(f"  {source:12}: {bar} {count} jobs")
    
# #     # Stats
# #     elapsed = (datetime.now() - START_TIME).total_seconds() / 60
# #     print(f"\n📌 Time taken: {elapsed:.1f} minutes")
# #     print(f"📌 Total jobs: {len(all_jobs)}")
    
# #     print("\n" + "=" * 70)
# #     print("✅ SCRAPING COMPLETE!")
# #     print("=" * 70)

# # if __name__ == "__main__":
# #     asyncio.run(main())