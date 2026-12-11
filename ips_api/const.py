"""Constants for IPS Controllers API."""

BASE_URL = "https://monitor.ipscontrollers.com"

# Endpoints
LOGIN_URL = f"{BASE_URL}/login"
DASHBOARD_URL = f"{BASE_URL}/dashboard"
DEVICE_DETAIL_URL = f"{BASE_URL}/devices"
LOGOUT_URL = f"{BASE_URL}/logout"

LOGIN_PATH = "/login"
SESSION_COOKIE = "ips_session"

# Default settings
DEFAULT_TIMEOUT = 30
DEFAULT_POLL_INTERVAL = 900  # 15 minutes

STATUS_NORMAL = "normal"
STATUS_ALERT = "alert"
STATUS_WARNING = "warning"
STATUS_OFFLINE = "offline"

# Map of the status light's data-status attribute to a status code
STATUS_COLORS = {
    "green": STATUS_NORMAL,
    "red": STATUS_ALERT,
    "yellow": STATUS_WARNING,
}
