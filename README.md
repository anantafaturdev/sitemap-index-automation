# Google Auto Index

Automatically check the Google index status of all articles from your sitemap, and submit indexing requests for unindexed URLs via the Google Indexing API.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Place your service account key in the project root
#    (e.g., psychic-droplet-318423-7b5768615494.json)

# 3. Edit config.json > point to your key file and sitemap

# 4. Dry run - verify sitemap parsing works
python main.py --urls-only

# 5. Check index status of all URLs
python main.py check

# 6. Check and submit indexing for unindexed URLs
python main.py submit
```

## Features

- **Parse sitemaps** - fetches URLs from any sitemap XML (supports nested sitemap indexes)
- **Check index status** - uses the [Google Search Console URL Inspection API](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect)
- **Submit indexing requests** - uses the [Google Indexing API](https://developers.google.com/search/apis/indexing-api/v3/) to request re-indexing
- **Detailed reports** - generates CSV and JSON reports with per-URL status, verdict, crawl timestamps, and errors
- **Rate-limited** - configurable delay between API calls to stay within quota

---

## Prerequisites

### 1. Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project (or use an existing one, e.g., `psychic-droplet-318423`)
3. **Enable the required APIs**:
   - [Search Console API](https://console.cloud.google.com/apis/library/searchconsole.googleapis.com)
   - [Indexing API](https://console.cloud.google.com/apis/library/indexing.googleapis.com)
4. Go to **IAM & Admin > Service Accounts**
5. Create a service account (e.g., `google-search-console`)
6. Generate a JSON key > download it into the project root
7. Copy the service account email - you'll need it in the next step

### 2. Google Search Console

1. Go to [Google Search Console](https://search.google.com/search-console/)
2. Select your verified property (e.g., `anantafatur.dev`)
3. Go to **Settings > Users & Permissions**
4. Click **Add user**
5. Paste the service account email (e.g., `google-search-console@psychic-droplet-318423.iam.gserviceaccount.com`)
6. Set permission to **Full** (Owner is required for the Indexing API)

---

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Edit `config.json`:

```json
{
    "service_account_key_path": "psychic-droplet-318423-7b5768615494.json",
    "site_url": "sc-domain:anantafatur.dev",
    "sitemap_url": "https://anantafatur.dev/sitemap-posts.xml",
    "output_dir": "reports",
    "request_delay_seconds": 1.0
}
```

| Field | Description |
|---|---|
| `service_account_key_path` | Path to your Google service account JSON key (relative to config) |
| `site_url` | Search Console property - `sc-domain:example.com` for domain, `https://example.com` for URL-prefix |
| `sitemap_url` | Full URL to your sitemap XML |
| `output_dir` | Directory where reports will be saved |
| `request_delay_seconds` | Delay between API calls to avoid rate limiting |

---

## Usage

```bash
python main.py <action> [options]
```

### Actions

| Command | Description |
|---|---|
| `check` | Check index status of all sitemap URLs > generates report |
| `submit` | Check status first, then submit indexing request **only for unindexed URLs** |
| `submit-all` | Submit indexing request for **all** URLs (regardless of current status) |
| `check-submit` | Alias for `submit` - check first, then auto-submit unindexed URLs |

### Options

| Flag | Description |
|---|---|
| `--config PATH` | Custom config file path (default: `config.json`) |
| `--delay SECONDS` | Override the delay between API requests |
| `--dry-run` | Parse sitemap and list URLs but don't call any API |
| `--urls-only` | Print extracted URLs from the sitemap and exit |

### Examples

```bash
# Quick check: list URLs parsed from the sitemap
python main.py --urls-only

# Preview what would be processed without calling Google APIs
python main.py check --dry-run

# Full check with custom delay
python main.py check --delay 2.0

# Check and submit only unindexed URLs
python main.py submit

# Bulk submit all URLs (use sparingly - quota is 200/day)
python main.py submit-all
```

---

## Output

Reports are saved to the configured `output_dir` (default: `reports/`) with timestamps:

```
reports/
├── check_20260817_214500.csv        # Per-URL index status
├── check_20260817_214500.json       # Summary with counts
├── submit_20260817_214530.csv       # Check results + submission details
└── submit_20260817_214530.json
```

### CSV Columns

| Column | Description |
|---|---|
| `url` | The inspected URL |
| `coverage_state` | Index coverage state (see table below) |
| `verdict` | Google's verdict (PASS / FAIL / NEUTRAL) |
| `indexing_allowed` | Whether the URL can be indexed |
| `page_fetch_state` | Whether Google successfully fetched the page |
| `robots_txt_state` | Whether robots.txt allows crawling |
| `crawled_self` | Timestamp of last crawl |
| `error` | Error message if the API call failed |
| `checked_at` | When the check was performed |

### Coverage States

| State | Meaning |
|---|---|
| `Submitted and indexed` | URL is indexed and served in search results |
| `Discovered - currently not indexed` | URL discovered but not yet submitted for indexing |
| `Crawled - currently not indexed` | URL crawled but not included in the index |
| `Server error (5xx)` | Google encountered a server error when crawling |

---

## Project Structure

```
google-auto-index/
├── main.py                 # CLI entry point
├── config.json             # Configuration
├── requirements.txt        # Python dependencies
├── README.md
├── service-account-key.json  # Google service account key (gitignored)
└── src/
    ├── __init__.py
    ├── sitemap_parser.py   # Sitemap XML fetcher & parser
    ├── google_services.py  # Google APIs client (inspection + indexing)
    └── reporter.py         # CSV & JSON report generator
```

---

## Troubleshooting

### "Google Search Console API has not been used in project"

The API is not enabled. Go to:

```
https://console.developers.google.com/apis/api/searchconsole.googleapis.com/overview?project=YOUR_PROJECT_ID
```

Click **Enable** and wait a few minutes for propagation.

### "Google Indexing API has not been used"

Same as above - enable the Indexing API:

```
https://console.developers.google.com/apis/api/indexing.googleapis.com/overview?project=YOUR_PROJECT_ID
```

### "The caller does not have permission"

The service account is not an owner of the Search Console property. Go to **Settings → Users & Permissions** in Search Console and add the service account email with **Full** permission.

### "Request contains an invalid argument" / 400

Check that `site_url` in `config.json` matches your Search Console property exactly. Domain properties use `sc-domain:example.com`, URL-prefix properties use `https://example.com`.

---

## Limitations

- **Indexing API quota**: 200 URLs per day by default (can request an increase in Google Cloud Console)
- **No guarantee**: Submitting via the API does not guarantee immediate indexing - Google still decides when and whether to crawl
- **Rate limits**: Quota is shared across all Indexing API calls. Keep the delay at 1 second or higher
- **Python 3.8+**: Requires Python 3.8 or later (Python 3.10+ recommended to avoid deprecation warnings)