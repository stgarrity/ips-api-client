"""Main IPS Controllers API client."""

import logging
from typing import Dict, List, Optional
from urllib.parse import quote, urljoin, urlparse

import aiohttp

from .const import (
    DASHBOARD_URL,
    DEFAULT_TIMEOUT,
    DEVICE_DETAIL_URL,
    LOGIN_PATH,
    LOGIN_URL,
    LOGOUT_URL,
)
from .exceptions import AuthenticationError, ControllerNotFoundError, SessionExpiredError
from .models import PoolController, PoolReading
from .parser import (
    extract_login_action_field,
    parse_controllers_list,
    parse_device_detail,
)

_LOGGER = logging.getLogger(__name__)


class IPSClient:
    """Client for IPS Controllers monitoring system."""

    def __init__(
        self,
        username: str,
        password: str,
        session: Optional[aiohttp.ClientSession] = None,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        """Initialize the IPS client.

        Args:
            username: IPS account email
            password: IPS account password
            session: Optional aiohttp session (will create one if not provided)
            timeout: Request timeout in seconds
        """
        self.username = username
        self.password = password
        self._session = session
        self._owned_session = session is None
        self._timeout = timeout
        self._authenticated = False

    async def __aenter__(self):
        """Async context manager entry."""
        if self._owned_session:
            self._session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()

    async def close(self):
        """Close the client session."""
        if self._owned_session and self._session:
            await self._session.close()
            self._session = None

    async def _get_login_action_field(self) -> str:
        """Fetch the login page and return its server-action field name."""
        async with self._session.get(LOGIN_URL, timeout=self._timeout) as response:
            response.raise_for_status()
            html = await response.text()

        field = extract_login_action_field(html)
        if not field:
            raise AuthenticationError("Login form not found on login page")
        return field

    async def login(self) -> bool:
        """Login to IPS Controllers.

        Returns:
            True if login successful

        Raises:
            AuthenticationError: If login fails
        """
        _LOGGER.debug("Logging in to IPS Controllers")

        action_field = await self._get_login_action_field()

        # The server action only accepts multipart form posts
        form = aiohttp.FormData(default_to_multipart=True)
        form.add_field(action_field, "")
        form.add_field("email", self.username)
        form.add_field("password", self.password)

        async with self._session.post(
            LOGIN_URL,
            data=form,
            allow_redirects=False,
            timeout=self._timeout,
        ) as response:
            location = response.headers.get("Location", "")
            if response.status not in (302, 303, 307) or not location:
                raise AuthenticationError(
                    f"Unexpected login response (HTTP {response.status})"
                )

        target = urlparse(urljoin(LOGIN_URL, location))
        if target.path == LOGIN_PATH:
            _LOGGER.error("Login failed - redirected back to login page")
            raise AuthenticationError("Invalid username or password")

        _LOGGER.info("Successfully logged in to IPS Controllers")
        self._authenticated = True
        return True

    async def logout(self):
        """Logout from IPS Controllers."""
        if not self._authenticated:
            return

        try:
            async with self._session.get(LOGOUT_URL, timeout=self._timeout) as response:
                response.raise_for_status()
                _LOGGER.info("Logged out from IPS Controllers")
        except Exception as e:
            _LOGGER.warning(f"Error during logout: {e}")
        finally:
            self._authenticated = False

    async def _ensure_authenticated(self):
        """Ensure we're authenticated, login if needed."""
        if not self._authenticated:
            await self.login()

    async def _get_authenticated_page(self, url: str) -> str:
        """GET a page that requires a session, raising if the session expired."""
        await self._ensure_authenticated()

        async with self._session.get(url, timeout=self._timeout) as response:
            if response.status == 404:
                raise ControllerNotFoundError(f"Page not found: {url}")
            response.raise_for_status()

            # Unauthenticated requests are redirected to the login page
            if response.url.path == LOGIN_PATH:
                self._authenticated = False
                raise SessionExpiredError("Session has expired")

            return await response.text()

    async def get_controllers(self) -> List[PoolController]:
        """Get list of all controllers.

        Returns:
            List of PoolController objects

        Raises:
            SessionExpiredError: If session has expired
        """
        _LOGGER.debug("Fetching controllers list")

        html = await self._get_authenticated_page(DASHBOARD_URL)
        controllers = parse_controllers_list(html)
        _LOGGER.info(f"Found {len(controllers)} controller(s)")

        return controllers

    async def get_controller_detail(self, controller_id: str) -> PoolReading:
        """Get detailed readings for a specific controller.

        Args:
            controller_id: Controller ID

        Returns:
            PoolReading with detailed information

        Raises:
            SessionExpiredError: If session has expired
            ControllerNotFoundError: If controller not found
        """
        _LOGGER.debug(f"Fetching details for controller {controller_id}")

        url = f"{DEVICE_DETAIL_URL}/{quote(controller_id, safe='')}"
        html = await self._get_authenticated_page(url)

        reading = parse_device_detail(html)
        _LOGGER.debug(
            "Retrieved reading: pH=%s, ORP=%s, pH setpoint=%s, ORP setpoint=%s",
            reading.ph,
            reading.orp,
            reading.ph_setpoint,
            reading.orp_setpoint,
        )

        return reading

    async def get_all_readings(self) -> Dict[str, PoolReading]:
        """Get detailed readings for all controllers.

        Returns:
            Dictionary mapping controller_id to PoolReading
        """
        controllers = await self.get_controllers()

        readings = {}
        for controller in controllers:
            try:
                reading = await self.get_controller_detail(controller.controller_id)
                readings[controller.controller_id] = reading
            except Exception as e:
                _LOGGER.warning(
                    f"Failed to get reading for controller {controller.name}: {e}"
                )

        return readings
