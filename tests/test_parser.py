"""Unit tests for IPS portal HTML parsing and overfeed detection."""

import os
import sys
from datetime import datetime

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from ips_api.const import STATUS_ALERT
from ips_api.exceptions import ParseError
from ips_api.parser import (
    extract_login_action_field,
    parse_controllers_list,
    parse_device_detail,
    state_is_overfeed,
)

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


def test_parse_device_detail():
    reading = parse_device_detail(_load('device_detail.html'))

    assert reading.ph == 7.25
    assert reading.orp == 590
    assert reading.ph_setpoint == 7.3
    assert reading.orp_setpoint == 775
    assert reading.ph_state == "Normal - No Flow"
    assert reading.orp_state == "Low Alert - Demand - No Flow"
    assert reading.timestamp == datetime(2026, 12, 10, 22, 21, 20)
    # No overfeed, but state is known -> False (not None)
    assert reading.ph_overfeed is False
    assert reading.orp_overfeed is False


def test_parse_device_detail_overfeed():
    reading = parse_device_detail(_load('device_detail_overfeed.html'))

    assert reading.ph_state == "Overfeed - No Flow"
    assert reading.orp_state == "Demand, Overfeed - No Flow"
    assert reading.ph_overfeed is True
    assert reading.orp_overfeed is True


def test_parse_device_detail_rejects_login_page():
    with pytest.raises(ParseError):
        parse_device_detail(_load('login.html'))


def test_parse_controllers_list():
    controllers = parse_controllers_list(_load('dashboard.html'))

    assert len(controllers) == 1
    c = controllers[0]
    assert c.controller_id == "CON000001709"
    assert c.name == "Project Oxbow"
    assert c.status == STATUS_ALERT
    assert c.current_reading.ph == 7.25
    assert c.current_reading.orp == 590
    assert c.current_reading.ppm is None
    assert c.current_reading.temperature is None
    assert c.last_reading_time == datetime(2026, 12, 10, 22, 21, 20)
    assert c.last_alert_time == datetime(2026, 12, 10, 5, 18, 18)


def test_extract_login_action_field():
    assert extract_login_action_field(_load('login.html')) == (
        "$ACTION_ID_401de21f9967003a32bb2de943f2979a5bf8d89575"
    )
    assert extract_login_action_field(_load('dashboard.html')) is None
