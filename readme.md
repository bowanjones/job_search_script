# 🚀 Job Search Script Scraper (Indian Version)

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Active-brightgreen.svg)]()

A powerful, interactive job scraper specifically customized for the **Indian job market** and **fresher job seekers (2025 passouts)**. Scrapes jobs from LinkedIn, Indeed, and Naukri with intelligent filtering for entry-level positions.

---

## 📋 Table of Contents

- [📖 Overview](#-overview)
- [✨ Key Features](#-key-features)

---

## HOW TO USE

- [📖 Overview](#-overview)
  ## 📖 Overview

### Key Capabilities:

- ✅ Scrapes 3 major job platforms (LinkedIn, Indeed, Naukri)
- ✅ Filters for fresher-friendly roles automatically
- ✅ Interactive tier-based and time-based search
- ✅ Saves results as Excel files
- ✅ Can be stopped anytime with CTRL+C (saves partial progress)

## ✨ Key Features

### 🌐 Multi-Platform Support

| Platform     | Status     | Description                      |
| ------------ | ---------- | -------------------------------- |
| **LinkedIn** | ✅ Working | Professional networking platform |
| **Indeed**   | ✅ Working | Global job board                 |
| **Naukri**   | ✅ Working | India's #1 job portal            |

### 🎯 Intelligent Filtering

- **Tier-Based Search**: Choose from:
  - **Tier 1** - Perfect Match (80-90% match)
  - **Tier 2** - Strong Fit (Needs interview prep)
  - **Tier 3** - Stretch (Expect tougher rounds)
  - **All Tiers** - Everything combined

### ⏰ Smart Time Filters

Search jobs by recency:

- Last 1 hour
- Last 3 hours
- Last 6 hours
- Last 12 hours
- Last 24 hours
- Last 2 days

### 🎓 Fresher-Friendly Filtering

Automatically filters jobs with keywords:

- fresher, intern, internship
- entry level, graduate
- 0-1 years, 1-2 years, 0-2 years
- trainee, junior, associate

### 📊 Interactive & User-Friendly

- **Interactive Prompts**: Choose what to scrape before running
- **Progress Bars**: See real-time progress for each platform and page
- **CTRL+C Stop & Save**: Press anytime to save partial results
- **Auto-Save**: Results saved as Excel files in `results/` folder
- **Partial Results**: Files saved with `_PARTIAL` suffix when stopped early

### 🛡️ Anti-Detection Features

- **Stealth Mode**: Avoids detection and blocking
- **Cloudflare Handling**: Automatic detection and retry
- **Human-like Scrolling**: Mimics real user behavior
- **Random Delays**: Natural timing between requests
