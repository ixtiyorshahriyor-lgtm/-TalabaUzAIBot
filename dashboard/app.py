"""
TalabaAI Web Dashboard
Run:  python dashboard/app.py
Access: http://localhost:8080/admin?token=YOUR_TOKEN
"""
import asyncio
import logging
import sys
import os

# Make sure project root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from config import DASHBOARD_TOKEN, DASHBOARD_HOST, DASHBOARD_PORT
from database.db import db
from database import queries as q

logger = logging.getLogger("dashboard")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    logger.info("Dashboard DB connected.")
    yield
    await db.close()


app = FastAPI(title="TalabaAI Dashboard", lifespan=lifespan)


# ── Auth guard ─────────────────────────────────────────────────────────────────

def check_token(token: str):
    if token != DASHBOARD_TOKEN:
        raise HTTPException(status_code=403, detail="Invalid token")


# ── Serve HTML ─────────────────────────────────────────────────────────────────

@app.get("/admin", response_class=HTMLResponse)
async def serve_dashboard(token: str = Query(...)):
    check_token(token)
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    with open(html_path, encoding="utf-8") as f:
        html = f.read()
    # Inject token so JS knows it
    html = html.replace("__DASHBOARD_TOKEN__", token)
    return HTMLResponse(html)


# ── API: Stats ─────────────────────────────────────────────────────────────────

@app.get("/api/stats")
async def get_stats(token: str = Query(...)):
    check_token(token)
    from database.db import db as _db
    total_users  = await q.count_users()
    total_row    = await _db.fetchone("SELECT COUNT(*) as c FROM orders")
    total_orders = total_row["c"] if total_row else 0
    revenue      = await q.get_revenue()

    status_counts = {}
    for st in ("new", "waiting_payment", "payment_review", "in_progress", "completed", "cancelled"):
        status_counts[st] = await q.count_orders_by_status(st)

    return {
        "total_users": total_users,
        "total_orders": total_orders,
        "revenue": revenue,
        "statuses": status_counts,
    }


# ── API: Services ──────────────────────────────────────────────────────────────

@app.get("/api/services")
async def get_services(token: str = Query(...)):
    check_token(token)
    rows = await q.get_all_services()
    return [dict(r) for r in rows]


class ServiceUpdate(BaseModel):
    price: int | None = None
    is_active: int | None = None  # 0 or 1


@app.patch("/api/services/{service_key}")
async def update_service(service_key: str, body: ServiceUpdate, token: str = Query(...)):
    check_token(token)
    svc = await q.get_service(service_key)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")

    if body.price is not None:
        if body.price < 0:
            raise HTTPException(status_code=400, detail="Price cannot be negative")
        await q.update_service_price(service_key, body.price)

    if body.is_active is not None:
        await q.toggle_service(service_key, body.is_active)

    updated = await q.get_service(service_key)
    return dict(updated)


# ── API: Orders ────────────────────────────────────────────────────────────────

@app.get("/api/orders")
async def get_orders(
    token: str = Query(...),
    status: str = Query(default="all"),
    limit: int = Query(default=50),
    offset: int = Query(default=0),
):
    check_token(token)
    from database.db import db as _db
    if status == "all":
        rows = await _db.fetchall(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
    else:
        rows = await _db.fetchall(
            "SELECT * FROM orders WHERE status=? ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (status, limit, offset),
        )
    return [dict(r) for r in rows]


@app.get("/api/orders/{order_id}")
async def get_order_detail(order_id: int, token: str = Query(...)):
    check_token(token)
    order = await q.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    msgs  = await q.get_order_messages(order_id)
    files = await q.get_order_files(order_id)
    return {
        "order":    dict(order),
        "messages": [dict(m) for m in msgs],
        "files":    [dict(f) for f in files],
    }


class OrderStatusUpdate(BaseModel):
    status: str


@app.patch("/api/orders/{order_id}/status")
async def update_order_status(order_id: int, body: OrderStatusUpdate, token: str = Query(...)):
    check_token(token)
    valid = ("new", "waiting_payment", "payment_review", "in_progress", "completed", "cancelled")
    if body.status not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid status. Valid: {valid}")
    order = await q.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    await q.update_order_status(order_id, body.status)
    return {"ok": True, "order_id": order_id, "status": body.status}


# ── API: Users ─────────────────────────────────────────────────────────────────

@app.get("/api/users")
async def get_users(token: str = Query(...), limit: int = 100, offset: int = 0):
    check_token(token)
    from database.db import db as _db
    rows = await _db.fetchall(
        "SELECT * FROM users ORDER BY registered_at DESC LIMIT ? OFFSET ?",
        (limit, offset),
    )
    return [dict(r) for r in rows]


# ── Run ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    uvicorn.run("dashboard.app:app", host=DASHBOARD_HOST, port=DASHBOARD_PORT, reload=False)
