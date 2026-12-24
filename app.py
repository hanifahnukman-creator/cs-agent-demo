import os
import sqlite3
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "support.db"

app = Flask(__name__)
CORS(app)

SEED_CUSTOMERS = [
    ("CUST-001", "Aiman", "+60123456701", "aiman@example.com", "VIP"),
    ("CUST-002", "Siti", "+60123456702", "siti@example.com", "Standard"),
    ("CUST-003", "Danial", "+60123456703", "danial@example.com", "Standard"),
    ("CUST-004", "Farah", "+60123456704", "farah@example.com", "VIP"),
]

SEED_ORDERS = [
    ("ORD-101", "CUST-001", "Aiman", "Wireless Earbuds Pro", 249.00, "Out for delivery", "Today before 6:00 PM", 0),
    ("ORD-102", "CUST-002", "Siti", "Mechanical Keyboard", 389.00, "Processing at warehouse", "In 2-3 business days", 1),
    ("ORD-103", "CUST-003", "Danial", "USB-C Hub", 129.00, "Delivered", "Delivered yesterday", 0),
    ("ORD-110", "CUST-004", "Farah", "Gaming Mouse", 199.00, "Packed", "Tomorrow", 1),
]

SEED_PAYMENTS = [
    ("PAY-001", "ORD-101", "CUST-001", 249.00, "MYR", "Card", "paid", "TXN-9001", "2026-12-20T10:15:00"),
    ("PAY-002", "ORD-102", "CUST-002", 389.00, "MYR", "FPX", "paid", "TXN-9002", "2026-12-21T14:20:00"),
    ("PAY-003", "ORD-103", "CUST-003", 129.00, "MYR", "DuitNow", "paid", "TXN-9003", "2026-12-18T09:05:00"),
    ("PAY-004", "ORD-110", "CUST-004", 199.00, "MYR", "Card", "paid", "TXN-9004", "2026-12-22T16:40:00"),
]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def normalize_id(value: str) -> str:
    return value.upper().replace(" ", "").replace("-", "")


def log_event(conn, event_type: str, reference_id: str, details: str):
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO call_events (event_type, reference_id, details, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (event_type, reference_id, details, now),
    )


def attach_payment_and_refunds(conn, order_row):
    order_dict = dict(order_row)
    payment = conn.execute(
        "SELECT * FROM payments WHERE order_id = ?",
        (order_dict["order_id"],),
    ).fetchone()
    refunds = conn.execute(
        "SELECT * FROM refunds WHERE order_id = ? ORDER BY id DESC",
        (order_dict["order_id"],),
    ).fetchall()

    order_dict["payment"] = dict(payment) if payment else None
    order_dict["refunds"] = [dict(r) for r in refunds]
    return order_dict


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT UNIQUE NOT NULL,
                email TEXT,
                tier TEXT NOT NULL DEFAULT 'Standard'
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                normalized_id TEXT UNIQUE NOT NULL,
                customer_id TEXT,
                customer TEXT NOT NULL,
                item TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0.0,
                status TEXT NOT NULL,
                eta TEXT NOT NULL,
                can_cancel INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                payment_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                customer_id TEXT,
                amount REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'MYR',
                method TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'paid',
                transaction_ref TEXT,
                paid_at TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (order_id),
                FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS refunds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                refund_id TEXT UNIQUE NOT NULL,
                payment_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                amount REAL NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'approved',
                created_at TEXT NOT NULL,
                FOREIGN KEY (payment_id) REFERENCES payments (payment_id),
                FOREIGN KEY (order_id) REFERENCES orders (order_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL,
                order_id TEXT,
                priority TEXT NOT NULL DEFAULT 'normal',
                status TEXT NOT NULL DEFAULT 'open',
                issue TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS escalations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                escalation_id TEXT UNIQUE NOT NULL,
                ticket_id TEXT,
                reason TEXT NOT NULL,
                summary TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                created_at TEXT NOT NULL,
                FOREIGN KEY (ticket_id) REFERENCES tickets (ticket_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS outbound_calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                call_id TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                reason TEXT NOT NULL,
                scheduled_for TEXT,
                status TEXT NOT NULL DEFAULT 'queued',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS call_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                reference_id TEXT,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)

        if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO customers (customer_id, name, phone, email, tier)
                VALUES (?, ?, ?, ?, ?)
                """,
                SEED_CUSTOMERS,
            )

        if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
            for order_id, customer_id, customer, item, amount, status, eta, can_cancel in SEED_ORDERS:
                conn.execute(
                    """
                    INSERT INTO orders (order_id, normalized_id, customer_id, customer, item, amount, status, eta, can_cancel)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, normalize_id(order_id), customer_id, customer, item, amount, status, eta, can_cancel),
                )

        if conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO payments (
                    payment_id, order_id, customer_id, amount, currency,
                    method, status, transaction_ref, paid_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_PAYMENTS,
            )

        conn.commit()


