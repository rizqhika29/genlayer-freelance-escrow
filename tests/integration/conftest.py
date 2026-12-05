"""Pace the integration suite against the hosted Studio's request budget.

The hosted Studio allows 30 requests per minute per address. A suite that opens a
burst of writes on one address is refused mid-run even when the contract and the
fee schedule are right, so each test pauses before it starts and the requests
spread over the minute instead of arriving together.
"""

import time

import pytest


@pytest.fixture(autouse=True)
def pace_the_studio():
    time.sleep(3)
