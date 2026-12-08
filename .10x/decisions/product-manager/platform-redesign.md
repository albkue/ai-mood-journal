# PM - platform-redesign
- Scope: preserve all existing user-facing functionality; no new features.
- Success: zero cross-user data exposure (tested); backend image without torch; analysis survives restarts; every endpoint covered by characterization tests; production on Coolify with healthchecks and backups.
- Accepted user-visible change: one forced re-login after JWT secret rotation.
