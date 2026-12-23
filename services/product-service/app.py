import hashlib
import os
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, Float, Integer, String, create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://shopflow:shopflow123@postgres-service:5432/shopflow",
)
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class ProductModel(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, index=True)
    category = Column(String(80), nullable=False, default="General")
    price = Column(Float, nullable=False)
    stock = Column(Integer, nullable=False, default=100)


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    category: str = Field(default="General", min_length=2, max_length=80)
    price: float = Field(..., gt=0)
    stock: int = Field(..., ge=0)


class StockUpdate(BaseModel):
    delta: int


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category: str
    price: float
    stock: int


def seed_default_products(db: Session) -> None:
    if db.query(ProductModel).count() == 0:
        defaults = [
            ProductModel(name="Cloud Kubernetes Handbook", category="Books", price=49.99, stock=500),
            ProductModel(name="Mechanical DevOps Keyboard", category="Hardware", price=129.50, stock=250),
            ProductModel(name="USB-C Docking Station", category="Hardware", price=89.00, stock=300),
            ProductModel(name="Prometheus Monitoring Mug", category="Merch", price=19.99, stock=1000),
            ProductModel(name="Linux Kernel Hoodie", category="Merch", price=64.00, stock=400),
        ]
        db.add_all(defaults)
        db.commit()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_default_products(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="ShopFlow Product Service", version=APP_VERSION, lifespan=lifespan)
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "service": "product-service", "version": APP_VERSION}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"DB unhealthy: {exc}")


@app.get("/products", response_model=List[ProductOut])
def list_products(
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(ProductModel)
    if category:
        query = query.filter(ProductModel.category.ilike(f"%{category}%"))
    return query.order_by(ProductModel.id.asc()).all()


@app.get("/products/recommendations")
def product_recommendations(
    intensity: int = Query(default=1500, ge=100, le=20000),
    db: Session = Depends(get_db),
):
    """Computes ranked product recommendations (CPU-bound scoring for realistic load/HPA testing)."""
    products = db.query(ProductModel).order_by(ProductModel.id.asc()).all()
    digest = b"shopflow-rank"
    for i in range(intensity):
        digest = hashlib.sha256(digest + str(i).encode()).digest()
    return {
        "service": "product-service",
        "version": APP_VERSION,
        "ranking_checksum": digest.hex()[:12],
        "count": len(products),
        "products": [
            {"id": p.id, "name": p.name, "category": p.category, "price": p.price, "stock": p.stock}
            for p in products
        ],
    }


@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    product = ProductModel(
        name=payload.name.strip(),
        category=payload.category.strip(),
        price=round(payload.price, 2),
        stock=payload.stock,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.patch("/products/{product_id}/stock", response_model=ProductOut)
def update_stock(product_id: int, payload: StockUpdate, db: Session = Depends(get_db)):
    product = db.query(ProductModel).filter(ProductModel.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    new_stock = product.stock + payload.delta
    if new_stock < 0:
        raise HTTPException(status_code=400, detail="Insufficient stock")
    product.stock = new_stock
    db.commit()
    db.refresh(product)
    return product
