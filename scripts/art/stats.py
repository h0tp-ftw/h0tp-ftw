"""Live numbers for the project cards, with every fallback we could think of.

Order of trust for each repository:
    1. the GitHub API, asked now              (source: "live")
    2. the numbers published last time        (source: "published"; stats.json on the output branch)
    3. the numbers committed in data/stats.json (source: "committed")
    4. nothing known                          (source: "none"; the cards show no counts, the
                                              flagship a dash - never a made-up 0)

A failed or odd answer never replaces a good number: requests are retried,
and a reply only counts when it carries integer star and fork counts.
"""
import http.client
import json
import os
import time
import urllib.error
import urllib.request

API = os.environ.get("GITHUB_API_URL") or "https://api.github.com"     # Actions sets this variable
ATTEMPTS = 4
TIMEOUT = 20
MAX_WAIT = 30          # never sleep longer than this between attempts


class FetchError(Exception):
    pass


def _wait_for(err, attempt):
    """Seconds to wait before the next attempt, or None to give up."""
    if isinstance(err, urllib.error.HTTPError):
        code = err.code
        headers = err.headers or {}
        if code in (403, 429):
            retry_after = headers.get("Retry-After")
            if retry_after and str(retry_after).isdigit():
                wait = int(retry_after)
            elif headers.get("X-RateLimit-Remaining") == "0":
                reset = headers.get("X-RateLimit-Reset", "")
                wait = int(reset) - int(time.time()) + 1 if str(reset).isdigit() else MAX_WAIT + 1
            elif code == 429:
                wait = 2 ** attempt
            else:
                return None                     # a plain 403: not going to change
            return wait if 0 <= wait <= MAX_WAIT else None
        if code >= 500:
            return min(MAX_WAIT, 2 ** attempt)
        return None                             # 404 and friends: retrying will not help
    return min(MAX_WAIT, 2 ** attempt)          # network trouble, timeout, bad JSON


def get_json(url, token=None, opener=None, sleep=time.sleep, attempts=ATTEMPTS):
    """GET a JSON document with retries. Raises FetchError when it cannot."""
    opener = opener or urllib.request.urlopen
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-cards",
               "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    last = None
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with opener(req, timeout=TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as err:
            # HTTPException covers a reply cut off half-way (IncompleteRead) and other broken replies
            last = err
            wait = _wait_for(err, attempt)
            if wait is None or attempt == attempts:
                break
            sleep(wait)
    raise FetchError(f"{url}: {type(last).__name__}: {last}")


def _count(value):
    """A star/fork count we are willing to print, else None."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def fetch_repo(repo, token=None, **kw):
    """{'stars', 'forks', 'language'} for 'owner/name', or FetchError."""
    data = get_json(f"{API}/repos/{repo}", token, **kw)
    if not isinstance(data, dict):
        raise FetchError(f"{repo}: unexpected reply")
    stars, forks = _count(data.get("stargazers_count")), _count(data.get("forks_count"))
    if stars is None or forks is None:
        raise FetchError(f"{repo}: reply without star/fork counts")
    lang = data.get("language")
    return {"stars": stars, "forks": forks, "language": lang if isinstance(lang, str) else None}


def read_known(path):
    """Read a stats.json ({'repos': {repo: {'stars', 'forks'}}}); {} if unusable."""
    try:
        with open(path, encoding="utf-8") as f:
            repos = json.load(f).get("repos", {})
    except (OSError, ValueError, AttributeError):
        return {}
    good = {}
    if isinstance(repos, dict):
        for repo, entry in repos.items():
            if isinstance(entry, dict) and _count(entry.get("stars")) is not None:
                good[repo] = {"stars": entry["stars"], "forks": _count(entry.get("forks")) or 0,
                              "language": entry.get("language") if isinstance(entry.get("language"), str) else None}
    return good


def gather(repos, live=False, token=None, published=None, committed=None, fetch=fetch_repo, log=print):
    """Numbers for every repo in 'repos', each tagged with where it came from."""
    published, committed = published or {}, committed or {}
    out = {}
    for repo in repos:
        entry, note = None, ""
        if live:
            try:
                entry = dict(fetch(repo, token), source="live")
            except Exception as err:               # whatever went wrong with one repo stays with that repo
                note = str(err) if isinstance(err, FetchError) else f"{repo}: {type(err).__name__}: {err}"
                log(f"  ! {note}")
        if entry is None and repo in published:
            entry = dict(published[repo], source="published")
        if entry is None and repo in committed:
            entry = dict(committed[repo], source="committed")
        if entry is None:
            entry = {"stars": 0, "forks": 0, "language": None, "source": "none"}
        if note:
            entry["note"] = note
        out[repo] = entry
    return out


def dump(stats, when):
    """stats.json text for the output branch (and for data/stats.json)."""
    repos = {repo: {"stars": s["stars"], "forks": s["forks"], "language": s.get("language")}
             for repo, s in sorted(stats.items()) if s.get("source") != "none"}
    return json.dumps({"updated": when, "repos": repos}, indent=2, sort_keys=True) + "\n"
