from datetime import date


def date_error(requested, deadline):
    try:
        start = date.fromisoformat(requested) if requested else None
        end = date.fromisoformat(deadline) if deadline else None
    except ValueError:
        return "Enter valid dates."
    if start and end and end < start:
        return "The deadline cannot be before the requested date."
    return None


def delay_label(delivery):
    """'Delayed', 'Completed (delayed)' or '' for a delivery row."""
    deadline = delivery["delivery_deadline"]
    if not deadline:
        return ""
    status = delivery["status"]
    if status == "Delivered":
        done = delivery.get("delivered_at")
        return "Completed (delayed)" if done and done[:10] > deadline else ""
    if status in ("Pending", "Confirmed", "In Transit") and date.today().isoformat() > deadline:
        return "Delayed"
    return ""
