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
DEBUG_API_KEY = os.getenv("DEBUG_API_KEY", "").strip()
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "").strip()

app = Flask(__name__, static_folder=str(BASE_DIR), static_url_path="")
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

# Option A: Standalone overdue invoices (order_id=None) so they don't conflict with paid orders
SEED_INVOICES = [
    ("INV-201", "CUST-001", None, 89.00, "MYR", "2026-12-15", "overdue"),
    ("INV-202", "CUST-002", "ORD-102", 389.00, "MYR", "2026-12-30", "paid"),
    ("INV-203", "CUST-003", "ORD-103", 129.00, "MYR", "2026-12-20", "paid"),
    ("INV-204", "CUST-004", None, 55.00, "MYR", "2026-12-21", "overdue"),
]

VALID_TICKET_STATUSES = {"open", "in_progress", "resolved", "closed"}
VALID_PRIORITIES = {"low", "normal", "medium", "high"}
VALID_TASK_TYPES = {"callback", "overdue_bill", "cancellation_notice"}
VALID_OUTCOMES = {
    "pending",
    "promise_to_pay",
    "paid",
    "acknowledged",
    "disputed",
    "no_answer",
    "voicemail",
    "opt_out",
}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def normalize_id(value: str) -> str:
    return (value or "").upper().replace(" ", "").replace("-", "")


def get_call_id() -> str | None:
    data = request.get_json(silent=True) or {}
    return (
        request.headers.get("X-Call-Id")
        or request.args.get("call_id")
        or data.get("call_id")
        or None
    )


def log_event(conn, event_type: str, reference_id: str | None, details: str, call_id: str | None = None):
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO call_events (call_id, event_type, reference_id, details, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (call_id, event_type, reference_id, details, now),
    )


