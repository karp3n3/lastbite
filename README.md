# LastBite — Food Surplus Marketplace for iOS and Android

A food surplus marketplace where businesses offer discounted food boxes and customers reserve them for pickup using a redemption code.

## Project Structure

```text
lastbite/
├── mobile/    Mobile application (React Native + Expo) — one codebase for iOS and Android
└── backend/   API server (Python, Starlette, PostgreSQL)
```

## Features

**Customer:**
- Browse available food boxes, prioritised by the earliest pickup deadline.
- Filter listings to show only favorite venues.
- Reserve 1–5 boxes.
- Display a large pickup code for redemption at the venue.
- Cancel reservations.
- Add venues to favorites.
- Receive push notifications when a favorite venue publishes a new box.
- Delete their account.

**Business Partner:**
- Create and manage a venue profile.
- Publish food boxes with prices, quantities, and pickup time windows (today/tomorrow, from–to).
- Remove listings from sale.
- Use a dedicated pickup screen to enter a redemption code or redeem an active booking directly.
- View the amount due for each booking.
- Receive push notifications about new reservations.

**Administrator:**
- Moderate newly registered venues by approving or rejecting them.
- Support multiple administrators through the `ADMIN_EMAILS` environment variable.

## Improvements Compared to the Previous Bot Beta

| Previous limitation | Solution |
|---|---|
| Race condition during booking confirmation | Inventory is updated using a single atomic `UPDATE ... WHERE quantity_left >= :q` statement. Test: 20 concurrent buyers competing for 5 boxes resulted in exactly 5 boxes being sold. |
| Only one hardcoded administrator | `ADMIN_EMAILS` supports multiple administrators. |
| SQLite limitations under load | PostgreSQL is used in production; SQLite is used only for local development. |
| No cancellation or inventory restoration | `POST /bookings/{id}/cancel` returns reserved boxes to inventory. Repeated cancellation does not restore them twice. |
| Multiple active bookings for the same box | Validation and a unique index enforce one active booking per box. Test: 10 simultaneous duplicate attempts resulted in only one successful booking. |
| Risk of data loss on ephemeral storage | Data is stored in PostgreSQL (a separate volume or managed database), rather than in a file alongside the application code. |
| No pickup time validation | Pickup windows must end after they start, cannot be in the past, cannot exceed 12 hours, must be within the next 7 days, and must include a timezone. |
| Favorites feature was only a placeholder | Fully implemented, including push notifications. |

Features retained from the beta include cryptographically secure pickup codes (`secrets.choice`, excluding visually similar characters such as 0/O and 1/I) and database upserts using `ON CONFLICT`.

---

## Step 1. Run the Backend Locally

Python 3.11 or newer is required.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed.py                     # Generate demo data
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

To check whether the server is running, open:

`http://localhost:8000/health`

Demo accounts (password: `demo12345`):
- Customer: `buyer@demo.kz`
- Business partner: `cafe@demo.kz`

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Step 2. Run the Mobile App on Your Phone

Node.js 20 or newer and the **Expo Go** application (App Store / Google Play) are required. Your phone and computer must be connected to the same Wi-Fi network.

```bash
cd mobile
npm install
npx expo install --fix             # Install compatible library versions for your Expo SDK
```

Find your computer's local network IP address (for example, `192.168.1.10`) and start the application:

```bash
EXPO_PUBLIC_API_URL=http://192.168.1.10:8000 npx expo start
```

Windows PowerShell:

```powershell
$env:EXPO_PUBLIC_API_URL="http://192.168.1.10:8000"; npx expo start
```

Scan the QR code using your iPhone camera or the Expo Go app on Android.

**Note:** Push notifications do not work in Expo Go. They are available in a standalone application build (see Step 4).

## Step 3. Deploy the Backend

The mobile application distributed through app stores requires a server with **HTTPS** (iOS does not allow regular HTTP connections).

**Option A — Railway or Render (recommended for simplicity)**

Create a project using the `backend` directory. The platform should automatically detect the Dockerfile. Add a PostgreSQL database and configure the following environment variables:

```env
APP_ENV=production
DATABASE_URL=<PostgreSQL connection string provided by the platform>
JWT_SECRET=<long random secret string>
ADMIN_EMAILS=your@email.kz
```

The platform will provide an HTTPS address.

**Option B — Your Own VPS**

Copy `backend/.env.example` to `.env`, configure the environment variables, and run:

```bash
docker compose up -d --build
```

For HTTPS, configure Caddy or nginx with Let's Encrypt in front of the server.

Generate a secure `JWT_SECRET`:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Step 4. Build and Publish to the App Store and Google Play

Application builds are handled through Expo Application Services (EAS) in the cloud. A Mac is not required for iOS builds.

```bash
npm install -g eas-cli
eas login                          # Create a free account at expo.dev
cd mobile
eas init                            # Link the project and enable push notification configuration
```

In `eas.json`, replace `https://YOUR-SERVER` with the backend URL from Step 3.

- **Android preview APK** (installable on a phone using a download link):

```bash
eas build -p android --profile preview
```

- **Production builds for app stores:**

```bash
eas build -p all --profile production
```

- **Submit builds to the app stores:**

```bash
eas submit -p ios
eas submit -p android
```

### Requirements for Publication

- **Apple Developer Program** and **Google Play Console** accounts. Apple charges an annual developer fee, while Google charges a one-time registration fee. Check their official websites for current pricing.
- **Privacy Policy** — a publicly accessible link is required by both stores.
- Screenshots, app description, and application icon (the icon is already available in `mobile/assets`).
- **In-app account deletion** — already implemented (Profile → Delete Account), as required by Apple's guidelines.
- New personal Google Play developer accounts may be subject to closed testing requirements before publication. Check the current requirements in Play Console.

Before publishing, you may change the `bundleIdentifier` / `package` (`kz.lastbite.app`) in `mobile/app.json` and the support email address in `mobile/src/screens/ProfileScreen.js`.

---

## Planned Improvements

The following features have not yet been implemented:

- Online payments (Kaspi Pay, bank cards). Currently, payment is made at pickup.
- Photos of food boxes and venues, as well as a map showing nearby venues.
- Password recovery via email.
- Server-side rate limiting for login attempts (can be added through Cloudflare or nginx).
- Migration of users and booking history from the Telegram bot.

## API Overview

| Method | Endpoint | Access |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | All users |
| GET / DELETE | `/me` | Authenticated users |
| POST | `/me/push-token` | Authenticated users |
| GET | `/listings`, `/listings/{id}` (`?favorites=1`) | Authenticated users |
| POST / GET | `/bookings` | Customers |
| POST | `/bookings/{id}/cancel` | Customers |
| GET, PUT, DELETE | `/favorites`, `/favorites/{venue_id}` | Authenticated users |
| GET / POST / PUT | `/partner/venues[/{id}]` | Business partners |
| GET / POST | `/partner/listings`, `/partner/listings/{id}/close` | Business partners |
| GET | `/partner/bookings?status=active` | Business partners |
| POST | `/partner/redeem` `{code}` | Business partners |
| GET / POST | `/admin/venues`, `/admin/venues/{id}/approve`, `…/reject` | Administrators |

Errors are returned in the following format:

```json
{"detail": "error message in Russian"}
```

The mobile application displays the returned error message to the user as provided.
