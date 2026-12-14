"""Executable input/expected vectors backing the whitebox CFG appendix."""

import pytest

from tests.helpers.basis_path_cases import BasisCase, cases, execute


@pytest.mark.parametrize("case", cases(), ids=lambda case: case.id)
def test_whitebox_basis_vector(case: BasisCase) -> None:
    if case.error is not None:
        with pytest.raises(case.error):
            execute(case)
    else:
        assert execute(case) == case.expected
