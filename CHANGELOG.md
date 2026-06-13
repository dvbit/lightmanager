# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/) and this project adheres to
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-06-13

### Added

- Initial release of the Light Manager area-based smart lighting integration.
- Automatic motion + lux on/off with warning dim and natural lux auto-off (US1).
- Physical-switch override detection: temporary and permanent override (US2).
- Normal / soft brightness profiles by time window or entity, with soft actuators (US3).
- Failsafe hard cutoff and no-motion fallback (US4).
- Suspend mode (US5).
- Stateless adaptive timeout for high-traffic areas (US6).
- Bundled, auto-registered Lovelace card in EN/IT/FR/ES/DE (US7).
- `lightmanager.set_lux_threshold` action and matching button.
- Diagnostics, repair issues, full translations and IQS Platinum quality tracking.
