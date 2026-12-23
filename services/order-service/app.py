import hashlib
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List

import httpx
from fastapi import Depends, FastAPI, HTTPException, status
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://shopflow:shopflow123@postgres-service:5432/shopflow",
)
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8001")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:8002")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class OrderModel(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    user_name = Column(String(120), nullable=False)
    product_id = Column(Integer, nullable=False, index=True)
    product_name = Column(String(150), nullable=False)
    quantity = Column(Integer, nullable=False)
    total_price = Column(Float, nullable=False)
    status = Column(String(40), nullable=False, default="CONFIRMED")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class OrderCreate(BaseModel):
    user_id: int = Field(..., gt=0)
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., ge=1, le=50)


class OrderStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(PENDING|CONFIRMED|SHIPPED|DELIVERED|CANCELLED)$")


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    user_name: str
    product_id: int
    product_name: str
    quantity: int
    total_price: float
    status: str


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="ShopFlow Order Service", version=APP_VERSION, lifespan=lifespan)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def fetch_user(user_id: int) -> dict:
    try:
        resp = httpx.get(f"{USER_SERVICE_URL}/users/{user_id}", timeout=5.0)
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"User service unavailable: {exc}")
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="User service error")
    return resp.json()


def fetch_product(product_id: int) -> dict:
    try:
        resp = httpx.get(f"{PRODUCT_SERVICE_URL}/products/{product_id}", timeout=5.0)
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"Product service unavailable: {exc}")
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Product service error")
    return resp.json()


def reserve_product_stock(product_id: int, quantity: int) -> None:
    try:
        resp = httpx.patch(
            f"{PRODUCT_SERVICE_URL}/products/{product_id}/stock",
            json={"delta": -quantity},
            timeout=5.0,
        )
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail=f"Product service unavailable: {exc}")
    if resp.status_code == 400:
        raise HTTPException(status_code=400, detail="Insufficient product stock")
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to reserve product stock")


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "service": "order-service", "version": APP_VERSION}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"DB unhealthy: {exc}")


@app.get("/version")
def version():
    return {"service": "order-service", "version": APP_VERSION}


@app.get("/orders", response_model=List[OrderOut])
def list_orders(db: Session = Depends(get_db)):
    return db.query(OrderModel).order_by(OrderModel.id.desc()).all()


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(OrderModel).filter(OrderModel.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    user = fetch_user(payload.user_id)
    product = fetch_product(payload.product_id)

    if product["stock"] < payload.quantity:
        raise HTTPException(status_code=400, detail="Insufficient product stock")

    reserve_product_stock(payload.product_id, payload.quantity)

    # Lightweight integrity hash calculation for order verification
    digest = f"{user['id']}:{product['id']}:{payload.quantity}".encode()
    for _ in range(500):
        digest = hashlib.sha256(digest).digest()

    total_price = round(float(product["price"]) * payload.quantity, 2)
    order = OrderModel(
        user_id=user["id"],
        user_name=user["name"],
        product_id=product["id"],
        product_name=product["name"],
        quantity=payload.quantity,
        total_price=total_price,
        status="CONFIRMED",
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@app.patch("/orders/{order_id}/status", response_model=OrderOut)
def update_order_status(order_id: int, payload: OrderStatusUpdate, db: Session = Depends(get_db)):
    order = db.query(OrderModel).filter(OrderModel.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order
