import json
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape


RESULTS_DIR = Path(__file__).parent.parent.parent / "results"

_jinja = Environment(
    loader=PackageLoader("vintedbrands", "templates"),
    autoescape=select_autoescape(["html"]),
)


def _week_files(today: date) -> list[Path]:
    """Return existing daily files from Monday of the current ISO week up to today."""
    monday = today - timedelta(days=today.weekday())
    files = []
    for n in range((today - monday).days + 1):
        path = RESULTS_DIR / f"{monday + timedelta(days=n)}.json"
        if path.exists():
            files.append(path)
    return files


def load_seen_ids(today: date) -> set[str]:
    """Return string IDs of all articles seen this week (works for both int and str IDs)."""
    seen: set[str] = set()
    for path in _week_files(today):
        data = json.loads(path.read_text())
        seen.update(str(item["id"]) for item in data)
    return seen


def save_daily(articles: list, today: date) -> tuple[Path, Path]:
    """Save articles to JSON and HTML. Returns (json_path, html_path)."""
    RESULTS_DIR.mkdir(exist_ok=True)

    json_path = RESULTS_DIR / f"{today}.json"
    existing = json.loads(json_path.read_text()) if json_path.exists() else []
    existing_ids = {str(item["id"]) for item in existing}
    new_articles = [a for a in articles if str(a.id) not in existing_ids]
    new_dicts = [asdict(a) for a in new_articles]
    all_dicts = existing + new_dicts
    json_path.write_text(json.dumps(all_dicts, indent=2))

    html_path = RESULTS_DIR / f"{today}.html"
    html = _jinja.get_template("results.html").render(
        date=today.strftime("%A, %d %B %Y"),
        articles=new_articles,
    )
    html_path.write_text(html)

    return json_path, html_path