def ensure_migrations(conn):
    ev_cols = {r["name"] for r in conn.execute("PRAGMA table_info(call_events)").fetchall()}
    if "call_id" not in ev_cols:
        conn.execute("ALTER TABLE call_events ADD COLUMN call_id TEXT")

    out_cols = {r["name"] for r in conn.execute("PRAGMA table_info(outbound_calls)").fetchall()}
    migrations = {
        "task_type": "TEXT NOT NULL DEFAULT 'callback'",
        "reference_id": "TEXT",
        "attempt_count": "INTEGER NOT NULL DEFAULT 0",
        "max_attempts": "INTEGER NOT NULL DEFAULT 3",
        "outcome": "TEXT",
        "last_attempt_at": "TEXT",
    }
    for col, ddl in migrations.items():
        if col not in out_cols:
            conn.execute(f"ALTER TABLE outbound_calls ADD COLUMN {col} {ddl}")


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
            CREATE TABLE IF NOT EXISTS invoices (
                invoice_id TEXT PRIMARY KEY,
                customer_id TEXT,
                order_id TEXT,
                amount_due REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'MYR',
                due_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'overdue',
                FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
                FOREIGN KEY (order_id) REFERENCES orders (order_id)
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
                created_at TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (order_id)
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
                task_type TEXT NOT NULL DEFAULT 'callback',
                reference_id TEXT,
                reason TEXT NOT NULL,
                scheduled_for TEXT,
                status TEXT NOT NULL DEFAULT 'queued',
                attempt_count INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 3,
                outcome TEXT,
                last_attempt_at TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS call_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                call_id TEXT,
                event_type TEXT NOT NULL,
                reference_id TEXT,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)
        ensure_migrations(conn)

        if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO customers (customer_id, name, phone, email, tier) VALUES (?, ?, ?, ?, ?)",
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

        if conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0] == 0:
            conn.executemany(
                """
                INSERT INTO invoices (invoice_id, customer_id, order_id, amount_due, currency, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_INVOICES,
            )

        conn.commit()


init_db()


# --- FRONTEND & CONFIG ---
@app.route("/", methods=["GET"])
def serve_index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/api/dg-key", methods=["GET"])
def get_dg_key():
    return jsonify({"key": DEEPGRAM_API_KEY})


@app.route("/api/debug", methods=["GET"])
def debug_db():
    if DEBUG_API_KEY:
        provided = (request.headers.get("X-Debug-Key") or request.args.get("key") or "").strip()
        if provided != DEBUG_API_KEY:
            return jsonify({"error": "Unauthorized"}), 401

    with get_db() as conn:
        return jsonify({
            "customers": [dict(r) for r in conn.execute("SELECT * FROM customers ORDER BY customer_id").fetchall()],
            "orders": [dict(r) for r in conn.execute("SELECT * FROM orders ORDER BY order_id").fetchall()],
            "payments": [dict(r) for r in conn.execute("SELECT * FROM payments ORDER BY payment_id").fetchall()],
            "invoices": [dict(r) for r in conn.execute("SELECT * FROM invoices ORDER BY invoice_id").fetchall()],
            "refunds": [dict(r) for r in conn.execute("SELECT * FROM refunds ORDER BY id DESC").fetchall()],
            "tickets": [dict(r) for r in conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()],
            "escalations": [dict(r) for r in conn.execute("SELECT * FROM escalations ORDER BY id DESC").fetchall()],
            "outbound_calls": [dict(r) for r in conn.execute("SELECT * FROM outbound_calls ORDER BY id DESC").fetchall()],
            "call_events": [dict(r) for r in conn.execute("SELECT * FROM call_events ORDER BY id DESC LIMIT 100").fetchall()],
        })


# --- CUSTOMERS ---
@app.route("/api/customers", methods=["GET"])
def list_customers():
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM customers ORDER BY customer_id ASC").fetchall()]
    return jsonify({"customers": rows})


@app.route("/api/customers/<query>", methods=["GET"])
def get_customer(query):
    q = query.strip()
    call_id = get_call_id()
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
            log_event(conn, "CUSTOMER_LOOKUP_FAILED", q, f"Not found: {query}", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Customer '{query}' not found."}), 404
        log_event(conn, "CUSTOMER_LOOKUP", row["customer_id"], f"Looked up customer {row['name']}", call_id=call_id)
        conn.commit()
    return jsonify(dict(row))


# --- INVOICES ---
@app.route("/api/invoices", methods=["GET"])
def list_invoices():
    status_filter = (request.args.get("status") or "").strip().lower()
    with get_db() as conn:
        if status_filter:
            rows = conn.execute(
                "SELECT * FROM invoices WHERE LOWER(status) = ? ORDER BY due_date ASC",
                (status_filter,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM invoices ORDER BY due_date ASC").fetchall()
    return jsonify({"invoices": [dict(r) for r in rows]})


@app.route("/api/invoices/<invoice_id>", methods=["GET"])
def get_invoice(invoice_id):
    inv_id = invoice_id.strip().upper()
    call_id = get_call_id()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE UPPER(invoice_id) = ?", (inv_id,)).fetchone()
        if not row:
            log_event(conn, "INVOICE_LOOKUP_FAILED", inv_id, "Invoice not found", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Invoice '{invoice_id}' not found."}), 404
        log_event(conn, "INVOICE_LOOKUP", row["invoice_id"], f"{row['status']} ({row['amount_due']:.2f})", call_id=call_id)
        conn.commit()
    return jsonify(dict(row))


# --- ORDERS ---
@app.route("/api/orders", methods=["GET"])
def list_orders():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY order_id ASC").fetchall()
        orders = [attach_payment_and_refunds(conn, r) for r in rows]
    return jsonify({"orders": orders})


@app.route("/api/orders/<order_id>", methods=["GET"])
def get_order(order_id):
    cleaned = normalize_id(order_id)
    call_id = get_call_id()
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
            log_event(conn, "ORDER_LOOKUP_FAILED", order_id, "Order not found", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Order {order_id} not found."}), 404

        order_payload = attach_payment_and_refunds(conn, row)
        log_event(conn, "ORDER_LOOKUP", row["order_id"], f"Status: {row['status']}", call_id=call_id)
        conn.commit()
    return jsonify(order_payload)


@app.route("/api/orders/<order_id>/cancel", methods=["POST"])
def cancel_order(order_id):
    cleaned = normalize_id(order_id)
    data = request.get_json(silent=True) or {}
    expected_customer_id = (data.get("customer_id") or "").strip().upper()
    call_id = get_call_id()

    with get_db() as conn:
        row = conn.execute("SELECT * FROM orders WHERE normalized_id = ?", (cleaned,)).fetchone()
        if not row:
            log_event(conn, "ORDER_CANCEL_FAILED", order_id, "Order not found", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Order {order_id} not found."}), 404

        if expected_customer_id and (row["customer_id"] or "").upper() != expected_customer_id:
            log_event(conn, "ORDER_CANCEL_DENIED", row["order_id"], f"Ownership mismatch for {expected_customer_id}", call_id=call_id)
            conn.commit()
            return jsonify({"error": "Order does not belong to the specified customer."}), 403

        if row["status"] == "Cancelled":
            updated = conn.execute("SELECT * FROM orders WHERE order_id = ?", (row["order_id"],)).fetchone()
            return jsonify({"message": "Order is already cancelled.", "order": attach_payment_and_refunds(conn, updated)}), 200

        if not row["can_cancel"]:
            log_event(conn, "ORDER_CANCEL_BLOCKED", row["order_id"], f"Blocked because status is '{row['status']}'", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Order {row['order_id']} cannot be cancelled because status is '{row['status']}'.", "eligible": False}), 400

        conn.execute(
            "UPDATE orders SET status = 'Cancelled', eta = 'N/A', can_cancel = 0 WHERE order_id = ?",
            (row["order_id"],),
        )
        log_event(conn, "ORDER_CANCELLED", row["order_id"], f"Cancelled {row['item']} (RM {row['amount']:.2f})", call_id=call_id)
        updated = conn.execute("SELECT * FROM orders WHERE order_id = ?", (row["order_id"],)).fetchone()
        order_payload = attach_payment_and_refunds(conn, updated)
        conn.commit()

    return jsonify({"message": f"Order {row['order_id']} cancelled.", "order": order_payload}), 200


# --- PAYMENTS & REFUNDS ---
@app.route("/api/payments/order/<order_id>", methods=["GET"])
def get_payment_by_order(order_id):
    cleaned = normalize_id(order_id)
    call_id = get_call_id()
    with get_db() as conn:
        order = conn.execute("SELECT order_id FROM orders WHERE normalized_id = ?", (cleaned,)).fetchone()
        if not order:
            log_event(conn, "PAYMENT_LOOKUP_FAILED", order_id, "Order not found", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Order {order_id} not found."}), 404

        payment = conn.execute("SELECT * FROM payments WHERE order_id = ?", (order["order_id"],)).fetchone()
        if not payment:
            return jsonify({"error": f"No payment found for {order['order_id']}."}), 404

        log_event(conn, "PAYMENT_LOOKUP", payment["payment_id"], f"Order {order['order_id']} ({payment['status']})", call_id=call_id)
        conn.commit()
    return jsonify(dict(payment))


@app.route("/api/refunds", methods=["POST"])
def create_refund():
    data = request.get_json(silent=True) or {}
    order_id_raw = data.get("order_id", "")
    reason = data.get("reason", "Customer requested refund")
    cleaned = normalize_id(order_id_raw)
    created_at = datetime.now().isoformat(timespec="seconds")
    call_id = get_call_id()

    with get_db() as conn:
        order = conn.execute("SELECT * FROM orders WHERE normalized_id = ?", (cleaned,)).fetchone()
        if not order:
            log_event(conn, "REFUND_FAILED", order_id_raw, "Order not found", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Order {order_id_raw} not found."}), 404

        payment = conn.execute("SELECT * FROM payments WHERE order_id = ?", (order["order_id"],)).fetchone()
        if not payment:
            return jsonify({"error": f"No payment record for {order['order_id']}."}), 404

        already_refunded = conn.execute(
            "SELECT COALESCE(SUM(amount), 0.0) FROM refunds WHERE payment_id = ? AND status != 'rejected'",
            (payment["payment_id"],),
        ).fetchone()[0]

        remaining = round(float(payment["amount"]) - float(already_refunded), 2)
        if remaining <= 0 or payment["status"] == "refunded":
            log_event(conn, "REFUND_REJECTED", payment["payment_id"], "Already fully refunded", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Payment {payment['payment_id']} is already fully refunded."}), 400

        try:
            amount = float(data.get("amount") if data.get("amount") is not None else remaining)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid refund amount."}), 400

        if amount <= 0 or amount > remaining:
            log_event(conn, "REFUND_INVALID", order["order_id"], f"Requested {amount}, remaining {remaining}", call_id=call_id)
            conn.commit()
            return jsonify({"error": f"Invalid refund amount. Remaining refundable balance is {remaining:.2f}."}), 400

        status = "approved" if order["status"] == "Cancelled" else "pending_review"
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
            new_total_refunded = float(already_refunded) + amount
            new_pay_status = "refunded" if new_total_refunded >= float(payment["amount"]) - 1e-6 else "partially_refunded"
            conn.execute("UPDATE payments SET status = ? WHERE payment_id = ?", (new_pay_status, payment["payment_id"]))

        log_event(conn, "REFUND_CREATED", refund_id, f"{order['order_id']} - {payment['currency']} {amount:.2f} ({status})", call_id=call_id)
        updated_order = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order["order_id"],)).fetchone()
        order_payload = attach_payment_and_refunds(conn, updated_order)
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
        "order": order_payload,
    }), 201


# --- TICKETS ---
@app.route("/api/tickets", methods=["GET"])
def list_tickets():
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()]
    return jsonify({"tickets": rows})


@app.route("/api/tickets", methods=["POST"])
def create_ticket():
    data = request.get_json(silent=True) or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    customer_name = (data.get("customer_name") or "Unknown").strip()
    raw_order_id = (data.get("order_id") or "").strip()
    priority = (data.get("priority") or "normal").lower()
    if priority == "medium":
        priority = "normal"
    issue = (data.get("issue") or "").strip()
    summary = (data.get("summary") or issue).strip()
    call_id = get_call_id()

    if priority not in VALID_PRIORITIES:
        return jsonify({"error": "priority must be low, normal, or high."}), 400

    resolved_order_id = None
    with get_db() as conn:
        if raw_order_id:
            order_row = conn.execute("SELECT order_id FROM orders WHERE normalized_id = ?", (normalize_id(raw_order_id),)).fetchone()
            if not order_row:
                return jsonify({"error": f"Order '{raw_order_id}' not found."}), 404
            resolved_order_id = order_row["order_id"]

        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM tickets").fetchone()[0]
        ticket_id = f"TKT-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO tickets (ticket_id, customer_name, order_id, priority, status, issue, summary, created_at)
            VALUES (?, ?, ?, ?, 'open', ?, ?, ?)
            """,
            (ticket_id, customer_name, resolved_order_id, priority, issue, summary, created_at),
        )
        log_event(conn, "TICKET_CREATED", ticket_id, f"{customer_name} - {issue}", call_id=call_id)
        conn.commit()

    return jsonify({
        "message": "Ticket created",
        "ticket": {
            "ticket_id": ticket_id,
            "customer_name": customer_name,
            "order_id": resolved_order_id,
            "priority": priority,
            "status": "open",
            "issue": issue,
            "summary": summary,
            "created_at": created_at,
        },
    }), 201


