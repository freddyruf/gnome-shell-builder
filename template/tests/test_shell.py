"""Every surface opens in both schemes without an error, and leaves a picture in shots/ to look at."""
import pytest

import build
from shoot import shoot
from surfaces import SURFACES


@pytest.mark.parametrize('name', SURFACES)
def test_surface(surfaces, name):
    (build.ROOT / 'shots').mkdir(exist_ok=True)
    _, errors = shoot(surfaces, name, build.ROOT / 'shots')
    assert not errors