# Ensure tables exist when imported by Gunicorn as well as direct runs
init_db()


# --- CUSTOMERS ---
@app.route("/api/customers", methods=["GET"])
def list_customers():
    with get_db() as conn:
        rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM customers ORDER BY customer_id ASC").fetchall()
        ]
    return jsonify({"customers": rows})


@app.route("/api/customers/<query>", methods=["GET"])
def get_customer(query):
    q = query.strip()
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT * FROM customers
            WHERE UPPER(customer_id) = UPPER(?)
               OR phone = ?
               OR LOWER(name) = LOWER(?)
            """,
            (q, q, q),
        ).fetchone()
        if not row:
            return jsonify({"error": f"Customer '{query}' not found."}), 404
        log_event(conn, "CUSTOMER_LOOKUP", row["customer_id"], f"Looked up customer {row['name']}")
        conn.commit()
    return jsonify(dict(row))


# --- ORDERS (WITH NESTED PAYMENT & REFUNDS) ---
@app.route("/api/orders", methods=["GET"])
def list_orders():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY order_id ASC").fetchall()
        orders = [attach_payment_and_refunds(conn, r) for r in rows]
    return jsonify({"orders": orders})


@app.route("/api/orders/<order_id>", methods=["GET"])
def get_order(order_id):
    cleaned = normalize_id(order_id)
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT order_id, customer_id, customer, item, amount, status, eta, can_cancel
            FROM orders
            WHERE normalized_id = ?
            """,
            (cleaned,),
        ).fetchone()
        if not row:
            return jsonify({"error": f"Order {order_id} not found."}), 404

        order_payload = attach_payment_and_refunds(conn, row)
        log_event(conn, "ORDER_LOOKUP", row["order_id"], f"Status: {row['status']}")
        conn.commit()
    return jsonify(order_payload)


@app.route("/api/orders/<order_id>/cancel", methods=["POST"])
def cancel_order(order_id):
    cleaned = normalize_id(order_id)
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE normalized_id = ?", (cleaned,)
        ).fetchone()
        if not row:
            return jsonify({"error": f"Order {order_id} not found."}), 404
        if row["status"] == "Cancelled":
            updated = conn.execute("SELECT * FROM orders WHERE order_id = ?", (row["order_id"],)).fetchone()
            return jsonify({
                "message": "Order is already cancelled.",
                "order": attach_payment_and_refunds(conn, updated),
            }), 200
        if not row["can_cancel"]:
            return jsonify({
                "error": f"Order {row['order_id']} cannot be cancelled because status is '{row['status']}'.",
                "eligible": False,
            }), 400

        conn.execute(
            "UPDATE orders SET status = 'Cancelled', eta = 'N/A', can_cancel = 0 WHERE order_id = ?",
            (row["order_id"],),
        )
        log_event(conn, "ORDER_CANCELLED", row["order_id"], f"Cancelled {row['item']} (RM {row['amount']:.2f})")
        updated = conn.execute("SELECT * FROM orders WHERE order_id = ?", (row["order_id"],)).fetchone()
        order_payload = attach_payment_and_refunds(conn, updated)
        conn.commit()

    return jsonify({"message": f"Order {row['order_id']} cancelled.", "order": order_payload}), 200