@app.route("/api/tickets/<ticket_id>", methods=["PATCH"])
def update_ticket(ticket_id):
    data = request.get_json(silent=True) or {}
    call_id = get_call_id()
    tid = ticket_id.strip().upper()

    with get_db() as conn:
        existing = conn.execute("SELECT * FROM tickets WHERE UPPER(ticket_id) = ?", (tid,)).fetchone()
        if not existing:
            return jsonify({"error": f"Ticket '{ticket_id}' not found."}), 404

        new_status = (data.get("status") or existing["status"]).lower()
        new_priority = (data.get("priority") or existing["priority"]).lower()
        if new_priority == "medium":
            new_priority = "normal"
        if new_status not in VALID_TICKET_STATUSES:
            return jsonify({"error": "Invalid ticket status."}), 400
        if new_priority not in VALID_PRIORITIES:
            return jsonify({"error": "Invalid priority."}), 400

        conn.execute("UPDATE tickets SET status = ?, priority = ? WHERE ticket_id = ?", (new_status, new_priority, existing["ticket_id"]))
        log_event(conn, "TICKET_UPDATED", existing["ticket_id"], f"status={new_status}, priority={new_priority}", call_id=call_id)
        updated = conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (existing["ticket_id"],)).fetchone()
        conn.commit()

    return jsonify({"message": "Ticket updated", "ticket": dict(updated)})


