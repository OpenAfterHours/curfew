from ..core import compute  # relative level 2 -> solo.core

from ....toofar import escapes  # relative level 4 -> beyond top-level (diagnostic)


def helper() -> str:
    return compute() + escapes()
