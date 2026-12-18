<<<<<<< HEAD
# LogiRoute

A logistics route and delivery tracking platform built with Flask and PostgreSQL. Companies submit shipment requests, administrators validate capacity and assign vehicles and drivers, pickup and delivery points are automatically pinned on an interactive map, and all three roles track the live package position from pickup to drop-off.

The point is not that it stores orders in a database. Plenty of CRUD apps do that, and most of them leave dispatchers guessing capacities, allow stale status transitions, or stop at plain text tables. The point is that every assignment checks physical weight and volume constraints inside a row-locked transaction, pins real coordinates onto a shared map, and keeps company, admin, and driver views synchronized through a single role-enforced workflow.

---

## Table of contents

- [Problem statement](#problem-statement)
- [What makes this not a demo](#what-makes-this-not-a-demo)
- [Architecture](#architecture)
- [Project folder structure](#project-folder-structure)
- [The database](#the-database)
- [The safety envelope](#the-safety-envelope)
- [The delivery workflow](#the-delivery-workflow)
- [Map pinning and live tracking](#map-pinning-and-live-tracking)
- [Validation and error handling](#validation-and-error-handling)
- [Monitoring and analytics](#monitoring-and-analytics)
- [API reference](#api-reference)
- [Frontend](#frontend)
- [Local setup](#local-setup)
- [Deployment](#deployment)
- [Testing](#testing)
- [Design decisions](#design-decisions)
- [Known limitations](#known-limitations)

---

## Problem statement

Small and mid-sized logistics teams often coordinate shipment requests, vehicle capacities, driver availability, and delivery status updates across phone calls, spreadsheets, and disconnected tools. That manual workflow creates four recurring operational failures:

1. **Capacity mismatches:** Dispatchers assign loads to vehicles that lack the required weight (`kg`) or volume (`m³`) capacity.
2. **Double-booking and race conditions:** Two operators or requests claim the same available vehicle or driver at the same time.
3. **Zero post-dispatch visibility:** Companies cannot see where their shipment is once accepted, and drivers lack a unified view showing clear pickup/delivery addresses, route distance, and live status controls.
4. **Premature edits and stale state:** Without strict lifecycle boundaries, pending orders get edited after dispatch, or vehicle/driver availability falls out of sync with active trips.

**LogiRoute** solves these problems with a role-separated Flask and PostgreSQL platform that enforces physical capacity checks inside row-locked transactions, pins pickup and delivery coordinates automatically on an interactive map, and keeps admins, companies, and drivers synchronized from request creation to final delivery.

---

## What makes this not a demo

The common version of a student logistics app is a single form feeding an unguarded status dropdown. Anyone can overload a mini truck, assign a driver already on the road, or edit a confirmed shipment mid-transit.

Four things are different here:

1. **Row-locked resource assignment.** Accepting a request locks the delivery row (`FOR UPDATE`), verifies the vehicle and driver are still `Available`, checks `weight_kg <= weight_capacity_kg` and `volume_m3 <= volume_capacity_m3`, and rolls back the entire transaction if any condition fails.
2. **State-machine enforcement across three portals.** Companies can edit or delete requests only while `Pending`. Admins can accept or reject only `Pending` requests. Drivers can only advance their own assigned deliveries (`Confirmed` → `In Transit` → `Delivered`), automatically releasing the vehicle and driver back to `Available` on completion.
3. **Automatic geocoding and shared live map tracking.** Accepting a request automatically geocodes the pickup and delivery addresses via OpenStreetMap Nominatim, pins them on a Leaflet map, lets admins fine-tune pins before sending to the driver, and lets drivers broadcast live coordinates that companies and admins watch in real time.
4. **Security enforced outside the UI.** Every `POST` endpoint (including JavaScript `fetch` location updates) is guarded by a global CSRF check, role-based access decorators, ownership checks on every delivery route, and `scrypt` / Werkzeug password hashing with SHA-256 timed single-use reset tokens.

---

## Architecture

![LogiRoute System Architecture](./static/architecture_1797608865631.jpg)

Four architectural points define the codebase:

- **One database entry point.** Every module connects through `db.get_db()` in `db.py` with `dict_row` enabled and `DATABASE_URL` loaded from `.env`.
- **Idempotent schema startup.** `init_db()` in `app.py` runs on startup using `CREATE TABLE IF NOT EXISTS` and `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, so existing PostgreSQL data is preserved as new tracking columns are added.
- **Role-scoped views on shared data.** `/deliveries/<id>/track` and `/deliveries/<id>/location` serve all three roles through `_authorized_delivery()`—enforcing ownership while exposing pin-editing controls only to `admin`, GPS sharing only to `driver`/`admin`, and read-only live sync to `user`.
- **Graceful external degradation.** If Nominatim geocoding or the public OSRM road-routing server is unreachable, assignments still succeed and the map falls back cleanly to manual pinning and straight-line distance estimates.

---

## Project folder structure

```text
Logistics route & Delivery Optimization Platform/
├── .env.example                 # Template for PostgreSQL, Flask secret, and SMTP settings
├── .gitignore                   # Ignores .env, venv/, __pycache__/, and *.db
├── app.py                       # Flask app factory, init_db(), auth, company & admin core routes
├── features.py                  # Global CSRF guard, drivers, /deliveries/<id>/track, /location, analytics
├── db.py                        # PostgreSQL connection helper (psycopg with dict_row)
├── routing.py                   # Nominatim geocoding and Haversine distance/duration calculations
├── rules.py                     # Date validation (date_error) and SLA delay badges (delay_label)
├── mail.py                      # SMTP email sender for password reset links
├── create_admin.py              # CLI setup script to create an administrator account
├── create_driver.py             # CLI setup script to register a driver record
├── migrate_data.py              # One-time SQLite (database.db) to PostgreSQL migration script
├── pytest.ini                   # Pytest configuration (pythonpath = .)
├── requirements.txt             # Python dependencies (Flask, Werkzeug, psycopg, python-dotenv, pytest)
├── README.md                    # Project documentation
├── architecture.jpg             # System architecture diagram
├── static/
│   ├── app.js                   # Mobile menu, table search, password toggle, double-submit guard
│   ├── style.css                # Global responsive design system and portal styling
│   ├── auth.css                 # Legacy auth styles
│   ├── login.css                # Legacy login styles
│   └── navbar.css               # Legacy navbar styles
├── templates/
│   ├── base.html                # Shared layout, role-aware sticky navbar, flash alerts, footer
│   ├── landing.html             # Role selection landing page (Admin / Company / Driver)
│   ├── user_entry.html          # Company access choice (Register vs Log In)
│   ├── login.html               # Admin and Company login page
│   ├── driver_login.html        # Driver portal login page
│   ├── register.html            # Company registration page
│   ├── forgot_password.html     # Password-reset request page
│   ├── reset_password.html      # Tokenized password-reset form
│   ├── error.html               # Styled 403 / 404 error page
│   ├── admin_dashboard.html     # Admin KPIs, quick links, and recent delivery requests
│   ├── admin_requests.html      # Orders & Assignment (accept/reject, status updates, map links)
│   ├── admin_vehicles.html      # Fleet registration and vehicle status management
│   ├── drivers.html             # Driver registration, portal login provisioning, duty toggle
│   ├── new_order.html           # Admin order creation form
│   ├── analytics.html           # On-time SLA rate, delayed count, fleet utilization, status chart
│   ├── user_dashboard.html      # Company KPIs and recent deliveries
│   ├── user_deliveries.html     # Company delivery history, edit/delete (Pending), and Track links
│   ├── new_delivery.html        # Company shipment request form
│   ├── update_delivery.html     # Company edit form for Pending deliveries
│   ├── user_profile.html        # Company account details and password reset link
│   ├── driver_home.html         # Driver trip cards (Track & View Map, Start Trip, Mark Delivered)
│   ├── track_delivery.html      # Shared interactive Leaflet + OSRM map & live GPS tracking page
│   ├── index.html               # Legacy dashboard prototype
│   └── navbar.html              # Legacy navbar prototype
└── tests/
    └── test_app.py              # Unit and guard tests (routing, rules, CSRF, auth redirects)
```

---

## The database

Six PostgreSQL tables managed in `init_db()` (`app.py`).

### The tables

| Table | What it holds |
| --- | --- |
| `accounts` | Admin, company (`user`), and `driver` login accounts with `scrypt` password hashes |
| `password_resets` | Single-use SHA-256 `token_hash` records with 30-minute UTC expiry |
| `delivery_requests` | Pickup/delivery addresses, goods, weight/volume, priority, dates, status, assigned vehicle/driver, coordinates (`pickup_lat/lng`, `delivery_lat/lng`, `current_lat/lng`), timestamps (`in_transit_at`, `delivered_at`, `location_updated_at`), and `rejection_reason` |
| `vehicles` | Fleet registration numbers, vehicle types, weight/volume capacities, location, and status (`Available`, `Assigned`, `In Transit`, `Under Maintenance`) |
| `drivers` | Driver contact info, license details, location, duty status (`Available`, `Assigned`, `On Delivery`, `Off Duty`), and nullable `account_id` link |
| `warehouses` | Warehouse name, address, city, storage capacity, and status (`Active`, `Inactive`), retained for `/admin/orders/new` compatibility |

### Constraints and indexes that matter

| Constraint / Index | Why it is there |
| --- | --- |
| `uq_accounts_email` on `lower(email)` | Prevents duplicate accounts differing only by email casing |
| `uq_vehicles_registration_number` on `lower(registration_number)` | Prevents duplicate vehicle registrations across case variations |
| `uq_drivers_license_number` on `lower(license_number)` | Enforces unique driver licenses and enables linking terminal-created drivers when an admin creates their portal login |
| `CHECK(weight_capacity_kg > 0)` & `CHECK(volume_capacity_m3 > 0)` | Blocks zero or negative capacities at the database layer |
| `idx_delivery_account`, `idx_delivery_status`, `idx_vehicle_status`, `idx_driver_status` | Speeds up dashboard filtering and available-resource lookups |

---

## The safety envelope

Three enforcement layers protect data integrity and user isolation—none of them rely on client-side HTML checks alone.

### Layer 1 — Authentication, roles, and ownership

- `@login_required(role)` in `app.py` blocks unauthenticated users (redirecting to `/`) and returns HTTP `403` if a logged-in user attempts to visit another role's routes.
- Company endpoints (`edit_delivery`, `delete_delivery`) filter by `WHERE id = %s AND account_id = %s`, preventing a company from modifying or deleting another company's requests.
- `_authorized_delivery()` in `features.py` restricts `/deliveries/<id>/track` and `/deliveries/<id>/location` so companies can view only their own orders and drivers can view only orders assigned to their `driver_id`.

### Layer 2 — Transactional locking and physical capacity guards

Every status-changing operation uses explicit database checks and row locking:

- `accept_request()` in `app.py` locks the target delivery row with `SELECT ... FOR UPDATE`, confirms `status == 'Pending'`, verifies both vehicle and driver are `Available`, checks positive finite `weight_kg` and `volume_m3`, and rejects assignments that exceed `weight_capacity_kg` or `volume_capacity_m3`. Any validation failure calls `db.rollback()`.
- `update_vehicle_status()` prevents changing a vehicle's status while it is assigned to any `Confirmed` or `In Transit` delivery.
- `toggle_driver()` only switches drivers between `Available` and `Off Duty` so active deliveries cannot be orphaned.

### Layer 3 — Request, session, and credential security

- **Global CSRF validation:** `check_csrf()` in `features.py` intercepts every `POST` request and compares `request.form.get("csrf_token")` against `session["csrf_token"]` using `secrets.compare_digest()`. Requests without a valid token fail with HTTP `400`.
- **Password & token security:** Passwords require at least 8 characters and are hashed with `werkzeug.security.generate_password_hash`. Password-reset links generate `secrets.token_urlsafe(32)`, store only the SHA-256 hex digest in `password_resets`, expire after 30 minutes, and invalidate all tokens for that account once used.
- **SQL injection prevention:** All SQL queries in `app.py`, `features.py`, and `migrate_data.py` use parameterized `%s` placeholders (and `psycopg.sql.Identifier` in `migrate_data.py`).

---

## The delivery workflow

```text
Company / User                         Admin                              Driver
──────────────                         ─────                              ──────
Creates request ──► [Pending]
  (can Edit / Delete)  │
                       ├──► Reject (with reason) ──► [Rejected]
                       │
                       └──► Accept + Assign Vehicle & Driver
                              (checks weight/volume + auto-pins P & D)
                                      │
                                      ▼
                                 [Confirmed] ◄── Admin adjusts map pins ──► Views Track Map
                                      │                                        │
                              Admin or Driver starts trip                      ▼
                                      │                                  [Start Trip]
                                      ▼                                        │
                                [In Transit] ◄── Shares live GPS / clicks map ─┘
                                      │
                              Admin or Driver completes
                                      │
                                      ▼
                                 [Delivered] (Vehicle & Driver freed to Available)
```

---

## Map pinning and live tracking

Once an admin accepts a `Pending` request, coordinate pinning and live visibility connect all three portals through `/deliveries/<id>/track`:

| Stage | What happens | Where it lives |
| --- | --- | --- |
| **1. Auto-pin on accept** | `accept_request()` geocodes `pickup_address` and `delivery_address` via Nominatim, sets `pickup_lat/lng`, `delivery_lat/lng`, initial `current_lat/lng` at pickup, and calculates straight-line `estimated_distance_km` and `estimated_duration_minutes` (at `SPEED_KMH = 30`). | `app.py` (`accept_request`) & `routing.py` |
| **2. Fallback auto-pin on view** | If an accepted order has missing coordinates when `/deliveries/<id>/track` is opened, `track_delivery()` geocodes any missing address and persists it automatically. | `features.py` (`track_delivery`) |
| **3. Admin pin adjustment** | On the Track page, Admin can select **Pin Pickup (P)**, **Pin Delivery (D)**, or **Pin Package (Live)**, click anywhere on the Leaflet map or drag markers, and click **Save Map Pins & Send to Driver**. | `features.py` (`update_delivery_pins`) |
| **4. Road route rendering** | The browser queries the public OSRM routing API (`router.project-osrm.org`) to draw the driving route between `P` and `D` and display road distance and travel time, falling back to a dashed line if OSRM is unavailable. | `templates/track_delivery.html` |
| **5. Live package updates** | Drivers can click **Update Package Location (Use My GPS)**, enable **Auto-share live GPS while open** (`navigator.geolocation`), or click the map to send coordinates to `POST /deliveries/<id>/location`. User and Admin views poll `GET /deliveries/<id>/location` every 10 seconds while active. | `features.py` (`delivery_location`) & `templates/track_delivery.html` |

---

## Validation and error handling

| Rule / Error condition | Enforcement & Response |
| --- | --- |
| Empty fields, non-finite numbers, or weight/volume `<= 0` | Rejected server-side with flashed error message (`app.py`, `features.py`) |
| `delivery_deadline < requested_date` or malformed ISO date | Caught by `date_error()` in `rules.py` |
| Vehicle weight or volume capacity exceeded | Raises `ValueError` inside `accept_request()`, rolls back DB transaction, flashes exact capacity reason |
| Editing or deleting a non-`Pending` delivery | Blocked by status check (`delivery["status"] != "Pending"`) and `WHERE status = 'Pending'` SQL guard |
| Missing or invalid `csrf_token` on `POST` | Aborted immediately with HTTP `400` (`check_csrf`) |
| Cross-role access or accessing another user's delivery | Aborted with HTTP `403` rendered cleanly via `templates/error.html` |
| Non-existent route or delivery ID (including removed `/admin/warehouses` and `/admin/route`) | Aborted with HTTP `404` rendered cleanly via `templates/error.html` |

---

## Monitoring and analytics

Order lifecycle timestamps and SLA metrics are tracked directly on `delivery_requests` and surfaced on **Analytics** (`/admin/analytics`):

- **Lifecycle timestamps:** `stamp_status()` in `app.py` records UTC `in_transit_at` when a delivery enters `In Transit` and `delivered_at` when it completes as `Delivered`.
- **Delay detection:** `delay_label()` in `rules.py` flags any `Pending`, `Confirmed`, or `In Transit` order whose `delivery_deadline` is in the past as **`Delayed`**, and any delivered order finished after its deadline as **`Completed (delayed)`**.
- **Analytics metrics (`/admin/analytics`):**
  - **On-Time Delivery Rate:** Percentage of timed deliveries where `left(delivered_at, 10) <= delivery_deadline`.
  - **Delayed Deliveries:** Total count of open delayed or late-completed orders.
  - **Fleet Utilization:** Count and percentage of vehicles currently attached to `Confirmed` or `In Transit` deliveries.
  - **Status Breakdown:** Count and percentage share of all requests grouped by status, rendered with progress bars and a summary table.

---

## API reference

All routes are served by Flask (`http://127.0.0.1:5000` locally). Authentication uses Flask signed session cookies, and all `POST` endpoints require a valid `csrf_token` form field.

### Public & Authentication Routes

| Method & Path | Access | Purpose |
| --- | --- | --- |
| `GET /` | Public | Landing portal selector (redirects authenticated users to their dashboard) |
| `GET /company` | Public | Company entry choice (Register vs Log In) |
| `GET, POST /register` | Public | Company account registration (`role = 'user'`) |
| `GET, POST /user/login` | Public | Company login |
| `GET, POST /admin/login` | Public | Administrator login |
| `GET, POST /driver/login` | Public | Driver login |
| `GET, POST /forgot-password` | Public | Request a 30-minute password-reset email (`admin` or `user`) |
| `GET, POST /reset-password/<token>` | Public | Validate reset token and set a new password |
| `GET /logout` | Authenticated | Clear session and redirect to `/` |

### Company (`user`) Routes

| Method & Path | Access | Purpose |
| --- | --- | --- |
| `GET /user/dashboard` | `user` | KPI summary (`total`, `active`, `delivered`) and recent requests |
| `GET /user/deliveries` | `user` | Full company delivery history with status, assignment, and Track links |
| `GET, POST /user/deliveries/new` | `user` | Submit a new delivery request |
| `GET, POST /user/deliveries/<id>/update` | `user` | Edit a `Pending` delivery |
| `POST /user/deliveries/<id>/delete` | `user` | Delete a `Pending` delivery |
| `GET /user/profile` | `user` | View registered company profile details |

### Admin Routes

| Method & Path | Access | Purpose |
| --- | --- | --- |
| `GET /admin/dashboard` | `admin` | Operations KPIs, quick actions, and recent requests |
| `GET /admin/requests` | `admin` | Review all requests, assign vehicles/drivers, reject, update status, and open Map/Track |
| `POST /admin/requests/<id>/accept` | `admin` | Accept a `Pending` request, assign vehicle & driver, and auto-pin map points |
| `POST /admin/requests/<id>/reject` | `admin` | Reject a `Pending` request with `rejection_reason` |
| `POST /admin/requests/<id>/update` | `admin` | Advance or cancel `Confirmed` / `In Transit` deliveries |
| `GET, POST /admin/orders/new` | `admin` | Create a delivery order on behalf of a company from an active warehouse |
| `GET /admin/vehicles` | `admin` | List registered vehicles |
| `POST /admin/vehicles/add` | `admin` | Register a new vehicle |
| `POST /admin/vehicles/<id>/status` | `admin` | Update vehicle status (blocked if on an active delivery) |
| `GET, POST /admin/drivers` | `admin` | Register drivers and create/link driver portal login accounts |
| `POST /admin/drivers/<id>/toggle` | `admin` | Toggle driver duty between `Available` and `Off Duty` |
| `GET /admin/analytics` | `admin` | On-time SLA, delayed count, fleet utilization, and status breakdown |

### Driver & Shared Map Tracking Routes

| Method & Path | Access | Purpose |
| --- | --- | --- |
| `GET, POST /driver` | `driver` | View assigned trips and advance status (`Start Trip` / `Mark Delivered`) |
| `GET /deliveries/<id>/track` | `admin`, `user`, `driver` | Shared interactive Leaflet map showing Pickup (`P`), Delivery (`D`), road route, and live package location (`🚚`) |
| `POST /deliveries/<id>/pins` | `admin` | Save manually adjusted `pickup_lat/lng`, `delivery_lat/lng`, and optional `current_lat/lng` |
| `GET /deliveries/<id>/location` | `admin`, `user`, `driver` | Returns JSON coordinates (`pickup_lat`, `pickup_lng`, `delivery_lat`, `delivery_lng`, `current_lat`, `current_lng`, `location_updated_at`, `status`) |
| `POST /deliveries/<id>/location` | `driver`, `admin` | Updates live `current_lat` & `current_lng` (`lat`, `lng`, `csrf_token`) and returns JSON `{ "ok": true, ... }` |

---

## Frontend

Server-rendered Jinja2 templates (`templates/`) paired with a custom responsive CSS design system (`static/style.css`) and progressive enhancement (`static/app.js`):

- **Role-aware sticky navigation (`templates/base.html`):** Displays portal-specific navigation links, active route highlighting, a signed-in user/role pill, dismissible flash alerts, and a collapsible mobile menu toggle.
- **Interactive data tables (`static/app.js`):** Automatically injects a live search bar with matching row counts above any table with 3 or more rows.
- **Form safety & ergonomics (`static/app.js`):** Adds inline `Show` / `Hide` toggles to every password input, confirmation dialogs on destructive actions (`/delete`, `/reject`, `Cancelled`), and double-submit protection (`.busy`).
- **Interactive map UI (`templates/track_delivery.html`):** Uses **Leaflet 1.9.4** with OpenStreetMap tiles and **OSRM** road polylines, distinct markers (`P`, `D`, `🚚`), draggable admin pins, driver browser GPS controls, and 10-second live polling for users and admins.

---

## Local setup

Needs **Python 3.10+** and **PostgreSQL** running locally.

### 1. Configure environment

```bash
cd "Logistics route & Delivery Optimization Platform"
cp .env.example .env
```

*(On Windows PowerShell: `Copy-Item .env.example .env`)*

Fill in `.env`:

| Key | What to put |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string, e.g. `postgresql://postgres:your_password@localhost:5432/logistics` |
| `FLASK_SECRET_KEY` | A long random secret string for session signing |
| `FLASK_DEBUG` | `0` for normal runs, `1` for local debug reload |
| `MAIL_SERVER` / `MAIL_PORT` | SMTP host and port (defaults to `smtp.gmail.com` / `587`) |
| `MAIL_USERNAME` / `MAIL_PASSWORD` / `MAIL_FROM` | Optional SMTP credentials for `/forgot-password` emails |

### 2. Run commands

#### Windows (PowerShell / CMD)

```powershell
# 1. Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Optional: migrate legacy SQLite data (only if database.db exists)
python migrate_data.py

# 4. Create the first Admin account
python create_admin.py

# 5. Optional: register a driver record from CLI (or create with login via Admin UI -> Drivers)
python create_driver.py

# 6. Start the Flask server
python app.py
```

#### macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python create_admin.py
python app.py
```

#### Run automated tests

```bash
pytest -v
```

Open `http://127.0.0.1:5000` in your browser once `python app.py` is running.

---

## Deployment

For running outside local development:

- **WSGI server:** `app.py` runs Flask's built-in development server (`app.run(...)`) when executed directly. In production, serve `app:app` behind a production WSGI server (such as `gunicorn` or `waitress`) with `FLASK_DEBUG=0`.
- **Persistent secret key:** Set `FLASK_SECRET_KEY` in the environment; otherwise `app.py` generates a random `secrets.token_hex(32)` at startup, which invalidates active user sessions on every restart.
- **Database migrations:** `init_db()` runs automatically on module import and safely adds missing tables and columns (`IF NOT EXISTS`), requiring `DATABASE_URL` to be reachable when the worker boots.
- **Outbound network access:** Auto-pinning (`routing.py`) and road-route drawing (`track_delivery.html`) require outbound HTTPS access to `nominatim.openstreetmap.org` and `router.project-osrm.org`, respectively; password-reset emails (`mail.py`) require outbound SMTP access.

---

## Testing

```bash
pytest -v
```

Tests live in `tests/test_app.py` (configured with `pythonpath = .` in `pytest.ini`):

| Test | What it covers |
| --- | --- |
| `test_distance` | Verifies Haversine `distance_km((0, 0), (1, 0))` accuracy (~111 km) |
| `test_best_order_visits_in_line` | Verifies `best_order()` orders collinear coordinates without backtracking |
| `test_deadline_rule` | Verifies `date_error()` rejects deadlines earlier than requested dates |
| `test_post_without_csrf_token_is_rejected` | Confirms `POST /user/login` without a `csrf_token` returns HTTP `400` |
| `test_admin_pages_need_login` | Confirms unauthenticated `GET` requests to `/admin/requests`, `/admin/drivers`, `/admin/analytics`, and `/deliveries/1/track` redirect (`302`) |

`tests/test_app.py` mocks `db.get_db` with `MagicMock()` so the suite runs without requiring a live PostgreSQL instance.

---

## Design decisions

- **PostgreSQL `FOR UPDATE` row locking on assignment and updates:** Rather than checking vehicle/driver availability and updating rows in separate autocommit statements, `accept_request()` and `update_request()` wrap reads and writes in a manual transaction with `FOR UPDATE` so two concurrent admin actions cannot assign the same vehicle or driver twice.
- **Idempotent `init_db()` over separate migration tooling:** Keeps setup to a single `python app.py` launch for local/academic setups while safely appending new columns (`account_id`, `in_transit_at`, `delivered_at`, coordinate columns) onto existing databases without dropping rows.
- **Auto-pin on accept plus lazy fallback on view:** `accept_request()` geocodes addresses right when an order is confirmed, and `track_delivery()` fills in any missing coordinates when opened. That avoids blocking order acceptance if Nominatim temporarily times out or misses a granular street name, while still letting the admin click the map to pin exact locations.
- **Global `before_request` CSRF check (`features.py`):** Placing CSRF verification in `@app.before_request` ensures every `POST` route—across both `app.py` and `features.py`, including JavaScript location updates—is protected in one place instead of relying on per-route checks.
- **Linking CLI drivers by license number:** `drivers_page()` matches `lower(license_number)` when creating a driver login account (`WHERE account_id IS NULL`), allowing existing `create_driver.py` records and their assigned deliveries to gain portal login access seamlessly.

---

## Known limitations

- **Granular street addresses can miss Nominatim geocoding:** OpenStreetMap Nominatim may return no result for detailed local street/estate names (such as specific industrial estate sub-addresses), leaving `pickup_lat/lng` blank until the admin clicks the map or enters coordinates manually on `/deliveries/<id>/track`.
- **Rate limits and public demo dependencies:** `routing.py` sleeps 1 second per geocoding call to respect Nominatim's 1 req/sec policy, and the live road polyline uses OSRM's public demo server (`router.project-osrm.org`), which has no SLA for production traffic.
- **Polling-based live tracking:** User and admin tracking pages poll `GET /deliveries/<id>/location` every 10 seconds while the page is open, and driver GPS updates depend on the driver keeping `/deliveries/<id>/track` open in a browser with location permission granted.
- **Warehouses dependency in `/admin/orders/new`:** While `/admin/warehouses` and `/admin/route` pages were removed from the Admin UI, the `warehouses` table remains in `init_db()` and `/admin/orders/new` still requires at least one active warehouse row in the database to submit an admin-created order.
- **Limited automated test coverage:** `tests/test_app.py` covers 5 unit and auth/CSRF guard checks using a mocked `db.get_db`; full end-to-end PostgreSQL integration tests for assignment rollbacks, pin updates, and live location endpoints are not yet automated.
- **Legacy unused static/template files:** Unused template/CSS files (`templates/index.html`, `templates/navbar.html`, `static/auth.css`, `static/login.css`, `static/navbar.css`) remain in the repository from earlier iterations; active pages extend `templates/base.html` and load `static/style.css` and `static/app.js`.
=======
# LogiRoute -- Logistics Route & Delivery Optimization Platform

A Flask-based logistics management web application that helps companies
submit delivery requests and allows administrators to review requests,
assign available vehicles and drivers, and manage delivery progress.

> **Project status:** This repository implements delivery request
> management, resource assignment, and status tracking. Automatic route
> optimization / live GPS navigation is not currently implemented; those
> are possible future enhancements.

## Business Problem

Logistics teams need a single place to manage company delivery requests,
vehicle availability, driver assignments, and delivery status. Manual
coordination can lead to duplicate assignments, poor visibility, and
capacity mismatches.

LogiRoute provides a role-based workflow to organize these operations
and maintain delivery information in a local database.

## Main Features

### Company / User

-   Register a company account and log in.
-   Submit a delivery request with pickup and destination addresses.
-   Enter goods description, requested date, deadline, weight, volume,
    and priority.
-   View submitted delivery requests and their statuses.
-   Update or delete a delivery while it is still **Pending**.
-   View company profile information.
-   Reset password through the password-reset flow.

### Administrator

-   Log in through the separate admin login page.
-   View the admin dashboard and delivery requests.
-   Accept pending requests by selecting an available vehicle and
    driver.
-   Reject pending requests with a rejection reason.
-   Update delivery status (for example, In Transit, Delivered, or
    Cancelled).
-   Add vehicles and change their availability/status.

### Delivery Resource Management

-   Store vehicle registration number, type, weight capacity, volume
    capacity, current location, and status.
-   Store driver details, license information, location, and status.
-   Validate resource availability and delivery capacity before
    assignment.
-   Track vehicle and driver status when deliveries are assigned or
    moved through the workflow.

## Delivery Workflow

``` text
Company registers / logs in
          |
          v
Creates a delivery request
          |
          v
Request status: Pending
          |
          v
Admin reviews request
     /           \
 Accept           Reject
   |                |
Assign vehicle      Enter rejection reason
and driver          |
   |                v
   v              Rejected
Confirmed
   |
   v
In Transit
   |
   v
Delivered / Cancelled
```

## Technology Stack

  Component            Technology
  -------------------- -------------------------------------------
  Backend              Python, Flask
  Database             PostgreSQL
  Authentication       Flask sessions, Werkzeug password hashing
  Frontend             HTML, CSS, Jinja2 templates
  Styling              CSS, Bootstrap-compatible classes
  Development server   Flask

## Database Design

The application initializes and updates its PostgreSQL database using
`init_db()` in `app.py`.

  -----------------------------------------------------------------------
  Table                               Purpose
  ----------------------------------- -----------------------------------
  `accounts`                          Company and administrator accounts,
                                      email, hashed password, role

  `password_resets`                   Password reset tokens and related
                                      reset information

  `delivery_requests`                 Pickup/destination, goods, dates,
                                      status, weight, volume, priority,
                                      assignments

  `vehicles`                          Vehicle registration, type,
                                      carrying capacity, location, status

  `drivers`                           Driver contact and license details,
                                      location, status

  `warehouses`                        Warehouse name, address, city,
                                      capacity, and status
  -----------------------------------------------------------------------

Delivery requests also store assignment references and fields for
estimated distance and duration. These fields are intended to support
logistics planning.

## Project Structure

``` text
Logistics route & Delivery Optimization Platform/
├── app.py
├── create_admin.py
├── create_driver.py
├── mail.py
├── requirements.txt
├── db.py
├── migrate_data.py
├── static/
│   ├── auth.css
│   ├── login.css
│   ├── navbar.css
│   └── style.css
└── templates/
    ├── admin_dashboard.html
    ├── admin_requests.html
    ├── admin_vehicles.html
    ├── base.html
    ├── error.html
    ├── forgot_password.html
    ├── index.html
    ├── landing.html
    ├── login.html
    ├── navbar.html
    ├── new_delivery.html
    ├── register.html
    ├── reset_password.html
    ├── update_delivery.html
    ├── user_dashboard.html
    ├── user_deliveries.html
    ├── user_entry.html
    └── user_profile.html
```

## Run Locally

### Requirements

-   Python 3.10+ (Python 3.11 or 3.12 recommended)
-   pip

### 1. Clone the repository

``` bash
git clone <your-repository-url>
cd "Logistics route & Delivery Optimization Platform"
```

### 2. Create and activate a virtual environment

**Windows:**

``` bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**

``` bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

``` bash
pip install -r requirements.txt
```

### 4. Create an administrator account

``` bash
python create_admin.py
```

Enter the admin name, email, and password when prompted. The password is
stored as a hash.

### 5. Start the application

``` bash
python app.py
```

Open:

``` text
http://127.0.0.1:5000
```

The application uses PostgreSQL. `init_db()` creates any missing tables.

1. Create a database named `logistics`.
2. Copy `.env.example` to `.env` and set your password.
3. Run `pip install -r requirements.txt`.
4. Optional: run `python migrate_data.py` once to copy old data from `database.db`.
5. Run `python app.py`.

## Demo / Account Setup

-   **Admin:** Create an administrator using `python create_admin.py`.
-   **Company:** Register through the Company Registration page.
-   **Driver:** Add driver records using `python create_driver.py`.

No default demo password is included. Use accounts you create locally.

## Validation and Business Rules

The application includes server-side checks such as:

-   Separate administrator and company login roles.
-   Company users can access only their own delivery requests.
-   Only pending requests can be accepted or rejected by the
    administrator.
-   Rejection requires a reason.
-   Vehicle and driver must be available before assignment.
-   Delivery weight and volume must be valid positive values.
-   Selected vehicle must have sufficient weight and volume capacity.
-   Only permitted delivery statuses can be submitted.
-   Pending delivery requests can be edited or deleted by their owning
    company.
-   Passwords are hashed rather than stored as plain text.

## Design Choices

-   **PostgreSQL:** Relational database used for a student project and
    demonstration.
-   **Flask:** Lightweight backend with routes and Jinja templates.
-   **Role-based access:** Company and administrator workflows are
    separated.
-   **Capacity checks:** Prevent assignment to a vehicle that cannot
    carry the requested load.
-   **Status-based editing:** Companies can modify requests before they
    are accepted, reducing inconsistencies after assignment.
-   **Password hashing:** Uses Werkzeug password hashing for account
    security.
-   **Database initialization:** Creates tables and adds new columns
    without requiring the user to manually recreate the database.

## Known Limitations

-   Route optimization is not yet automatically calculated.
-   Distance and duration fields are available in the database, but live
    routing integration is not included.
-   No live GPS tracking or driver mobile application.
-   No real-time notifications or dispatch messaging.
-   The setup is intended for local/demo use; a production deployment would
    typically use PostgreSQL or another managed database.
-   Email/password-reset functionality requires correct email/SMTP
    configuration.
-   The app has not been load-tested for production-scale traffic.

## Future Enhancements

-   Integrate Google Maps or OpenStreetMap routing APIs.
-   Optimize delivery routes based on distance, delivery deadline, and
    priority.
-   Add live GPS tracking and map visualization.
-   Build a driver dashboard or mobile application.
-   Add automated notifications for status changes.
-   Add delivery analytics, fleet utilization, and performance reports.
-   Migrate to PostgreSQL for production deployment.

## Project Objective

The objective of LogiRoute is to demonstrate an end-to-end logistics
workflow---from company delivery request creation to administrator
review, vehicle/driver assignment, and delivery status updates---while
providing a foundation for future route optimization features.
>>>>>>> 1f3e03d6550a21d45dbe67298690c9a6bb6d851f
