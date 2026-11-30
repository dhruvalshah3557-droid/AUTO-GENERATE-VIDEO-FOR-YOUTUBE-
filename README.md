# Colour Diam Conversion Studio

Auto-generates professional branding films and ad content for
[Colour Diam](https://www.colourdiam.com).

Every video is built to convert:

1. Register — https://www.colourdiam.com/register
2. Shop — https://www.colourdiam.com/product
3. Enquire — https://www.colourdiam.com/contactus

## Beat engine

Beat tracking uses [Meteor8/beats-synced-video-generator](https://github.com/Meteor8/beats-synced-video-generator)
(librosa HPSS). Vendored in `vendor/beats-synced-video-generator`.

Extra motion template: `vendor/remotion-template`.

## Generate ads

```bash
pip3 install --break-system-packages -r requirements.txt
python3 generate.py --campaign register --format vertical
python3 generate.py --campaign shop --format vertical
python3 generate.py --campaign enquire --format vertical
python3 generate.py --campaign register --format horizontal
python3 generate.py --campaign register --format square
python3 generate.py --all
```

Output: `output/colourdiam_<campaign>_<format>.mp4` plus caption and YouTube copy.

## Trend radar and auto upload

Find jewellery demand, rank it, render one ad, and prepare or publish it:

```bash
# Rank live trends without rendering
python3 scripts/auto_trending.py --plan-only --region US

# Render the best trend and write a safe dry-run upload plan
python3 scripts/auto_trending.py --format vertical

# Publish with the official YouTube Data API
python3 scripts/auto_trending.py --upload --privacy public
```

Optional environment variables, owned by the Colour Diam channel:

```bash
YOUTUBE_API_KEY=...
YOUTUBE_CLIENT_ID=...
YOUTUBE_CLIENT_SECRET=...
YOUTUBE_REFRESH_TOKEN=...
```

- `YOUTUBE_API_KEY` enables niche YouTube search and the most-popular chart.
- Without it, the radar uses Google Trends RSS, then evergreen colour diamond angles.
- Uploads use OAuth authorized by the channel owner, one video per run.
- A SHA-256 ledger in `output/uploads/ledger.json` prevents duplicate uploads.
- `--dry-run` is the default behavior until `--upload` is passed.

## Growth

`generator/growth.py` builds a seven-day organic calendar, best posting times,
SEO checks, community rules, and compliance rules. The studio shows it under
Trend radar. Growth is organic only: no bought followers, no engagement pods,
no automated likes/follows/comments.

```bash
python3 -m generator.growth
```

## Tests

```bash
PYTHONPATH=. python3 tests/test_pillow_compat.py
PYTHONPATH=. python3 tests/test_campaigns.py
PYTHONPATH=. python3 tests/test_trends.py
PYTHONPATH=. python3 tests/test_growth_upload.py
```

## Studio

```bash
python3 app.py
```

## Auto-save to GitHub

```bash
bash scripts/save_to_github.sh "message"
```

Remote: https://github.com/dhruvalshah3557-droid/AUTO-GENERATE-VIDEO-FOR-YOUTUBE-

## Brand

- www.colourdiam.com
- +852 96440155
- Free shipping and returns, 100% money back, lifetime warranty, GIA, family since 1984
