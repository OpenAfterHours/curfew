import json
import os


def compute() -> str:
    return os.getcwd() + json.dumps({})
