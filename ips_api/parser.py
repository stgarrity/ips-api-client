"""HTML parsing utilities for IPS Controllers."""

import re
from datetime import datetime
from typing import List, Optional

from bs4 import BeautifulSoup

from .const import STATUS_COLORS, STATUS_OFFLINE
from .exceptions import ParseError
from .models import PoolController, PoolReading

ACTION_FIELD_PREFIX = "$ACTION_ID_"


def extract_login_action_field(html: str) -> Optional[str]:
    """Return the name of the Next.js server-action field in the login form."""
    soup = BeautifulSoup(html, 'html.parser')
    for inp in soup.find_all('input', attrs={'name': True}):
        if inp['name'].startswith(ACTION_FIELD_PREFIX):
            return inp['name']
    return None


def parse_datetime(date_str: str) -> Optional[datetime]:
    """Parse datetime from IPS format.

    Args:
        date_str: Date string like "10/21/2025 11:20:21 AM"

    Returns:
        datetime object or None if parsing fails
    """
    if not date_str or not date_str.strip():
        return None

    try:
        return datetime.strptime(date_str.strip(), "%m/%d/%Y %I:%M:%S %p")
    except ValueError:
        try:
            # Try without seconds
            return datetime.strptime(date_str.strip(), "%m/%d/%Y %I:%M %p")
        except ValueError:
            return None


def parse_float(value: str) -> Optional[float]:
    """Parse float value, handling empty strings.

    Args:
        value: String value

    Returns:
        Float or None
    """
    if not value or not value.strip():
        return None

    try:
        return float(value.strip())
    except ValueError:
        return None


def parse_int(value: str) -> Optional[int]:
    """Parse int value, handling empty strings.

    Args:
        value: String value

    Returns:
        Int or None
    """
    if not value or not value.strip():
        return None

    try:
        return int(value.strip())
    except ValueError:
        return None


def extract_first_number(value: str) -> Optional[str]:
    """Extract the first numeric token from a string."""
    if not value or not value.strip():
        return None

    match = re.search(r'([0-9]+(?:\.[0-9]+)?)', value)
    if not match:
        return None

    return match.group(1)


def state_is_overfeed(state: Optional[str]) -> Optional[bool]:
    """Determine if a live pH/ORP state string reports an overfeed lockout.

    The controller state is a compound, dash/comma separated string (e.g.
    "Normal - No Flow" or "Overfeed - No Flow"). When the unit exceeds its feed
    limit it locks out dosing and adds an "Overfeed" token to this string.

    Args:
        state: Live state string from the detail page, or None.

    Returns:
        True if the state reports overfeed, False if the state is known and does
        not report overfeed, or None if the state is missing/unknown.
    """
    if state is None or not state.strip():
        return None

    normalized = re.sub(r'\s+', '', state).lower()
    return 'overfeed' in normalized


def _text(elem) -> str:
    return elem.get_text(strip=True) if elem else ''


def _testid_value(soup, testid: str) -> str:
    """Return the <dd> text inside the element with the given data-testid."""
    container = soup.find(attrs={'data-testid': testid})
    if not container:
        return ''
    dd = container.find('dd')
    return _text(dd if dd else container)


def extract_status(elem) -> str:
    """Map a status light element (data-status="green|red|yellow") to a status code."""
    if not elem:
        return STATUS_OFFLINE
    light = elem if elem.has_attr('data-status') else elem.find(attrs={'data-status': True})
    if not light:
        return STATUS_OFFLINE
    return STATUS_COLORS.get(light['data-status'].lower(), STATUS_OFFLINE)


def parse_controllers_list(html: str) -> List[PoolController]:
    """Parse the list of controllers from the /dashboard page."""
    soup = BeautifulSoup(html, 'html.parser')
    controllers = []

    for row in soup.select('tr[data-testid^="device-"]'):
        link = row.find('a', attrs={'data-field': 'name'}, href=re.compile(r'^/devices/'))
        if not link:
            continue

        controller_id = link['href'].rsplit('/', 1)[-1]

        def field(name):
            return _text(row.find(attrs={'data-field': name}))

        reading = PoolReading(
            ph=parse_float(field('ph')),
            orp=parse_int(field('orp')),
            ppm=parse_float(field('ppm')),
            temperature=parse_float(field('temp')),
        )

        controllers.append(
            PoolController(
                controller_id=controller_id,
                name=link.get_text(strip=True),
                status=extract_status(row),
                current_reading=reading,
                last_reading_time=parse_datetime(field('lastReading')),
                last_alert_time=parse_datetime(field('lastAlert')),
            )
        )

    if not controllers:
        raise ParseError("No controllers found in HTML")

    return controllers


def parse_device_detail(html: str) -> PoolReading:
    """Parse detailed readings from a /devices/<id> page."""
    soup = BeautifulSoup(html, 'html.parser')

    if not soup.find(attrs={'data-testid': 'summary'}):
        raise ParseError("Device summary not found in HTML")

    ph_state = _testid_value(soup, 'ph-state') or None
    orp_state = _testid_value(soup, 'orp-state') or None

    last_reading = soup.find(attrs={'data-testid': 'last-reading'})
    timestamp_text = ''
    if last_reading:
        body = last_reading.find('div')
        timestamp_text = _text(body)

    return PoolReading(
        ph=parse_float(_testid_value(soup, 'ph')),
        orp=parse_int(_testid_value(soup, 'orp')),
        temperature=parse_float(extract_first_number(_testid_value(soup, 'temp')) or ''),
        ph_state=ph_state,
        orp_state=orp_state,
        ph_setpoint=parse_float(extract_first_number(_testid_value(soup, 'ph-setpoint')) or ''),
        orp_setpoint=parse_int(extract_first_number(_testid_value(soup, 'orp-setpoint')) or ''),
        ph_overfeed=state_is_overfeed(ph_state),
        orp_overfeed=state_is_overfeed(orp_state),
        timestamp=parse_datetime(timestamp_text),
    )
