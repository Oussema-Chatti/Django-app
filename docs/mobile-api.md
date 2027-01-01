# Mobile API

The mobile client uses the Django API under `/api/v1/`. Protected endpoints accept a JWT access token in the `Authorization: Bearer <access>` header. The access token expires after 15 minutes; refresh tokens last 7 days and rotate when refreshed.

Send `Accept-Language: en`, `fr`, or `ar` to get built-in validation messages in that language.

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

- `GET /api/v1/me/` — signed-in user's profile. `avatar` is a JPEG data URI or `null`.
- `PATCH /api/v1/me/` — change `username`, `first_name`, `last_name`, or `currency` (a code from `core/currencies.py`). Changing the currency does not convert amounts. The email address is read-only.
- `PUT /api/v1/me/avatar/` — set the profile photo from `{ "image": "<base64 JPEG, PNG, or WebP>" }`; `DELETE` removes it.
- `POST /api/v1/me/password/` — accepts `current_password`, `new_password`, and `new_password_confirm`. Signs out other devices and returns new `access` and `refresh` tokens.
- `POST /api/v1/me/delete/` — accepts `current_password` and permanently deletes the account and all of its data.
- `GET /api/v1/categories/` — only that user's categories. `POST` adds one from `{ "name": "Gym", "type": "EXPENSE" }`.
- `DELETE /api/v1/categories/<id>/` — delete an added category that no transaction or budget uses.
- `GET /api/v1/statistics/?months=6&month=11&year=2026` — income, expenses, and spending by category for each of the 3, 6, or 12 months ending with the given one.
- `POST /api/v1/receipts/read/` — suggest an expense from `{ "code": "<QR text>" }` or `{ "image": "<base64 photo>" }`. Returns `amount`, `date`, `merchant`, `category`, and `sure` (false when the total is a guess). Nothing is saved, and photos are read on the server with Tesseract.
- `GET /api/v1/dashboard/?month=11&year=2026` — monthly income, expenses, balance, category spending, and budget progress. Month/year default to the current period.
- `GET /api/v1/transactions/?month=11&year=2026` — that month's transactions.
- `POST /api/v1/transactions/` — create a transaction using `category`, `amount`, `date`, and optional `description`.
- `DELETE /api/v1/transactions/<id>/` — delete only the signed-in user's transaction.
- `GET /api/v1/sheet/` — the monthly sheet: `items` with each expense `category`, its `name`, and `amount` (`null` for no limit). `saved` is false until the first save, when this month's budgets are suggested.
- `PUT /api/v1/sheet/` — save `{ "items": [{ "category": 3, "amount": "600" }] }`. Amounts repeat from this month on, and past months keep theirs. Categories left out are unchanged. The dashboard's `budgets` include the sheet's limits, with an empty `id`.
- `GET /api/v1/budgets/?month=11&year=2026` — budgets set for only that month, which replace the sheet's amounts, and their progress.
- `POST /api/v1/budgets/` — create a budget using an owned expense category, a positive `monthly_limit`, and a `month` date on day 1.
- `DELETE /api/v1/budgets/<id>/` — delete one of your budgets. Its transactions stay. The dashboard's budgets include their `id`.

All transaction and budget category IDs are checked against the signed-in user. The API does not include bank imports yet; those can be added after the mobile MVP is connected.

## Local development

Start the backend with Docker Compose, then run `npm --prefix mobile start` and scan the QR code. The app sends API requests to the Expo dev server, which forwards them to Django at `http://127.0.0.1:8000` (`mobile/metro.config.js`), so no address needs to be configured. Set `FINTRACK_BACKEND_URL` before starting Expo if Django runs on another port, such as 8080 for the Kubernetes setup.

The phone must still be able to reach the computer. Public Wi-Fi often blocks this; connect the computer to the phone's hotspot instead.

Release builds have no dev server, so set `EXPO_PUBLIC_API_BASE_URL` to the deployed HTTPS address when building them.
