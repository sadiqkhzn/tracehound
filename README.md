# tracehound

Hunt a username's trail across the public web and judge each hit.

`tracehound` checks whether a handle exists on dozens of platforms at once, then
scores each page — **found**, **not found**, **maybe**, or **error** — with a
short, readable reason for every verdict. It is async, dependency-light, and
built so the detection logic can be tested without touching the network.

> For research, security assessments, and checking your own footprint. Use it
> only against targets you are authorised to investigate.

## Install

```bash
pip install -e ".[dev]"      # from a checkout
```

Requires Python 3.10+.

## Usage

```bash
tracehound octocat                     # scan the bootstrap catalogue
tracehound octocat --only-found        # show only hits
tracehound octocat --json              # full machine-readable report
tracehound octocat -o results --format json,csv
tracehound octocat --sites my_sites.json -c 100 -t 8
```

A custom catalogue is a JSON file of URL templates, each with a `{}` placeholder:

```json
{ "sites": { "github": "https://github.com/{}", "reddit": "https://www.reddit.com/user/{}" } }
```

## Library

```python
import asyncio
from tracehound import api

async def main() -> None:
    report = await api.scan("octocat")
    print(report["summary"])

asyncio.run(main())
```

`api.scan` returns the same structure the CLI writes with `--json`, so code built
on a saved report and code built on a live scan see identical data.

## How a verdict is reached

1. Fetch the profile URL (retry with capped backoff; per-domain pacing).
2. Extract plain numeric features from the HTML and response metadata.
3. Score them into a probability and cut it into a verdict with two thresholds.
4. Downgrade over-confident calls: anti-bot walls and unavailable responses
   become **maybe** rather than a false **found** or **not found**.

Outbound requests are pinned to public addresses — scheme, every redirect hop,
and the resolved IP are all validated — so a crafted page cannot steer a scan at
private infrastructure.

## Architecture

```
engine/      scan coordination, fetch seam, features, detector, SSRF guard
catalog/     site catalogue loading and validation
report/      JSON and CSV exporters
interfaces/  the command-line interface (service layer to follow)
api.py       the stable programmatic surface
```

The network lives behind one injectable `Fetcher`, so the entire pipeline runs
deterministically off canned responses in the test suite.

## License

MIT © 2026 Sadiq Khan
