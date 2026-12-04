from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

from dima_auto.models import Post

USER_AGENT = "dima-auto/0.1 (INSA Toulouse research; local DIMA annotation)"
POST_SELECTORS = (
    "div.post",
    "article.post",
    "article.message",
    "li.post",
    "div.forum-post",
    "div.message",
)
AUTHOR_SELECTORS = ".author, .username, .poster, .user-name"


def load_posts(source: str, *, respect_robots: bool = True) -> list[Post]:
    if source.startswith(("http://", "https://")):
        html = fetch_url(source, respect_robots=respect_robots)
        return posts_from_html(html, source=source)
    path = Path(source)
    if not path.is_file():
        raise SystemExit(f"Fichier introuvable : {source}")
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8")
    if suffix in {".html", ".htm"}:
        return posts_from_html(raw, source=str(path))
    if suffix == ".json":
        return posts_from_json(raw, source=str(path))
    if suffix in {".txt", ".md"}:
        return posts_from_text(raw, source=str(path))
    raise SystemExit(
        "Format non reconnu. Attendu : URL http(s), .html, .json ou .txt."
    )


def fetch_url(url: str, *, respect_robots: bool = True, timeout: float = 20) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise SystemExit(f"URL refusée : {url}")
    if respect_robots:
        allowed, reason = robots_allows(url, timeout=timeout)
        if not allowed:
            raise SystemExit(f"Récupération refusée pour {url}. {reason}")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code} pour {url}") from exc
    except URLError as exc:
        raise SystemExit(f"Échec réseau pour {url} : {exc.reason}") from exc


def robots_allows(url: str, *, timeout: float = 15) -> tuple[bool, str]:
    """Respect robots.txt. Un robots.txt illisible bloque, un 404 autorise."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    request = Request(robots_url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            body = response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        if exc.code == 404:
            return True, "pas de robots.txt (404), récupération autorisée"
        return False, f"robots.txt renvoyé en HTTP {exc.code}, récupération annulée"
    except URLError as exc:
        return False, f"robots.txt illisible ({exc.reason}), récupération annulée"
    if status == 404:
        return True, "pas de robots.txt (404), récupération autorisée"
    if status >= 400:
        return False, f"robots.txt renvoyé en HTTP {status}, récupération annulée"
    from urllib.robotparser import RobotFileParser

    parser = RobotFileParser()
    parser.parse(body.splitlines())
    if parser.can_fetch(USER_AGENT, url):
        return True, "autorisé par robots.txt"
    return False, "interdit par robots.txt pour cet agent"


def posts_from_html(html: str, *, source: str) -> list[Post]:
    soup = BeautifulSoup(html, "html.parser")
    nodes = _post_nodes(soup)
    posts: list[Post] = []
    for index, node in enumerate(nodes, start=1):
        author_node = node.select_one(AUTHOR_SELECTORS)
        author = author_node.get_text(" ", strip=True) if author_node else None
        paragraphs = node.find_all("p")
        if paragraphs:
            text = "\n".join(p.get_text(" ", strip=True) for p in paragraphs if p.get_text(strip=True))
        else:
            text = node.get_text(" ", strip=True)
            if author and text.startswith(author):
                text = text[len(author) :].strip()
        text = _clean(text)
        if not text:
            continue
        posts.append(
            Post(
                id=node.get("id") or f"post-{index}",
                text=text,
                author=author,
                source=source,
            )
        )
    if posts:
        return posts
    # Pas de structure de fil : un seul document, signalé comme tel.
    text = _clean(soup.get_text("\n", strip=True))
    if not text:
        raise SystemExit("Aucun texte exploitable dans le HTML.")
    return [Post(id="document-1", text=text, source=source)]


def _post_nodes(soup: BeautifulSoup) -> list:
    for selector in POST_SELECTORS:
        nodes = soup.select(selector)
        if len(nodes) >= 1:
            return nodes
    return []


def posts_from_json(raw: str, *, source: str) -> list[Post]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"JSON illisible : {exc}") from exc
    if isinstance(data, dict) and isinstance(data.get("posts"), list):
        rows = data["posts"]
    elif isinstance(data, list):
        rows = data
    else:
        raise SystemExit("JSON attendu : une liste de messages, ou un objet {\"posts\": [...]}.")
    posts: list[Post] = []
    for index, row in enumerate(rows, start=1):
        if isinstance(row, str):
            text = _clean(row)
            post_id = str(index)
            author = None
            timestamp = None
        elif isinstance(row, dict):
            text = _clean(_first(row, ("text", "content", "body", "message")))
            post_id = str(_first(row, ("id", "post_id")) or index)
            author = _first(row, ("author", "username", "user"))
            timestamp = _first(row, ("timestamp", "date", "created_at"))
            if author is not None:
                author = str(author)
            if timestamp is not None:
                timestamp = str(timestamp)
        else:
            raise SystemExit(f"Message JSON n°{index} : objet ou chaîne attendu.")
        if not text:
            continue
        posts.append(Post(id=post_id, text=text, author=author, timestamp=timestamp, source=source))
    if not posts:
        raise SystemExit("Aucun message dans le JSON.")
    return posts


def posts_from_text(raw: str, *, source: str) -> list[Post]:
    blocks = [block.strip() for block in re.split(r"\n\s*\n", raw) if block.strip()]
    if not blocks:
        raise SystemExit("Fichier texte vide.")
    return [
        Post(id=str(index), text=_clean(block), source=source)
        for index, block in enumerate(blocks, start=1)
    ]


def _first(row: dict, keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def _clean(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", text)).strip()