# --- ESCALATIONS ---
@app.route("/api/escalate", methods=["POST"])
def escalate():
    data = request.get_json(silent=True) or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    ticket_id = (data.get("ticket_id") or "").strip().upper() or None
    reason = data.get("reason", "Customer requested human agent")
    summary = data.get("summary", "")
    call_id = get_call_id()

    with get_db() as conn:
        if ticket_id:
            tkt = conn.execute("SELECT ticket_id FROM tickets WHERE UPPER(ticket_id) = ?", (ticket_id,)).fetchone()
            if not tkt:
                return jsonify({"error": f"Ticket '{ticket_id}' not found."}), 404
            ticket_id = tkt["ticket_id"]

        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM escalations").fetchone()[0]
        escalation_id = f"ESC-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO escalations (escalation_id, ticket_id, reason, summary, status, created_at)
            VALUES (?, ?, ?, ?, 'queued', ?)
            """,
            (escalation_id, ticket_id, reason, summary, created_at),
        )
        log_event(conn, "ESCALATED", escalation_id, reason, call_id=call_id)
        conn.commit()

    return jsonify({
        "message": "Warm transfer initiated to human support",
        "escalation": {
            "escalation_id": escalation_id,
            "ticket_id": ticket_id,
            "reason": reason,
            "summary": summary,
            "status": "queued",
            "created_at": created_at,
        },
    }), 201


# --- OUTBOUND CALLS & TASKS ---
@app.route("/api/callbacks", methods=["GET"])
def list_callbacks():
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM outbound_calls ORDER BY id DESC").fetchall()]
    return jsonify({"outbound_calls": rows})


@app.route("/api/callbacks", methods=["POST"])
def schedule_callback():
    data = request.get_json(silent=True) or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    customer_name = (data.get("customer_name") or "Unknown").strip()
    phone = (data.get("phone") or "").strip()
    task_type = (data.get("task_type") or "callback").strip().lower()
    reference_id = (data.get("reference_id") or "").strip().upper() or None
    reason = (data.get("reason") or "Follow-up call").strip()
    scheduled_for = (data.get("scheduled_for") or "Next business day").strip()
    max_attempts = int(data.get("max_attempts") or 3)
    call_id = get_call_id()

    if not phone:
        return jsonify({"error": "phone is required to schedule an outbound call."}), 400
    if task_type not in VALID_TASK_TYPES:
        return jsonify({"error": f"task_type must be one of {sorted(VALID_TASK_TYPES)}."}), 400

    with get_db() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM outbound_calls").fetchone()[0]
        out_id = f"OUT-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO outbound_calls (
                call_id, customer_name, phone, task_type, reference_id, reason,
                scheduled_for, status, attempt_count, max_attempts, outcome, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'queued', 0, ?, 'pending', ?)
            """,
            (out_id, customer_name, phone, task_type, reference_id, reason, scheduled_for, max_attempts, created_at),
        )
        log_event(conn, "OUTBOUND_QUEUED", out_id, f"[{task_type}] {customer_name} ({phone}) - {reason}", call_id=call_id)
        conn.commit()

    return jsonify({
        "message": "Outbound task queued",
        "callback": {
            "call_id": out_id,
            "customer_name": customer_name,
            "phone": phone,
            "task_type": task_type,
            "reference_id": reference_id,
            "reason": reason,
            "scheduled_for": scheduled_for,
            "status": "queued",
            "attempt_count": 0,
            "max_attempts": max_attempts,
            "outcome": "pending",
            "created_at": created_at,
        },
    }), 201


