"""Check the SPARC Feed catalog without making network requests."""

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


CATALOG = Path(__file__).resolve().parents[1] / "home-feed-catalog.json"
COMMON = {"id", "name", "topic", "site", "region", "kind", "default"}
KIND_FIELDS = {
    "rss": {"rss"},
    "website": {"articlePath"},
    "wechat": {"wechatBiz", "wechatRss", "wechatRssMirror"},
}


def check_url(value):
    if not isinstance(value, str) or any(char.isspace() for char in value):
        raise ValueError("expected an HTTPS URL")
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError("expected an HTTPS URL without user info")


def check_catalog(nodes):
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("expected a nonempty array")
    ids = set()
    for index, node in enumerate(nodes, 1):
        try:
            if not isinstance(node, dict):
                raise ValueError("expected an object")
            for key in COMMON - {"default"}:
                if not isinstance(node.get(key), str) or not node[key].strip():
                    raise ValueError(f"{key} must be a nonempty string")
            feed_id = node["id"]
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", feed_id) or feed_id in ids:
                raise ValueError(f"invalid or duplicate id {feed_id!r}")
            ids.add(feed_id)
            if "default" in node and not isinstance(node["default"], bool):
                raise ValueError("default must be a boolean")
            kind = node["kind"]
            if kind not in KIND_FIELDS or node.keys() - COMMON - KIND_FIELDS[kind]:
                raise ValueError("unknown kind or fields")
            check_url(node["site"])
            if kind == "rss":
                check_url(node.get("rss"))
            elif kind == "website":
                path = node.get("articlePath")
                if not isinstance(path, str) or not path.startswith("^/"):
                    raise ValueError("articlePath must be a pattern anchored at '/'")
                re.compile(path)
            elif node.keys() & KIND_FIELDS["wechat"] or node.get("default"):
                if not isinstance(node.get("wechatBiz"), str) or not node["wechatBiz"].strip():
                    raise ValueError("indexed WeChat accounts require wechatBiz")
                check_url(node.get("wechatRss"))
                check_url(node.get("wechatRssMirror"))
        except (ValueError, re.error) as error:
            raise ValueError(f"entry {index}: {error}") from error


def main():
    try:
        nodes = json.loads(CATALOG.read_text(encoding="utf-8"))
        check_catalog(nodes)
    except (OSError, ValueError) as error:
        print(f"{CATALOG.name}: {error}", file=sys.stderr)
        return 1
    print(f"{CATALOG.name}: {len(nodes)} sources passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
