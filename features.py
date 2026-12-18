"""CSRF protection, drivers, order map tracking and analytics."""
import math
import secrets
from datetime import datetime, timezone

import psycopg
from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from rules import date_error, delay_label
from routing import SPEED_KMH, distance_km, geocode

ACTIVE = "('Confirmed', 'In Transit')"


def csrf_token():
    return session.setdefault("csrf_token", secrets.token_hex(16))


def _valid_coord(lat, lng):
    return (
        lat is not None
        and lng is not None
        and math.isfinite(lat)
        and math.isfinite(lng)
        and -90 <= lat <= 90
        and -180 <= lng <= 180
    )


def _authorized_delivery(db, delivery_id):
    role = session.get("role")
    account_id = session.get("account_id")
    delivery = db.execute("""
        SELECT d.*, a.name AS company_name, a.email AS company_email,
               v.registration_number AS vehicle_number,
               v.vehicle_type AS assigned_vehicle_type,
               dr.name AS driver_name, dr.phone AS driver_phone
        FROM delivery_requests d
        JOIN accounts a ON a.id = d.account_id
        LEFT JOIN vehicles v ON v.id = d.assigned_vehicle_id
        LEFT JOIN drivers dr ON dr.id = d.assigned_driver_id
        WHERE d.id = %s
    """, (delivery_id,)).fetchone()
    if not delivery:
        return None
    if role == "admin":
        return delivery
    if role == "user" and delivery["account_id"] == account_id:
        return delivery
    if role == "driver":
        driver = db.execute("SELECT id FROM drivers WHERE account_id = %s", (account_id,)).fetchone()
        if driver and delivery["assigned_driver_id"] == driver["id"]:
            return delivery
    return False


