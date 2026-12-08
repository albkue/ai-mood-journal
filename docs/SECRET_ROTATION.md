# JWT Secret Rotation

The API signs access and refresh tokens with `SECRET_KEY` (HS256). Until the
`fix(security): load JWT/DB/CORS config from env` change, the key was hard-coded
in `backend/fastapi_server/app/auth.py` and published in this repository, so any
token signed with it must be treated as forgeable.

## Effect on users

Rotating `SECRET_KEY` invalidates **every** access and refresh token at once.
All users are logged out and must sign in again. No data is lost. The Flutter app
gets a `401`, its refresh attempt also fails, and the user lands on the login screen.

## Procedure (Coolify)

1. Generate a new secret on a trusted machine. Do not paste it into chat, tickets or commits:
   ```
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. In Coolify, open the backend service's environment variables and set:
   - `SECRET_KEY` = the generated value (mark it as a secret)
   - `ENV` = `prod`
3. Redeploy the backend. With `ENV=prod`, startup fails if `SECRET_KEY` is a known
   default or shorter than 32 characters. A failed start means step 2 is wrong.
4. Verify:
   - `GET /health` returns `{"status": "healthy"}`.
   - A token issued before the rotation now returns `401`.
   - Logging in again works.
5. Tell users they will need to sign in again.

## Rollback

Do not roll back to the old default secret; it is public. If the new secret was
mistyped, generate another one and repeat the procedure.

## When to rotate again

- Suspected leak of the secret (logs, screenshots, a compromised host or CI).
- Someone with access to Coolify environment variables leaves the project.
