"""The desktop fits other screens than the drawn one, and what people choose in Settings. Pictures in shots/adapt/."""
import pytest

import build
from adapt import CASES, adapt


@pytest.mark.parametrize('case', CASES)
def test_it_fits(design, case):
    assert not adapt(case, design, build.ROOT / 'shots/adapt')
