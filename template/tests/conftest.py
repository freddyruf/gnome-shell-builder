import resource
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build  # noqa: E402
from desktop import Desktop  # noqa: E402
from surfaces import Surfaces  # noqa: E402

# A program that crashes in a test must not become a crash report on the desktop: 1 keeps the kernel from calling the handler.
resource.setrlimit(resource.RLIMIT_CORE, (1, resource.getrlimit(resource.RLIMIT_CORE)[1]))


@pytest.fixture(scope='session')
def design(tmp_path_factory):
    return build.build(tmp_path_factory.mktemp('design') / 'build')


@pytest.fixture(scope='session')
def surfaces(design):
    """Your desktop, running without a screen."""
    with Desktop(design=design) as desktop:
        yield Surfaces(desktop)
