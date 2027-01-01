"""Test setup."""

from pathlib import Path

import custom_components
import pytest

# The test framework brings its own custom_components package: add ours to it.
custom_components.__path__.append(
    str(Path(__file__).parent.parent / "custom_components")
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock, enable_custom_integrations):
    """Load mc3000 from custom_components; the recorder must exist first."""