# --- PAYMENTS & REFUNDS ---
@app.route("/api/payments/order/<order_id>", methods=["GET"])
def get_payment_by_order(order_id):
    cleaned = normalize_id(order_id)
    with get_db() as conn:
        order = conn.execute(
            "SELECT order_id FROM orders WHERE normalized_id = ?", (cleaned,)
        ).fetchone()
        if not order:
            return jsonify({"error": f"Order {order_id} not found."}), 404

        payment = conn.execute(
            "SELECT * FROM payments WHERE order_id = ?", (order["order_id"],)
        ).fetchone()
        if not payment:
            return jsonify({"error": f"No payment found for {order['order_id']}."}), 404

        log_event(conn, "PAYMENT_LOOKUP", payment["payment_id"], f"Order {order['order_id']} ({payment['status']})")
        conn.commit()
    return jsonify(dict(payment))


@app.route("/api/refunds", methods=["POST"])
def create_refund():
    data = request.get_json() or {}
    order_id_raw = data.get("order_id", "")
    reason = data.get("reason", "Customer requested refund")
    cleaned = normalize_id(order_id_raw)
    created_at = datetime.now().isoformat(timespec="seconds")

    with get_db() as conn:
        order = conn.execute(
            "SELECT * FROM orders WHERE normalized_id = ?", (cleaned,)
        ).fetchone()
        if not order:
            return jsonify({"error": f"Order {order_id_raw} not found."}), 404

        payment = conn.execute(
            "SELECT * FROM payments WHERE order_id = ?", (order["order_id"],)
        ).fetchone()
        if not payment:
            return jsonify({"error": f"No payment record for {order['order_id']}."}), 404

        if payment["status"] == "refunded":
            return jsonify({"error": f"Payment {payment['payment_id']} is already refunded."}), 400

        status = "approved" if order["status"] == "Cancelled" else "pending_review"
        amount = float(data.get("amount") or payment["amount"])
        if amount <= 0 or amount > payment["amount"]:
            return jsonify({"error": "Invalid refund amount."}), 400

        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM refunds").fetchone()[0]
        refund_id = f"RFD-{next_num:03d}"

        conn.execute(
            """
            INSERT INTO refunds (refund_id, payment_id, order_id, amount, reason, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (refund_id, payment["payment_id"], order["order_id"], amount, reason, status, created_at),
        )

        if status == "approved":
            conn.execute(
                "UPDATE payments SET status = 'refunded' WHERE payment_id = ?",
                (payment["payment_id"],),
            )

        log_event(
            conn,
            "REFUND_CREATED",
            refund_id,
            f"{order['order_id']} - {payment['currency']} {amount:.2f} ({status})",
        )
        updated_order = conn.execute(
            "SELECT * FROM orders WHERE order_id = ?", (order["order_id"],)
        ).fetchone()
        conn.commit()

    return jsonify({
        "message": f"Refund {refund_id} recorded ({status}).",
        "refund": {
            "refund_id": refund_id,
            "payment_id": payment["payment_id"],
            "order_id": order["order_id"],
            "amount": amount,
            "currency": payment["currency"],
            "reason": reason,
            "status": status,
            "created_at": created_at,
        },
        "order": attach_payment_and_refunds(conn, updated_order) if False else None,
    }), 201


# --- TICKETS ---
@app.route("/api/tickets", methods=["POST"])
def create_ticket():
    data = request.get_json() or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    customer_name = data.get("customer_name", "Unknown")
    order_id = data.get("order_id") or None
    priority = data.get("priority", "normal")
    issue = data.get("issue", "")
    summary = data.get("summary", "")

    with get_db() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM tickets").fetchone()[0]
        ticket_id = f"TKT-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO tickets (ticket_id, customer_name, order_id, priority, status, issue, summary, created_at)
            VALUES (?, ?, ?, ?, 'open', ?, ?, ?)
            """,
            (ticket_id, customer_name, order_id, priority, issue, summary, created_at),
        )
        log_event(conn, "TICKET_CREATED", ticket_id, f"{customer_name} - {issue}")
        conn.commit()

    ticket = {
        "ticket_id": ticket_id,
        "customer_name": customer_name,
        "order_id": order_id,
        "priority": priority,
        "status": "open",
        "issue": issue,
        "summary": summary,
        "created_at": created_at,
    }
    return jsonify({"message": "Ticket created", "ticket": ticket}), 201


