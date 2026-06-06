from solo import core  # absolute first-party; `core` is a submodule -> edge to solo.core

import yaml  # third-party -> PyYAML

from . import core as _core_again  # relative; resolves to solo.core (deduped)


def load() -> str:
    return core.compute() + yaml.__version__
