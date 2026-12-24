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

SEED_ORDERS = [
    ("ORD-101", "Aiman", "Wireless Earbuds Pro", "Out for delivery", "Today before 6:00 PM"),
    ("ORD-102", "Siti", "Mechanical Keyboard", "Processing at warehouse", "In 2-3 business days"),
    ("ORD-103", "Danial", "USB-C Hub", "Delivered", "Delivered yesterday"),
    ("ORD-110", "Farah", "Gaming Mouse", "Packed", "Tomorrow"),
]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_id(value: str) -> str:
    return value.upper().replace(" ", "").replace("-", "")


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                normalized_id TEXT UNIQUE NOT NULL,
                customer TEXT NOT NULL,
                item TEXT NOT NULL,
                status TEXT NOT NULL,
                eta TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL,
                issue TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS escalations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                escalation_id TEXT UNIQUE NOT NULL,
                reason TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if count == 0:
            for order_id, customer, item, status, eta in SEED_ORDERS:
                norm = normalize_id(order_id)
                conn.execute(
                    """
                    INSERT INTO orders (order_id, normalized_id, customer, item, status, eta)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, norm, customer, item, status, eta),
                )
        conn.commit()


# Ensure tables exist when imported by Gunicorn as well as direct runs
init_db()


@app.route("/api/orders", methods=["GET"])
def list_orders():
    with get_db() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT order_id, normalized_id, customer, item, status, eta
                FROM orders
                ORDER BY order_id ASC
                """
            ).fetchall()
        ]
    return jsonify({"orders": rows})


@app.route("/api/orders/<order_id>", methods=["GET"])
def get_order(order_id):
    cleaned = normalize_id(order_id)
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT order_id, customer, item, status, eta
            FROM orders
            WHERE normalized_id = ?
            """,
            (cleaned,),
        ).fetchone()

    if not row:
        return jsonify({"error": f"Order {order_id} not found."}), 404
    return jsonify(dict(row))


@app.route("/api/tickets", methods=["POST"])
def create_ticket():
    data = request.get_json() or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    customer_name = data.get("customer_name", "Unknown")
    issue = data.get("issue", "")
    summary = data.get("summary", "")

    with get_db() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM tickets").fetchone()[0]
        ticket_id = f"TKT-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO tickets (ticket_id, customer_name, issue, summary, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (ticket_id, customer_name, issue, summary, created_at),
        )
        conn.commit()

    ticket = {
        "ticket_id": ticket_id,
        "customer_name": customer_name,
        "issue": issue,
        "summary": summary,
        "created_at": created_at,
    }
    return jsonify({"message": "Ticket created", "ticket": ticket}), 201


@app.route("/api/escalate", methods=["POST"])
def escalate():
    data = request.get_json() or {}
    created_at = datetime.now().isoformat(timespec="seconds")
    reason = data.get("reason", "Customer requested human agent")
    summary = data.get("summary", "")

    with get_db() as conn:
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM escalations").fetchone()[0]
        escalation_id = f"ESC-{next_num:03d}"
        conn.execute(
            """
            INSERT INTO escalations (escalation_id, reason, summary, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (escalation_id, reason, summary, created_at),
        )
        conn.commit()

    entry = {
        "escalation_id": escalation_id,
        "reason": reason,
        "summary": summary,
        "created_at": created_at,
    }
    return jsonify({
        "message": "Warm transfer initiated to human support",
        "escalation": entry,
    }), 201


@app.route("/api/debug", methods=["GET"])
def debug_state():
    """Quick way to inspect orders, tickets, and escalations stored in SQLite."""
    with get_db() as conn:
        orders = [
            dict(r)
            for r in conn.execute(
                """
                SELECT order_id, normalized_id, customer, item, status, eta
                FROM orders
                ORDER BY order_id ASC
                """
            ).fetchall()
        ]
        tickets = [
            dict(r)
            for r in conn.execute(
                "SELECT ticket_id, customer_name, issue, summary, created_at FROM tickets ORDER BY id DESC"
            ).fetchall()
        ]
        escalations = [
            dict(r)
            for r in conn.execute(
                "SELECT escalation_id, reason, summary, created_at FROM escalations ORDER BY id DESC"
            ).fetchall()
        ]
    return jsonify({
        "orders": orders,
        "tickets": tickets,
        "escalations": escalations,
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
