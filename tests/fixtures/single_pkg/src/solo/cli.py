from solo.core import compute  # first-party intra; `compute` is an attr -> edge to solo.core

import nonexistent_xyz  # not stdlib, not in env -> UNKNOWN


def main() -> str:
    return compute() + nonexistent_xyz.run()
