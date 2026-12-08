# EM - platform-redesign
- Sequence: Phase 0 (0.1-0.5) then 1..7 strictly, one PR-sized task at a time.
- Gate per phase: CI, characterization tests, staging deploy, smoke tests, user sign-off.
- Known gap: CI arrives in Phase 1 and staging in Phase 6; until then the gate is local tests + user review. Needs user acknowledgement.
- Ask user before: destructive migrations, secret rotation, production deploys.