@app.route("/api/callbacks/<call_id>/dial", methods=["POST"])
def dial_outbound_call(call_id):
    data = request.get_json(silent=True) or {}
    dry_run = bool(data.get("dry_run", True))
    out_id = call_id.strip().upper()
    now = datetime.now().isoformat(timespec="seconds")
    req_call_id = get_call_id()

    with get_db() as conn:
        job = conn.execute("SELECT * FROM outbound_calls WHERE UPPER(call_id) = ?", (out_id,)).fetchone()
        if not job:
            return jsonify({"error": f"Outbound job '{call_id}' not found."}), 404
        if job["outcome"] == "opt_out" or job["status"] == "do_not_call":
            return jsonify({"error": "Customer opted out of outbound calls."}), 409
        if job["attempt_count"] >= job["max_attempts"]:
            return jsonify({"error": "Max call attempts reached."}), 429

        next_attempt = job["attempt_count"] + 1
        if dry_run:
            conn.execute(
                """
                UPDATE outbound_calls
                SET status = 'simulated_completed', attempt_count = ?, last_attempt_at = ?
                WHERE call_id = ?
                """,
                (next_attempt, now, job["call_id"]),
            )
            log_event(
                conn,
                "OUTBOUND_DIAL_SIMULATED",
                job["call_id"],
                f"[{job['task_type']}] To {job['phone']} (attempt {next_attempt})",
                call_id=req_call_id,
            )
            updated = conn.execute("SELECT * FROM outbound_calls WHERE call_id = ?", (job["call_id"],)).fetchone()
            conn.commit()
            return jsonify({"message": "Simulated outbound call", "callback": dict(updated)})

        twilio_sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
        twilio_token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
        twilio_from = os.getenv("TWILIO_FROM_NUMBER", "").strip()
        webhook_url = os.getenv("OUTBOUND_TWIML_URL", "").strip()
        if not (twilio_sid and twilio_token and twilio_from and webhook_url):
            return jsonify({"error": "Live telephony env vars not configured; use dry_run=true for simulation."}), 501

        return jsonify({"error": "Twilio SDK client hook ready—add client.calls.create() to enable live dialing."}), 501


