"""Unit tests for DeviceDetail parsing and overfeed detection."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from ips_api.parser import parse_device_detail, state_is_overfeed

FIXTURES = os.path.join(os.path.dirname(__file__), 'fixtures')


def _load(name: str) -> str:
    with open(os.path.join(FIXTURES, name)) as f:
        return f.read()


@pytest.mark.parametrize(
    "state, expected",
    [
        ("Overfeed - No Flow", True),
        ("Demand, Overfeed - No Flow", True),
        ("over feed", True),  # spacing/case insensitive
        ("OVERFEED", True),
        ("Normal - No Flow", False),
        ("Low Alert - No Demand - No Flow", False),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_state_is_overfeed(state, expected):
    assert state_is_overfeed(state) is expected


def test_parse_device_detail_normal():
    reading = parse_device_detail(_load('device_detail_normal.html'))

    assert reading.ph == 7.20
    assert reading.orp == 725
    assert reading.temperature == 82
    assert reading.ph_setpoint == 7.3
    assert reading.orp_setpoint == 740
    assert reading.ph_state == "Normal - No Flow"
    assert reading.orp_state == "Demand, In Delay - No Flow"
    # No overfeed, but state is known -> False (not None)
    assert reading.ph_overfeed is False
    assert reading.orp_overfeed is False


def test_parse_device_detail_overfeed():
    reading = parse_device_detail(_load('device_detail_overfeed.html'))

    assert reading.ph_state == "Overfeed - No Flow"
    assert reading.orp_state == "Demand, Overfeed - No Flow"
    assert reading.ph_overfeed is True
    assert reading.orp_overfeed is True


def test_parse_device_detail_missing_state():
    # No state spans at all -> overfeed flags are None (unknown), not False
    html = '<html><body><span id="lblphNum">7.2</span></body></html>'
    reading = parse_device_detail(html)

    assert reading.ph_state is None
    assert reading.orp_state is None
    assert reading.ph_overfeed is None
    assert reading.orp_overfeed is None
