import json


def secret() -> str:
    return json.dumps({"secret": True})
