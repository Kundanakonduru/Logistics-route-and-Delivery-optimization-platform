# LogiRoute -- Logistics Route & Delivery Optimization Platform

A Flask-based logistics management web application that helps companies
submit delivery requests and allows administrators to review requests,
assign available vehicles and drivers, and manage delivery progress.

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
  Database             SQLite
  Authentication       Flask sessions, Werkzeug password hashing
  Frontend             HTML, CSS, Jinja2 templates
  Styling              CSS, Bootstrap-compatible classes
  Development server   Flask

## Database Design

The application initializes and updates its SQLite database using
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
├── database.db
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

The application uses SQLite. `init_db()` creates missing tables and adds
newer delivery-request columns where necessary. **Back up `database.db`
before making database changes.**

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

-   **SQLite:** Simple local database setup for a student project and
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
-   SQLite is suitable for local/demo use; a production deployment would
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

## Conclusion

LogiRoute is a logistics management platform designed to simplify delivery operations and improve efficiency. It allows companies to create delivery requests and track their status, while administrators manage vehicles, drivers, and delivery assignments. The system provides role-based access and centralized delivery management using Flask, Python, SQLite, HTML, CSS, and Jinja2. It improves coordination, transparency, and resource utilization. Future enhancements include automated route optimization, GPS tracking, and map integration to make logistics operations smarter and more efficient.
