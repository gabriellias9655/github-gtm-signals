# GitHub DevEx Signal Scanner

A small Python tool that finds public signals useful for technical outbound to platform and DevEx teams.

Built as a demo for GTM engineering workflows: enrich accounts with evidence from GitHub before writing personalized outreach.

## What it does

Given a list of GitHub organization names, the scanner checks public data and scores each org for signals like:

- Recent repository activity (proxy for engineering velocity)
- GitHub Actions usage (CI-heavy workflows)
- Large primary repos (monorepo-style footprints)
- Public engineering keywords in repo topics/descriptions

Output is a CSV you can import into Clay, HubSpot, or a simple CRM for research and sequencing.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
set GITHUB_TOKEN=ghp_your_token_optional
python enrich_signals.py --orgs facebook google kubernetes
```

Without a token, GitHub API rate limits are low (60 requests/hour). With a [personal access token](https://github.com/settings/tokens), you get 5,000/hour.

## Example output

| org | score | top_repo | stars | has_actions | recent_pushes_30d | notes |
|-----|-------|----------|-------|-------------|-------------------|-------|
| kubernetes | 87 | kubernetes/kubernetes | 110000+ | yes | high | Large monorepo, heavy CI |

See `sample_output.csv` for format.

## Why this exists

Aviator-style buyers (staff engineers, platform leads) ignore generic cold email. This tool helps research **actual engineering context** before outreach: CI usage, repo scale, and activity patterns.

Not affiliated with Aviator. Demo project by Ricardo Dizon Pozon.

## License

MIT
