# Staff Engineer - platform-redesign
- Config: one `Settings` (pydantic-settings); nothing else reads os.environ.
- Errors: `AppError(code, status, detail)`; envelope `{detail: str, code, request_id, errors[]}`; `detail` stays a string for Flutter compatibility.
- Logging: stdlib JSON lines with request_id/user_id. Journal content is never logged, including inside exception messages.
- Repositories take a Session and never commit; services own transactions.
- A module may use core/, shared/ and other modules' services, never their repositories/models.
- Layout (3.1): app/{core,auth,journal,analysis,shared}; each module has router/service/repository/models/schemas. insights/ added in 3.4.