@app.route("/api/callbacks/<call_id>", methods=["PATCH"])
def update_callback_outcome(call_id):
    data = request.get_json(silent=True) or {}
    out_id = call_id.strip().upper()
    outcome = (data.get("outcome") or "").strip().lower()
    req_call_id = get_call_id()

    if outcome not in VALID_OUTCOMES:
        return jsonify({"error": f"outcome must be one of {sorted(VALID_OUTCOMES)}."}), 400

    with get_db() as conn:
        job = conn.execute("SELECT * FROM outbound_calls WHERE UPPER(call_id) = ?", (out_id,)).fetchone()
        if not job:
            return jsonify({"error": f"Outbound job '{call_id}' not found."}), 404

        new_status = (
            "do_not_call"
            if outcome == "opt_out"
            else ("completed" if outcome in {"paid", "promise_to_pay", "acknowledged"} else "queued")
        )
        conn.execute(
            "UPDATE outbound_calls SET outcome = ?, status = ? WHERE call_id = ?",
            (outcome, new_status, job["call_id"]),
        )
        log_event(
            conn,
            "OUTBOUND_OUTCOME",
            job["call_id"],
            f"outcome={outcome}, status={new_status}",
            call_id=req_call_id,
        )
        updated = conn.execute("SELECT * FROM outbound_calls WHERE call_id = ?", (job["call_id"],)).fetchone()
        conn.commit()

    return jsonify({"message": "Outbound outcome updated", "callback": dict(updated)})


@app.route("/api/callbacks/<call_id>", methods=["DELETE"])
def delete_callback(call_id):
    out_id = call_id.strip().upper()
    req_call_id = get_call_id()

    with get_db() as conn:
        cur = conn.execute("DELETE FROM outbound_calls WHERE UPPER(call_id) = ?", (out_id,))
        conn.execute("DELETE FROM call_events WHERE UPPER(reference_id) = ?", (out_id,))
        if cur.rowcount == 0:
            return jsonify({"error": f"Outbound job '{call_id}' not found."}), 404
        log_event(conn, "OUTBOUND_DELETED", out_id, f"Deleted outbound job {out_id}", call_id=req_call_id)
        conn.commit()

    return jsonify({"message": f"Deleted {out_id}", "deleted": out_id}), 200


@app.route("/api/callbacks/<call_id>/delete", methods=["POST"])
def delete_callback_post_fallback(call_id):
    return delete_callback(call_id)


@app.route("/api/callbacks", methods=["DELETE"])
def clear_callbacks():
    req_call_id = get_call_id()
    with get_db() as conn:
        conn.execute("DELETE FROM outbound_calls")
        log_event(conn, "OUTBOUND_CLEARED", None, "Cleared all outbound calls", call_id=req_call_id)
        conn.commit()
    return jsonify({"message": "All outbound calls cleared."}), 200


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "1").strip() in {"1", "true", "True"}
    app.run(host=host, port=port, debug=debug)