# --- ESCALATIONS ---
@app.route("/api/escalate", methods=["POST"])
def escalate():
    data = request.get_json() or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    ticket_id = data.get("ticket_id") or None
    reason = data.get("reason", "Customer requested human agent")
    summary = data.get("summary", "")

    with get_db() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM escalations").fetchone()[0]
        escalation_id = f"ESC-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO escalations (escalation_id, ticket_id, reason, summary, status, created_at)
            VALUES (?, ?, ?, ?, 'queued', ?)
            """,
            (escalation_id, ticket_id, reason, summary, created_at),
        )
        log_event(conn, "ESCALATED", escalation_id, reason)
        conn.commit()

    entry = {
        "escalation_id": escalation_id,
        "ticket_id": ticket_id,
        "reason": reason,
        "summary": summary,
        "status": "queued",
        "created_at": created_at,
    }
    return jsonify({
        "message": "Warm transfer initiated to human support",
        "escalation": entry,
    }), 201


# --- OUTBOUND CALLBACKS ---
@app.route("/api/callbacks", methods=["POST"])
def schedule_callback():
    data = request.get_json() or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    customer_name = data.get("customer_name", "Unknown")
    phone = data.get("phone", "")
    reason = data.get("reason", "Follow-up call")
    scheduled_for = data.get("scheduled_for", "Next business day")

    if not phone:
        return jsonify({"error": "phone is required to schedule a callback."}), 400

    with get_db() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM outbound_calls").fetchone()[0]
        call_id = f"OUT-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO outbound_calls (call_id, customer_name, phone, reason, scheduled_for, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'queued', ?)
            """,
            (call_id, customer_name, phone, reason, scheduled_for, created_at),
        )
        log_event(conn, "CALLBACK_SCHEDULED", call_id, f"{customer_name} ({phone}) - {reason}")
        conn.commit()

    callback = {
        "call_id": call_id,
        "customer_name": customer_name,
        "phone": phone,
        "reason": reason,
        "scheduled_for": scheduled_for,
        "status": "queued",
        "created_at": created_at,
    }
    return jsonify({"message": "Callback scheduled", "callback": callback}), 201


# --- DEBUG / INSPECTOR ---
@app.route("/api/debug", methods=["GET"])
def debug_state():
    """Inspect all 8 SQLite tables."""
    with get_db() as conn:
        return jsonify({
            "customers": [dict(r) for r in conn.execute("SELECT * FROM customers ORDER BY customer_id ASC").fetchall()],
            "orders": [dict(r) for r in conn.execute("SELECT * FROM orders ORDER BY order_id ASC").fetchall()],
            "payments": [dict(r) for r in conn.execute("SELECT * FROM payments ORDER BY payment_id ASC").fetchall()],
            "refunds": [dict(r) for r in conn.execute("SELECT * FROM refunds ORDER BY id DESC").fetchall()],
            "tickets": [dict(r) for r in conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()],
            "escalations": [dict(r) for r in conn.execute("SELECT * FROM escalations ORDER BY id DESC").fetchall()],
            "outbound_calls": [dict(r) for r in conn.execute("SELECT * FROM outbound_calls ORDER BY id DESC").fetchall()],
            "call_events": [dict(r) for r in conn.execute("SELECT * FROM call_events ORDER BY id DESC LIMIT 50").fetchall()],
        })


@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/api/dg-key")
def dg_key():
    return jsonify({"key": os.getenv("DEEPGRAM_API_KEY", "")})


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=True)
