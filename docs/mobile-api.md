# Mobile API

The mobile client uses the Django API under `/api/v1/`. Protected endpoints accept a JWT access token in the `Authorization: Bearer <access>` header. The access token expires after 15 minutes; refresh tokens last 7 days and rotate when refreshed.

## Sign-up and email verification

`POST /api/v1/auth/signup/`

```json
{
  "username": "oussema",
  "email": "you@example.com",
  "password": "a-strong-password",
  "password_confirm": "a-strong-password"
}
```

The account stays inactive until verification. Email OTPs expire after 10 minutes and allow at most five incorrect attempts.

`POST /api/v1/auth/verify-email/`

```json
{ "email": "you@example.com", "code": "123456" }
```

A successful response contains the user plus `access` and `refresh` tokens. `POST /api/v1/auth/resend-otp/` accepts `{ "email": "you@example.com" }` and enforces a 60-second resend delay.

## Sign-in and refresh

`POST /api/v1/auth/token/` accepts the username and password and returns access and refresh tokens:

```json
{ "username": "oussema", "password": "a-strong-password" }
```

`POST /api/v1/auth/token/refresh/` accepts `{ "refresh": "<refresh-token>" }` and returns a new access token and rotated refresh token.

## Finance endpoints

- `GET /api/v1/me/` — signed-in user's basic profile.
- `GET /api/v1/categories/` — only that user's categories.
- `GET /api/v1/dashboard/?month=11&year=2026` — monthly income, expenses, balance, category spending, and budget progress. Month/year default to the current period.
- `GET /api/v1/transactions/?month=11&year=2026` — that month's transactions.
- `POST /api/v1/transactions/` — create a transaction using `category`, `amount`, `date`, and optional `description`.
- `DELETE /api/v1/transactions/<id>/` — delete only the signed-in user's transaction.
- `GET /api/v1/budgets/?month=11&year=2026` — that month's budgets and progress.
- `POST /api/v1/budgets/` — create a budget using an owned expense category, a positive `monthly_limit`, and a `month` date on day 1.

All transaction and budget category IDs are checked against the signed-in user. The API does not include bank imports yet; those can be added after the mobile MVP is connected.

## Local development

Start the backend with Docker Compose or Kubernetes, then point the Expo app at the backend URL reachable from the device. An Android emulator cannot use its own `localhost` to reach Windows; use the emulator's host bridge address or your computer's LAN address. Keep the Django backend bound to an appropriate interface and firewall access limited to your development network.
