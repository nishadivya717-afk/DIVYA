# Setup

Your repository is `nishadivya717-afk/nishadivya717-afk` (it must be public).

## 1. Add the files
Unzip, then upload everything to the root of that repository (**Add file → Upload files**).
The package has no `README.md`, so your existing one is not overwritten.

The `.github` folder is hidden on many computers and may be skipped. If so, use
**Add file → Create new file**, type `.github/workflows/update-cards.yml` as the name,
and paste the file's contents.

## 2. Allow the workflow to commit
**Settings → Actions → General → Workflow permissions → Read and write permissions → Save.**

## 3. Run it
**Actions → Update profile cards → Run workflow.**

It fetches your data, rebuilds the cards and adds them at the top of your README, between
`<!-- CARDS:START -->` and `<!-- CARDS:END -->`. Your old content stays below, and a copy is
saved as `README.backup.md`. Delete any old sections that now repeat the cards.
After this it runs daily at about 06:00 IST (GitHub may start it late).

## Tokens
No token setup is needed: the workflow uses the built-in `GITHUB_TOKEN`.

Optional, only if the numbers differ from what you see when logged in:
1. GitHub **Settings → Developer settings → Personal access tokens → Tokens (classic)**.
2. Generate a token with only the `read:user` scope and an expiry date.
3. In the repository: **Settings → Secrets and variables → Actions → New repository secret**,
   named `PROFILE_TOKEN`.

To include private contribution counts, also turn on **Private contributions** in your
profile's contribution settings. Never put a token in a file. If a token expires, delete the
secret or replace it.

## Run on your computer (optional)
    pip install -r requirements.txt
    export GH_TOKEN=your_token          # PowerShell: $env:GH_TOKEN="your_token"
    python scripts/fetch_data.py
    python generate_cards.py            # STATIC=1 python generate_cards.py for screenshots
                                        # PowerShell: $env:STATIC="1"; python generate_cards.py
Static mode overwrites `cards/`; run it again without `STATIC` before committing.

## Customise (`config.json`)
- `featured_repos`: repository names in the order you want. If empty: your pinned
  repositories, otherwise your most recently pushed public non-fork ones (`max_repos`).
- `theme`: colours. `fonts`: font files (TTF or OTF).
- Portrait: add a real photo as `assets/portrait.jpg` (square, under 300 KB). Without it, no portrait is shown.

## Data file (`data/contributions.json`)
Filled by `scripts/fetch_data.py`; do not edit by hand. Shape:

    {
      "schema_version": 1,
      "username": "string",
      "generated_at": "ISO 8601 UTC, or null before first sync",
      "total_contributions": "integer, or null",
      "days": [{"date": "YYYY-MM-DD", "count": "integer", "level": "0-4"}],
      "repositories": [{"name": "string", "description": "string", "url": "string",
                        "languages": [{"name": "string", "share": "0-1"}]}]
    }

## Notes
- GitHub can disable scheduled workflows in a repository with no activity for 60 days; re-enable it in Actions.
- Each card is a separate image, so the top-to-bottom stagger is timed from page load; cards further
  down may finish animating before you scroll to them.
- The monthly chart's first month can be partial.
- Fonts are Poppins and Inter (SIL Open Font License, see `fonts/LICENSE.txt`).