def register_features(app, login_required, stamp_status):
    app.jinja_env.globals.update(csrf_token=csrf_token, delay_label=delay_label)

    @app.route("/admin/orders/new", methods=["GET", "POST"])
    @login_required("admin")
    def admin_new_order():
        with get_db() as db:
            companies = db.execute("SELECT id, name FROM accounts WHERE role = 'user' ORDER BY name").fetchall()
            warehouses = db.execute("SELECT * FROM warehouses WHERE status = 'Active' ORDER BY name").fetchall()
        if request.method == "POST":
            f = request.form
            company = f.get("account_id", type=int)
            warehouse = next((w for w in warehouses if w["id"] == f.get("warehouse_id", type=int)), None)
            destination, goods = f.get("delivery_address", "").strip(), f.get("goods_description", "").strip()
            weight, volume = f.get("weight_kg", type=float), f.get("volume_m3", type=float)
            deadline = f.get("delivery_deadline") or None
            if not (warehouse and destination and goods and any(c["id"] == company for c in companies)
                    and weight and volume and 0 < weight < 1e9 and 0 < volume < 1e9) or date_error(None, deadline):
                flash("Fill in every field with valid values.", "error")
            else:
                with get_db() as db:
                    db.execute("""INSERT INTO delivery_requests (account_id, warehouse_id, pickup_address,
                        delivery_address, goods_description, weight_kg, volume_m3, delivery_deadline)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (company, warehouse["id"], f"{warehouse['address']}, {warehouse['city']}",
                         destination, goods, weight, volume, deadline))
                flash("Order created. Now assign a vehicle and driver.", "success")
                return redirect(url_for("admin_requests"))
        return render_template("new_order.html", companies=companies, warehouses=warehouses)

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            if not secrets.compare_digest(sent.encode(), session.get("csrf_token", "").encode() or b"-"):
                abort(400)

    @app.route("/driver/login", methods=["GET", "POST"])
    def driver_login():
        if request.method == "POST":
            with get_db() as db:
                account = db.execute("SELECT * FROM accounts WHERE email = %s AND role = 'driver'",
                                     (request.form.get("email", "").strip().lower(),)).fetchone()
            if account and check_password_hash(account["password_hash"], request.form.get("password", "")):
                session.clear()
                session.update(account_id=account["id"], name=account["name"], role="driver")
                session.permanent = True
                return redirect(url_for("driver_home"))
            flash("Invalid driver email or password.", "error")
        return render_template("driver_login.html")

    @app.route("/driver", methods=["GET", "POST"])
    @login_required("driver")
    def driver_home():
        with get_db() as db:
            driver = db.execute("SELECT * FROM drivers WHERE account_id = %s",
                                (session["account_id"],)).fetchone()
            if not driver:
                abort(403)
            if request.method == "POST":
                delivery = db.execute("""SELECT * FROM delivery_requests
                    WHERE id = %s AND assigned_driver_id = %s FOR UPDATE""",
                    (request.form.get("delivery_id", type=int), driver["id"])).fetchone()
                step = {"Confirmed": ("In Transit", "In Transit", "On Delivery"),
                        "In Transit": ("Delivered", "Available", "Available")}
                if delivery and delivery["status"] in step:
                    status, vehicle_status, driver_status = step[delivery["status"]]
                    db.execute("UPDATE delivery_requests SET status = %s WHERE id = %s",
                               (status, delivery["id"]))
                    if status == "In Transit" and delivery["current_lat"] is None and delivery["pickup_lat"] is not None:
                        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                        db.execute(
                            "UPDATE delivery_requests SET current_lat = %s, current_lng = %s, location_updated_at = %s WHERE id = %s",
                            (delivery["pickup_lat"], delivery["pickup_lng"], now_str, delivery["id"]),
                        )
                    elif status == "Delivered" and delivery["delivery_lat"] is not None:
                        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                        db.execute(
                            "UPDATE delivery_requests SET current_lat = %s, current_lng = %s, location_updated_at = %s WHERE id = %s",
                            (delivery["delivery_lat"], delivery["delivery_lng"], now_str, delivery["id"]),
                        )
                    db.execute("UPDATE vehicles SET status = %s WHERE id = %s",
                               (vehicle_status, delivery["assigned_vehicle_id"]))
                    db.execute("UPDATE drivers SET status = %s WHERE id = %s", (driver_status, driver["id"]))
                    stamp_status(db, delivery["id"], status)
                    flash(f"Marked {status}.", "success")
                next_url = request.form.get("next")
                if next_url == "track" and delivery:
                    return redirect(url_for("track_delivery", delivery_id=delivery["id"]))
                return redirect(url_for("driver_home"))
            deliveries = db.execute("""SELECT * FROM delivery_requests
                WHERE assigned_driver_id = %s ORDER BY id DESC""", (driver["id"],)).fetchall()
        return render_template("driver_home.html", deliveries=deliveries)

    @app.route("/admin/drivers", methods=["GET", "POST"])
    @login_required("admin")
    def drivers_page():
        if request.method == "POST":
            f = {k: request.form.get(k, "").strip() for k in
                 ("name", "phone", "license_number", "license_category", "current_location", "email", "password")}
            if not all(f.values()) or len(f["password"]) < 8:
                flash("Fill in every field. Passwords need at least 8 characters.", "error")
            else:
                try:
                    with get_db() as db:
                        account_id = db.execute("""INSERT INTO accounts (name, email, password_hash, role)
                            VALUES (%s, %s, %s, 'driver') RETURNING id""",
                            (f["name"], f["email"].lower(), generate_password_hash(f["password"]))).fetchone()["id"]
                        # An existing driver without a login (added from the terminal) gets linked
                        linked = db.execute("""UPDATE drivers SET account_id = %s
                            WHERE lower(license_number) = lower(%s) AND account_id IS NULL""",
                            (account_id, f["license_number"])).rowcount
                        if not linked:
                            db.execute("""INSERT INTO drivers (name, phone, license_number,
                                license_category, current_location, account_id) VALUES (%s,%s,%s,%s,%s,%s)""",
                                (f["name"], f["phone"], f["license_number"].upper(),
                                 f["license_category"], f["current_location"], account_id))
                    flash("Driver saved.", "success")
                except psycopg.IntegrityError:
                    flash("That email or license number is already in use.", "error")
            return redirect(url_for("drivers_page"))
        with get_db() as db:
            drivers = db.execute("SELECT * FROM drivers ORDER BY id DESC").fetchall()
        return render_template("drivers.html", drivers=drivers)

    @app.route("/admin/drivers/<int:driver_id>/toggle", methods=["POST"])
    @login_required("admin")
    def toggle_driver(driver_id):
        with get_db() as db:
            changed = db.execute("""UPDATE drivers SET status =
                CASE status WHEN 'Available' THEN 'Off Duty' ELSE 'Available' END
                WHERE id = %s AND status IN ('Available', 'Off Duty')""", (driver_id,)).rowcount
        if not changed:
            flash("A driver with an active delivery cannot be changed.", "error")
        return redirect(url_for("drivers_page"))

    @app.route("/deliveries/<int:delivery_id>/track")
    @login_required()
    def track_delivery(delivery_id):
        with get_db() as db:
            delivery = _authorized_delivery(db, delivery_id)
            if delivery is None:
                abort(404)
            if delivery is False:
                abort(403)
            if delivery["status"] in ("Pending", "Rejected", "Cancelled"):
                flash("Map tracking is available once the order is accepted by an admin.", "warning")
                role = session.get("role")
                if role == "admin":
                    return redirect(url_for("admin_requests"))
                if role == "driver":
                    return redirect(url_for("driver_home"))
                return redirect(url_for("user_deliveries"))

            # Auto-pin pickup and delivery coordinates if not yet pinned
            if delivery["pickup_lat"] is None or delivery["delivery_lat"] is None:
                p_pt = (delivery["pickup_lat"], delivery["pickup_lng"]) if delivery["pickup_lat"] is not None else geocode(delivery["pickup_address"])
                d_pt = (delivery["delivery_lat"], delivery["delivery_lng"]) if delivery["delivery_lat"] is not None else geocode(delivery["delivery_address"])
                if p_pt or d_pt:
                    dist = round(distance_km(p_pt, d_pt), 1) if (p_pt and d_pt) else delivery["estimated_distance_km"]
                    mins = round(dist / SPEED_KMH * 60) if dist is not None else delivery["estimated_duration_minutes"]
                    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                    db.execute("""
                        UPDATE delivery_requests
                        SET pickup_lat = COALESCE(%s, pickup_lat),
                            pickup_lng = COALESCE(%s, pickup_lng),
                            delivery_lat = COALESCE(%s, delivery_lat),
                            delivery_lng = COALESCE(%s, delivery_lng),
                            current_lat = COALESCE(current_lat, %s),
                            current_lng = COALESCE(current_lng, %s),
                            location_updated_at = COALESCE(location_updated_at, %s),
                            estimated_distance_km = COALESCE(%s, estimated_distance_km),
                            estimated_duration_minutes = COALESCE(%s, estimated_duration_minutes)
                        WHERE id = %s
                    """, (
                        p_pt[0] if p_pt else None,
                        p_pt[1] if p_pt else None,
                        d_pt[0] if d_pt else None,
                        d_pt[1] if d_pt else None,
                        p_pt[0] if p_pt else None,
                        p_pt[1] if p_pt else None,
                        now_str if p_pt else None,
                        dist,
                        mins,
                        delivery_id,
                    ))
                    delivery = _authorized_delivery(db, delivery_id)

        return render_template("track_delivery.html", delivery=delivery)

    @app.route("/deliveries/<int:delivery_id>/pins", methods=["POST"])
    @login_required("admin")
    def update_delivery_pins(delivery_id):
        p_lat = request.form.get("pickup_lat", type=float)
        p_lng = request.form.get("pickup_lng", type=float)
        d_lat = request.form.get("delivery_lat", type=float)
        d_lng = request.form.get("delivery_lng", type=float)
        c_lat = request.form.get("current_lat", type=float)
        c_lng = request.form.get("current_lng", type=float)

        if not (_valid_coord(p_lat, p_lng) and _valid_coord(d_lat, d_lng)):
            flash("Please set valid pickup and delivery coordinates on the map.", "error")
            return redirect(url_for("track_delivery", delivery_id=delivery_id))

        dist = round(distance_km((p_lat, p_lng), (d_lat, d_lng)), 1)
        mins = round(dist / SPEED_KMH * 60)
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        with get_db() as db:
            delivery = db.execute("SELECT id, current_lat, current_lng FROM delivery_requests WHERE id = %s", (delivery_id,)).fetchone()
            if not delivery:
                abort(404)
            has_cur = _valid_coord(c_lat, c_lng)
            new_c_lat = c_lat if has_cur else (delivery["current_lat"] if delivery["current_lat"] is not None else p_lat)
            new_c_lng = c_lng if has_cur else (delivery["current_lng"] if delivery["current_lng"] is not None else p_lng)
            db.execute("""
                UPDATE delivery_requests
                SET pickup_lat = %s,
                    pickup_lng = %s,
                    delivery_lat = %s,
                    delivery_lng = %s,
                    current_lat = %s,
                    current_lng = %s,
                    location_updated_at = %s,
                    estimated_distance_km = %s,
                    estimated_duration_minutes = %s
                WHERE id = %s
            """, (p_lat, p_lng, d_lat, d_lng, new_c_lat, new_c_lng, now_str, dist, mins, delivery_id))

        flash("Pickup, delivery, and package map pins saved and sent to the driver.", "success")
        return redirect(url_for("track_delivery", delivery_id=delivery_id))

    @app.route("/deliveries/<int:delivery_id>/location", methods=["GET", "POST"])
    @login_required()
    def delivery_location(delivery_id):
        with get_db() as db:
            delivery = _authorized_delivery(db, delivery_id)
            if delivery is None:
                abort(404)
            if delivery is False:
                abort(403)

            if request.method == "POST":
                if session.get("role") not in ("driver", "admin"):
                    abort(403)
                lat = request.form.get("lat", type=float)
                lng = request.form.get("lng", type=float)
                if not _valid_coord(lat, lng):
                    return jsonify({"ok": False, "error": "Invalid coordinates."}), 400
                now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                db.execute(
                    "UPDATE delivery_requests SET current_lat = %s, current_lng = %s, location_updated_at = %s WHERE id = %s",
                    (lat, lng, now_str, delivery_id),
                )
                return jsonify({
                    "ok": True,
                    "current_lat": lat,
                    "current_lng": lng,
                    "location_updated_at": now_str,
                })

            return jsonify({
                "status": delivery["status"],
                "pickup_lat": delivery["pickup_lat"],
                "pickup_lng": delivery["pickup_lng"],
                "delivery_lat": delivery["delivery_lat"],
                "delivery_lng": delivery["delivery_lng"],
                "current_lat": delivery["current_lat"],
                "current_lng": delivery["current_lng"],
                "location_updated_at": delivery["location_updated_at"],
            })

    @app.route("/admin/analytics")
    @login_required("admin")
    def analytics():
        with get_db() as db:
            statuses = db.execute("""SELECT status, COUNT(*) AS total FROM delivery_requests
                GROUP BY status ORDER BY status""").fetchall()
            timing = db.execute("""SELECT COUNT(*) AS total,
                COUNT(*) FILTER (WHERE left(delivered_at, 10) <= delivery_deadline) AS on_time
                FROM delivery_requests WHERE delivered_at IS NOT NULL AND delivery_deadline IS NOT NULL""").fetchone()
            fleet = db.execute(f"""SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE id IN
                (SELECT assigned_vehicle_id FROM delivery_requests WHERE status IN {ACTIVE})) AS busy
                FROM vehicles""").fetchone()
            rows = db.execute("SELECT status, delivery_deadline, delivered_at FROM delivery_requests").fetchall()
        delayed = sum(1 for row in rows if delay_label(row))
        return render_template("analytics.html", statuses=statuses, timing=timing, fleet=fleet, delayed=delayed)
