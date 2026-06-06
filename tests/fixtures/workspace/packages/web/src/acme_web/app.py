import requests  # LEAK: only acme-core declares requests, acme-web does not

import bs4  # UNDECLARED: declared by no member

from acme_core.engine import run  # first-party cross-member import (fine)


def serve() -> str:
    soup = bs4.BeautifulSoup("<html></html>", "html.parser")
    return requests.get("https://example.invalid").text + run() + str(soup)
