import os

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8001")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:8002")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:8003")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

app = FastAPI(title="ShopFlow Frontend & API Gateway", version=APP_VERSION)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ShopFlow Microservices Store</title>
  <style>
    :root { --bg:#0f172a; --card:#1e293b; --accent:#38bdf8; --ok:#22c55e; --err:#ef4444; --text:#f8fafc; --muted:#94a3b8; }
    * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); padding: 24px; }
    header { display: flex; justify-content: space-between; align-items: center; max-width: 1120px; margin: 0 auto 24px; border-bottom: 1px solid #334155; padding-bottom: 16px; }
    h1 { margin: 0; font-size: 1.6rem; color: var(--accent); }
    .badge { background: #0ea5e9; color: #0f172a; font-weight: 700; padding: 6px 12px; border-radius: 999px; font-size: 0.85rem; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: 20px; max-width: 1120px; margin: 0 auto; }
    .card { background: var(--card); border: 1px solid #334155; border-radius: 12px; padding: 18px; }
    h2 { margin-top: 0; font-size: 1.15rem; color: #e2e8f0; }
    table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
    th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid #334155; }
    th { color: var(--muted); font-weight: 600; }
    label { display: block; margin-top: 10px; font-size: 0.85rem; color: var(--muted); }
    input, select, button { width: 100%; margin-top: 4px; padding: 10px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: var(--text); font-size: 0.95rem; }
    button { background: var(--accent); color: #0f172a; font-weight: 700; border: none; cursor: pointer; margin-top: 14px; }
    button:hover { opacity: 0.92; }
    .msg { margin-top: 12px; padding: 10px; border-radius: 8px; font-size: 0.9rem; display: none; }
    .msg.ok { display: block; background: rgba(34,197,94,0.18); border: 1px solid var(--ok); color: #86efac; }
    .msg.err { display: block; background: rgba(239,68,68,0.18); border: 1px solid var(--err); color: #fca5a5; }
    .status-pill { padding: 2px 8px; border-radius: 999px; font-size: 0.78rem; background: rgba(56,189,248,0.2); color: var(--accent); }
    .full { max-width: 1120px; margin: 20px auto 0; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>ShopFlow Microservices Platform</h1>
      <div style="color: var(--muted); font-size: 0.9rem;">CSC336 DevOps Lab — User, Product &amp; Order Services + PostgreSQL</div>
    </div>
    <span class="badge" id="app-version">v__APP_VERSION__</span>
  </header>

  <div class="grid">
    <section class="card">
      <h2>Product Catalog</h2>
      <table id="products-table">
        <thead><tr><th>ID</th><th>Product</th><th>Price</th><th>Stock</th></tr></thead>
        <tbody id="products-body"><tr><td colspan="4">Loading products...</td></tr></tbody>
      </table>
    </section>

    <section class="card">
      <h2>Place New Order</h2>
      <form id="order-form" novalidate>
        <label for="user-select">Customer</label>
        <select id="user-select" name="user_id"></select>

        <label for="product-select">Product</label>
        <select id="product-select" name="product_id"></select>

        <label for="quantity-input">Quantity (1–50)</label>
        <input id="quantity-input" name="quantity" type="number" value="1" />

        <button id="submit-order-btn" type="submit">Create Order</button>
      </form>
      <div id="order-message" class="msg" role="alert"></div>
    </section>
  </div>

  <section class="card full">
    <h2>Recent Orders &amp; Status</h2>
    <table id="orders-table">
      <thead><tr><th>Order #</th><th>Customer</th><th>Product</th><th>Qty</th><th>Total</th><th>Status</th></tr></thead>
      <tbody id="orders-body"><tr><td colspan="6">Loading orders...</td></tr></tbody>
    </table>
  </section>

  <script>
    async function loadAll() {
      const [uRes, pRes, oRes] = await Promise.all([
        fetch('/api/users'),
        fetch('/api/products'),
        fetch('/api/orders'),
      ]);
      const users = uRes.ok ? await uRes.json() : [];
      const products = pRes.ok ? await pRes.json() : [];
      const orders = oRes.ok ? await oRes.json() : [];

      const uSel = document.getElementById('user-select');
      uSel.innerHTML = users.map(u => `<option value="${u.id}">${u.name} (${u.email})</option>`).join('');

      const pSel = document.getElementById('product-select');
      pSel.innerHTML = products.map(p => `<option value="${p.id}">${p.name} — $${p.price.toFixed(2)}</option>`).join('');

      const pBody = document.getElementById('products-body');
      pBody.innerHTML = products.map(p =>
        `<tr data-product-id="${p.id}"><td>${p.id}</td><td>${p.name}</td><td>$${p.price.toFixed(2)}</td><td>${p.stock}</td></tr>`
      ).join('') || '<tr><td colspan="4">No products found</td></tr>';

      const oBody = document.getElementById('orders-body');
      oBody.innerHTML = orders.map(o =>
        `<tr data-order-id="${o.id}"><td>#${o.id}</td><td>${o.user_name}</td><td>${o.product_name}</td><td>${o.quantity}</td><td>$${o.total_price.toFixed(2)}</td><td><span class="status-pill">${o.status}</span></td></tr>`
      ).join('') || '<tr><td colspan="6">No orders placed yet</td></tr>';
    }

    document.getElementById('order-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const msg = document.getElementById('order-message');
      const userId = parseInt(document.getElementById('user-select').value, 10);
      const productId = parseInt(document.getElementById('product-select').value, 10);
      const quantity = parseInt(document.getElementById('quantity-input').value, 10);

      if (isNaN(quantity) || quantity < 1 || quantity > 50) {
        msg.className = 'msg err';
        msg.textContent = 'Invalid quantity: please enter a value between 1 and 50.';
        return;
      }

      const res = await fetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, product_id: productId, quantity })
      });
      const data = await res.json();
      if (res.ok) {
        msg.className = 'msg ok';
        msg.textContent = `Order #${data.id} confirmed for ${data.user_name} — Total $${data.total_price.toFixed(2)}`;
        await loadAll();
      } else {
        msg.className = 'msg err';
        msg.textContent = `Order failed: ${data.detail || 'Validation error'}`;
      }
    });

    loadAll();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse(content=HTML_PAGE.replace("__APP_VERSION__", APP_VERSION))


@app.get("/health")
def health():
    return {"status": "healthy", "service": "frontend-service", "version": APP_VERSION}


@app.get("/api/version")
def api_version():
    return {"service": "frontend-service", "version": APP_VERSION}


async def _proxy(method: str, url: str, body=None, params=None):
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.request(method, url, json=body, params=params)
        content = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {"detail": resp.text}
        return JSONResponse(status_code=resp.status_code, content=content)
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"Upstream unavailable: {exc}")


@app.get("/api/users")
async def get_users():
    return await _proxy("GET", f"{USER_SERVICE_URL}/users")


@app.post("/api/users")
async def create_user(request: Request):
    return await _proxy("POST", f"{USER_SERVICE_URL}/users", body=await request.json())


@app.get("/api/products")
async def get_products(request: Request):
    return await _proxy("GET", f"{PRODUCT_SERVICE_URL}/products", params=dict(request.query_params))


@app.get("/api/products/recommendations")
async def get_recommendations(request: Request):
    return await _proxy("GET", f"{PRODUCT_SERVICE_URL}/products/recommendations", params=dict(request.query_params))


@app.get("/api/orders")
async def get_orders():
    return await _proxy("GET", f"{ORDER_SERVICE_URL}/orders")


@app.get("/api/orders/{order_id}")
async def get_order(order_id: int):
    return await _proxy("GET", f"{ORDER_SERVICE_URL}/orders/{order_id}")


@app.post("/api/orders")
async def create_order(request: Request):
    return await _proxy("POST", f"{ORDER_SERVICE_URL}/orders", body=await request.json())
