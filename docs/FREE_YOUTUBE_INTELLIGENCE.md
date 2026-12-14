# Free YouTube Intelligence Engine

This PR adds a small, read-only research foundation for Albiruni Studio.

## Free sources

1. **YouTube Data API v3**: search public videos and retrieve public video statistics.
   Configure a Google Cloud project, enable YouTube Data API v3, and set
   `YOUTUBE_DATA_API_KEY` in a local environment or approved secret store.
   No OAuth consent or channel write scope is used by this module.
2. **Google Trends web**: opens the official free Explore page for Indonesia.
   Google Trends API access is currently limited to alpha testers, so this PR
   does not depend on the restricted API or scrape the Trends website.
3. **YouTube Studio**: private channel analytics remain available directly to
   the channel owner. A future integration can request only
   `yt-analytics.readonly` via OAuth, after a separate security review.

## API cost and quota discipline

Google's API quota is metered in quota units, not a paid vidIQ subscription.
Search requests are relatively quota-expensive, so use a small number of
targeted searches, keep `max_results` between 1 and 25, and cache results in a
future UI layer. Check the current project quota in Google Cloud Console before
increasing volume. This code does not schedule background searches.

## Data and security boundary

- Public video metadata and statistics only.
- API key is read from environment and is never returned in result objects or
  logs; never commit it to Git.
- No YouTube OAuth, upload, edit, delete, comment, or publishing permissions.
- No requests to vidIQ, paid analytics providers, or unofficial scraping APIs.
- The module has no effect on the existing content-production workflow.
- No production secrets, workflow schedules, Drive operations, YouTube uploads,
  or production deployment are changed.

## Functions

- `search_public_videos(query, max_results=10, region_code="ID")`
- `google_trends_explore_url(query, geo="ID")`
- `parse_google_trends_csv(csv_text)`

The CSV parser accepts an export the user downloads manually from Google Trends;
it does not access Google accounts or perform network calls.

## Tests

```bash
python -m unittest discover -s tests -p 'test_youtube_research.py'
```

Tests use fake API responses and do not make network requests.
