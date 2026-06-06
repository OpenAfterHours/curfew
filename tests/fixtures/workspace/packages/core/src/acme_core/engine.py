import requests  # declared by acme-core -> OK

from acme_core import internal  # boundary violation: engine -> internal is forbidden


def run() -> str:
    return requests.get("https://example.invalid").text + internal.secret()
