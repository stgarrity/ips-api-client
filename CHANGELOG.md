# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-11

### Changed
- Support the redesigned IPS Controllers portal (late 2026). The old ASP.NET
  `Login.aspx` / `MyDevices.aspx` / `DeviceDetail.aspx` pages are gone; the client
  now logs in via the new `/login` form (Next.js server action, multipart post),
  reads controllers from `/dashboard` and readings from `/devices/<id>`.
- Controller IDs now use the portal's new format (e.g. `CON000001709`).
- Expired sessions are detected by the redirect to `/login`.
- Requires `aiohttp>=3.10`.

### Removed
- ASP.NET ViewState handling (`extract_viewstate_tokens`).

## [0.2.0] - 2026-07-11

### Added
- Parse the ORP live state string (`lblorpState`) into `PoolReading.orp_state`.
- Detect the live overfeed lockout condition per channel via
  `PoolReading.ph_overfeed` / `orp_overfeed` (tri-state: True/False/None) and the
  `state_is_overfeed()` helper.

## [0.1.0] - 2025-10-21

### Added
- Initial release
- Async Python client for IPS Controllers
- ASP.NET ViewState authentication
- HTML parsing with BeautifulSoup
- Support for multiple pool controllers
- Session management with auto-renewal
- Comprehensive error handling
- Data models for pool chemistry readings
- Support for pH, ORP, temperature, chlorine, and status monitoring
