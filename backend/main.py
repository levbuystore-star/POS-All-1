import hashlib
import hmac
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.database import Base, SessionLocal, engine, get_db
from backend.models import (
    AuditLog,
    Branch,
    BranchStock,
    Customer,
    Expense,
    Product,
    PurchaseItem,
    PurchaseOrder,
    Sale,
    SaleItem,
    StockTransfer,
    Supplier,
    User,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="OmniPOS Mall & Shop Edition API", version="2.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

ACTIVE_SESSIONS: dict[str, int] = {}


def hash_pw(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_pw(password: str, pw_hash: str) -> bool:
    return hmac.compare_digest(hash_pw(password), pw_hash)


def log_audit(db: Session, action: str, details: str, actor: str = "Admin"):
    db.add(AuditLog(actor=actor, action=action, details=details))


def get_or_create_branch_stock(db: Session, branch_id: int, product_id: int) -> BranchStock:
    bs = (
        db.query(BranchStock)
        .filter(BranchStock.branch_id == branch_id, BranchStock.product_id == product_id)
        .first()
    )
    if not bs:
        bs = BranchStock(branch_id=branch_id, product_id=product_id, stock_qty=0.0)
        db.add(bs)
        db.flush()
    return bs


def sync_product_total_stock(db: Session, product: Product):
    total = (
        db.query(func.coalesce(func.sum(BranchStock.stock_qty), 0.0))
        .filter(BranchStock.product_id == product.id)
        .scalar()
        or 0.0
    )
    product.stock_qty = round(float(total), 2)


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required. Please sign in.")
    token = authorization.split(" ", 1)[1].strip()
    user_id = ACTIVE_SESSIONS.get(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=401, detail="User account is inactive or does not exist.")
    return user


def require_roles(*allowed_roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: '{user.role}' is not authorized to perform this action.",
            )
        return user
    return checker


def seed_initial_data():
    db = SessionLocal()
    try:
        if db.query(Branch).count() == 0:
            db.add_all(
                [
                    Branch(name="Main Store Branch", address="Ground Floor, Main Market", phone="0300-0000001", tax_number="NTN-0000000-0"),
                    Branch(name="Central Warehouse", address="Rear Commercial Plaza", phone="0300-0000002", tax_number=""),
                ]
            )
            db.commit()

        if db.query(User).count() == 0:
            db.add_all(
                [
                    User(username="admin", full_name="Store Admin", password_hash=hash_pw("admin123"), role="admin", branch_id=1),
                    User(username="manager", full_name="Floor Manager", password_hash=hash_pw("mgr123"), role="manager", branch_id=1),
                    User(username="cashier", full_name="Counter 1 Cashier", password_hash=hash_pw("cash123"), role="cashier", branch_id=1),
                ]
            )
            db.commit()

        if db.query(Product).count() == 0:
            prods = [
                Product(sku="GRC-1001", barcode="8961001001", name="Basmati Rice 5kg", category="Grocery", variant="5kg Bag", cost_price=1450, sale_price=1750, tax_rate=0, stock_qty=40, low_stock_alert=8),
                Product(sku="GRC-1002", barcode="8961001002", name="Cooking Oil 1L Pouch", category="Grocery", variant="1 Litre", cost_price=480, sale_price=550, tax_rate=0, stock_qty=65, low_stock_alert=10),
                Product(sku="BEV-2001", barcode="8961002001", name="Green Tea Pack 30 Bags", category="Beverages", variant="Box 30", cost_price=240, sale_price=320, tax_rate=5, stock_qty=30, low_stock_alert=6),
                Product(sku="GRM-3001", barcode="8961003001", name="Cotton Polo Shirt", category="Garments", variant="Large / Navy", cost_price=1100, sale_price=1850, tax_rate=10, stock_qty=18, low_stock_alert=5),
                Product(sku="ELC-4001", barcode="8961004001", name="Fast Type-C Charger 25W", category="Electronics", variant="White", cost_price=950, sale_price=1500, tax_rate=18, stock_qty=4, low_stock_alert=5),
                Product(sku="COS-5001", barcode="8961005001", name="Face Wash 100ml", category="Cosmetics", variant="Oil Control", cost_price=390, sale_price=550, tax_rate=0, stock_qty=22, low_stock_alert=5),
            ]
            db.add_all(prods)
            db.commit()

            for p in prods:
                db.add(BranchStock(branch_id=1, product_id=p.id, stock_qty=p.stock_qty))
                db.add(BranchStock(branch_id=2, product_id=p.id, stock_qty=0.0))
            db.commit()

        if db.query(Customer).count() == 0:
            db.add_all(
                [
                    Customer(name="Walk-in Customer", phone="", credit_limit=0, khata_balance=0),
                    Customer(name="Acme Retail Partners", phone="0301-5551234", credit_limit=100000, khata_balance=4500),
                ]
            )
            db.commit()

        if db.query(Supplier).count() == 0:
            db.add_all(
                [
                    Supplier(name="David Miller", company="Prime Wholesale Distributors", phone="0300-4445566", payable_balance=12000),
                    Supplier(name="Sarah Jenkins", company="Metro Apparel & Tech Supply", phone="0321-7778899", payable_balance=0),
                ]
            )
            db.commit()
    finally:
        db.close()


seed_initial_data()


# ---------- Pydantic Schemas ----------
class LoginIn(BaseModel):
    username: str
    password: str


class UserCreateIn(BaseModel):
    username: str
    full_name: str
    password: str = Field(min_length=4)
    role: str = Field(pattern="^(admin|manager|cashier)$")


class BranchIn(BaseModel):
    name: str
    address: str = ""
    phone: str = ""
    tax_number: str = ""


class TransferIn(BaseModel):
    from_branch_id: int
    to_branch_id: int
    product_id: int
    qty: float = Field(gt=0)
    note: str = ""


class ProductIn(BaseModel):
    sku: str
    barcode: str
    name: str
    category: str = "General"
    variant: str = ""
    batch_no: str = ""
    expiry_date: str = ""
    cost_price: float = Field(ge=0)
    sale_price: float = Field(ge=0)
    tax_rate: float = Field(default=0.0, ge=0, le=100)
    stock_qty: float = Field(default=0.0)
    low_stock_alert: float = Field(default=5.0, ge=0)


class CustomerIn(BaseModel):
    name: str
    phone: str = ""
    address: str = ""
    credit_limit: float = Field(default=50000.0, ge=0)


class SupplierIn(BaseModel):
    name: str
    company: str = ""
    phone: str = ""


class PaymentIn(BaseModel):
    amount: float = Field(gt=0)
    note: str = ""


class PurchaseItemIn(BaseModel):
    product_id: int
    qty: float = Field(gt=0)
    unit_cost: float = Field(ge=0)


class PurchaseOrderIn(BaseModel):
    supplier_id: int
    branch_id: int = 1
    paid_amount: float = Field(default=0.0, ge=0)
    note: str = ""
    items: List[PurchaseItemIn]


class SaleItemIn(BaseModel):
    product_id: int
    qty: float = Field(gt=0)


class SaleIn(BaseModel):
    customer_id: Optional[int] = None
    branch_id: int = 1
    discount: float = Field(default=0.0, ge=0)
    payment_method: str = "cash"
    paid_amount: float = Field(default=0.0, ge=0)
    note: str = ""
    items: List[SaleItemIn]


class ExpenseIn(BaseModel):
    category: str
    amount: float = Field(gt=0)
    note: str = ""


# ---------- Public & Auth ----------
@app.get("/")
def serve_frontend():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return {"message": "OmniPOS API is running."}
    return FileResponse(str(index_file))


@app.get("/api/health")
def health_check():
    db_type = "MySQL" if "mysql" in os.getenv("DATABASE_URL", "").lower() else "SQLite"
    return {"status": "ok", "database": db_type, "version": "2.3.0"}


@app.post("/api/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.strip().lower()).first()
    if not user or not verify_pw(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account has been disabled.")

    token = secrets.token_hex(24)
    ACTIVE_SESSIONS[token] = user.id
    log_audit(db, "USER_LOGIN", f"{user.username} ({user.role}) logged in", actor=user.full_name)
    db.commit()
    return {
        "token": token,
        "user": {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role},
    }


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        ACTIVE_SESSIONS.pop(authorization.split(" ", 1)[1].strip(), None)
    return {"message": "Logged out"}


@app.get("/api/auth/me")
def auth_me(user: User = Depends(get_current_user)):
    return {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role}


# --- Staff & Roles (Admin) ---
@app.get("/api/users")
def list_users(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    rows = db.query(User).order_by(User.id.asc()).all()
    return [{"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role, "is_active": u.is_active} for u in rows]


@app.post("/api/users")
def create_user(payload: UserCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    uname = payload.username.strip().lower()
    if db.query(User).filter(User.username == uname).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    user = User(username=uname, full_name=payload.full_name.strip(), password_hash=hash_pw(payload.password), role=payload.role, branch_id=1)
    db.add(user)
    log_audit(db, "USER_CREATE", f"Created user {uname} with role {payload.role}", actor=current_user.full_name)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "message": "Staff account created"}


@app.post("/api/users/{user_id}/toggle")
def toggle_user(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot disable your own admin account.")
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    target.is_active = not target.is_active
    log_audit(db, "USER_STATUS", f"User {target.username} {'activated' if target.is_active else 'disabled'}", actor=current_user.full_name)
    db.commit()
    return {"id": target.id, "is_active": target.is_active}


# --- Branches & Multi-Branch Stock Transfers ---
@app.get("/api/branches")
def list_branches(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = db.query(Branch).order_by(Branch.id.asc()).all()
    return [{"id": b.id, "name": b.name, "address": b.address, "phone": b.phone, "tax_number": b.tax_number} for b in rows]


@app.post("/api/branches")
def create_branch(payload: BranchIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin"))):
    branch = Branch(**payload.model_dump())
    db.add(branch)
    db.flush()
    for p in db.query(Product).filter(Product.is_active.is_(True)).all():
        db.add(BranchStock(branch_id=branch.id, product_id=p.id, stock_qty=0.0))
    log_audit(db, "BRANCH_ADD", f"Added branch {payload.name}", actor=current_user.full_name)
    db.commit()
    db.refresh(branch)
    return {"id": branch.id, "message": "Branch created"}


@app.get("/api/branches/stock")
def branch_stock_matrix(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    branches = db.query(Branch).order_by(Branch.id.asc()).all()
    prods = db.query(Product).filter(Product.is_active.is_(True)).order_by(Product.id.asc()).all()
    stocks = db.query(BranchStock).all()
    stock_map = {(s.branch_id, s.product_id): round(s.stock_qty, 2) for s in stocks}

    return {
        "branches": [{"id": b.id, "name": b.name} for b in branches],
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "sku": p.sku,
                "total_stock": round(p.stock_qty, 2),
                "by_branch": {str(b.id): stock_map.get((b.id, p.id), 0.0) for b in branches},
            }
            for p in prods
        ],
    }


@app.post("/api/transfers")
def create_stock_transfer(payload: TransferIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    if payload.from_branch_id == payload.to_branch_id:
        raise HTTPException(status_code=400, detail="Source and destination branches must be different.")

    from_b = db.query(Branch).filter(Branch.id == payload.from_branch_id).first()
    to_b = db.query(Branch).filter(Branch.id == payload.to_branch_id).first()
    prod = db.query(Product).filter(Product.id == payload.product_id, Product.is_active.is_(True)).first()
    if not from_b or not to_b:
        raise HTTPException(status_code=404, detail="Branch not found")
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    src = get_or_create_branch_stock(db, from_b.id, prod.id)
    dst = get_or_create_branch_stock(db, to_b.id, prod.id)

    if src.stock_qty < payload.qty:
        raise HTTPException(
            status_code=400,
            detail=f"{from_b.name} has insufficient stock (Available: {src.stock_qty})",
        )

    src.stock_qty = round(src.stock_qty - payload.qty, 2)
    dst.stock_qty = round(dst.stock_qty + payload.qty, 2)
    sync_product_total_stock(db, prod)

    transfer_no = f"TRF-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{db.query(StockTransfer).count() + 1:03d}"
    trf = StockTransfer(
        transfer_no=transfer_no,
        from_branch_id=from_b.id,
        to_branch_id=to_b.id,
        product_id=prod.id,
        product_name=prod.name,
        qty=payload.qty,
        transferred_by=current_user.full_name,
        note=payload.note,
    )
    db.add(trf)
    log_audit(
        db,
        "STOCK_TRANSFER",
        f"{transfer_no}: {payload.qty}x {prod.name} from {from_b.name} -> {to_b.name}",
        actor=current_user.full_name,
    )
    db.commit()
    return {
        "transfer_no": transfer_no,
        "from_branch_stock": src.stock_qty,
        "to_branch_stock": dst.stock_qty,
        "message": "Stock transferred successfully",
    }


@app.get("/api/transfers")
def list_transfers(limit: int = 40, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    branches = {b.id: b.name for b in db.query(Branch).all()}
    rows = db.query(StockTransfer).order_by(StockTransfer.id.desc()).limit(limit).all()
    return [
        {
            "id": t.id,
            "transfer_no": t.transfer_no,
            "created_at": t.created_at.isoformat(),
            "from_branch": branches.get(t.from_branch_id, f"Branch #{t.from_branch_id}"),
            "to_branch": branches.get(t.to_branch_id, f"Branch #{t.to_branch_id}"),
            "product_name": t.product_name,
            "qty": t.qty,
            "transferred_by": t.transferred_by,
            "note": t.note,
        }
        for t in rows
    ]


# --- Products ---
@app.get("/api/products")
def list_products(q: str = Query(default=""), low_stock_only: bool = False, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    query = db.query(Product).filter(Product.is_active.is_(True))
    if q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(or_(Product.name.ilike(term), Product.barcode.ilike(term), Product.sku.ilike(term), Product.category.ilike(term)))
    if low_stock_only:
        query = query.filter(Product.stock_qty <= Product.low_stock_alert)
    rows = query.order_by(Product.id.desc()).all()
    can_see_cost = current_user.role in ("admin", "manager")
    return [
        {
            "id": p.id, "sku": p.sku, "barcode": p.barcode, "name": p.name, "category": p.category,
            "variant": p.variant, "batch_no": p.batch_no, "expiry_date": p.expiry_date,
            "cost_price": p.cost_price if can_see_cost else None,
            "sale_price": p.sale_price, "tax_rate": p.tax_rate,
            "stock_qty": p.stock_qty, "low_stock_alert": p.low_stock_alert,
            "is_low_stock": p.stock_qty <= p.low_stock_alert,
        }
        for p in rows
    ]


@app.post("/api/products")
def create_product(payload: ProductIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    if db.query(Product).filter(or_(Product.barcode == payload.barcode, Product.sku == payload.sku)).first():
        raise HTTPException(status_code=400, detail="A product with this Barcode or SKU already exists.")
    product = Product(**payload.model_dump())
    db.add(product)
    db.flush()
    for b in db.query(Branch).all():
        qty = payload.stock_qty if b.id == 1 else 0.0
        db.add(BranchStock(branch_id=b.id, product_id=product.id, stock_qty=qty))
    log_audit(db, "PRODUCT_ADD", f"Added {payload.name} (Stock: {payload.stock_qty})", actor=current_user.full_name)
    db.commit()
    db.refresh(product)
    return {"id": product.id, "message": "Product saved"}


@app.put("/api/products/{product_id}")
def update_product(product_id: int, payload: ProductIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    old_stock = product.stock_qty
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    if payload.stock_qty != old_stock:
        bs = get_or_create_branch_stock(db, 1, product.id)
        bs.stock_qty = max(0.0, round(bs.stock_qty + (payload.stock_qty - old_stock), 2))
        sync_product_total_stock(db, product)
    log_audit(db, "PRODUCT_UPDATE", f"Updated {product.name} (Stock: {product.stock_qty}, Price: {product.sale_price})", actor=current_user.full_name)
    db.commit()
    return {"id": product.id, "message": "Product updated"}


@app.delete("/api/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    log_audit(db, "PRODUCT_ARCHIVE", f"Archived product {product.name}", actor=current_user.full_name)
    db.commit()
    return {"message": "Product archived"}


# --- Suppliers & Purchase Orders ---
@app.get("/api/suppliers")
def list_suppliers(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    rows = db.query(Supplier).order_by(Supplier.id.asc()).all()
    return [{"id": s.id, "name": s.name, "company": s.company, "phone": s.phone, "payable_balance": round(s.payable_balance, 2)} for s in rows]


@app.post("/api/suppliers")
def create_supplier(payload: SupplierIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    log_audit(db, "SUPPLIER_ADD", f"Added supplier {payload.name} ({payload.company})", actor=current_user.full_name)
    db.commit()
    db.refresh(supplier)
    return {"id": supplier.id, "message": "Supplier added"}


@app.post("/api/suppliers/{supplier_id}/payment")
def pay_supplier(supplier_id: int, payload: PaymentIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    supplier.payable_balance = max(0.0, round(supplier.payable_balance - payload.amount, 2))
    log_audit(db, "SUPPLIER_PAYMENT", f"Paid {payload.amount} to {supplier.name}. Remaining: {supplier.payable_balance}", actor=current_user.full_name)
    db.commit()
    return {"id": supplier.id, "payable_balance": supplier.payable_balance}


@app.post("/api/purchases")
def create_purchase_order(payload: PurchaseOrderIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Please add at least 1 product to the purchase order.")
    supplier = db.query(Supplier).filter(Supplier.id == payload.supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    total_amount = 0.0
    po_items = []
    for item in payload.items:
        product = db.query(Product).filter(Product.id == item.product_id, Product.is_active.is_(True)).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product ID {item.product_id} not found")
        line_total = round(item.qty * item.unit_cost, 2)
        total_amount += line_total

        bs = get_or_create_branch_stock(db, payload.branch_id, product.id)
        bs.stock_qty = round(bs.stock_qty + item.qty, 2)
        sync_product_total_stock(db, product)
        product.cost_price = item.unit_cost

        po_items.append(PurchaseItem(product_id=product.id, product_name=product.name, qty=item.qty, unit_cost=item.unit_cost, line_total=line_total))

    total_amount = round(total_amount, 2)
    paid_amount = round(min(payload.paid_amount, total_amount), 2)
    due_amount = round(max(0.0, total_amount - paid_amount), 2)
    if due_amount > 0:
        supplier.payable_balance = round(supplier.payable_balance + due_amount, 2)

    po_no = f"PO-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{db.query(PurchaseOrder).count() + 1:03d}"
    po = PurchaseOrder(
        po_no=po_no, supplier_id=supplier.id, branch_id=payload.branch_id, created_by=current_user.full_name,
        total_amount=total_amount, paid_amount=paid_amount, due_amount=due_amount, status="received", note=payload.note, items=po_items,
    )
    db.add(po)
    log_audit(db, "PURCHASE_RECEIVED", f"{po_no} from {supplier.name} | Total: {total_amount} | Due: {due_amount}", actor=current_user.full_name)
    db.commit()
    db.refresh(po)
    return {"id": po.id, "po_no": po.po_no, "total_amount": po.total_amount, "paid_amount": po.paid_amount, "due_amount": po.due_amount, "supplier_payable": supplier.payable_balance}


@app.get("/api/purchases")
def list_purchases(limit: int = 40, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    rows = db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).limit(limit).all()
    return [
        {
            "id": p.id, "po_no": p.po_no, "created_at": p.created_at.isoformat(),
            "supplier_name": f"{p.supplier.name} ({p.supplier.company})" if p.supplier else "Unknown",
            "created_by": p.created_by, "total_amount": p.total_amount, "paid_amount": p.paid_amount, "due_amount": p.due_amount, "note": p.note,
            "items": [{"product_name": i.product_name, "qty": i.qty, "unit_cost": i.unit_cost, "line_total": i.line_total} for i in p.items],
        }
        for p in rows
    ]


# --- Customers & Khata ---
@app.get("/api/customers")
def list_customers(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = db.query(Customer).order_by(Customer.id.asc()).all()
    return [{"id": c.id, "name": c.name, "phone": c.phone, "address": c.address, "credit_limit": c.credit_limit, "khata_balance": round(c.khata_balance, 2)} for c in rows]


@app.post("/api/customers")
def create_customer(payload: CustomerIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    customer = Customer(**payload.model_dump())
    db.add(customer)
    log_audit(db, "CUSTOMER_ADD", f"Added customer {payload.name}", actor=current_user.full_name)
    db.commit()
    db.refresh(customer)
    return {"id": customer.id, "message": "Customer created"}


@app.post("/api/customers/{customer_id}/payment")
def receive_khata_payment(customer_id: int, payload: PaymentIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    customer.khata_balance = max(0.0, round(customer.khata_balance - payload.amount, 2))
    log_audit(db, "KHATA_PAYMENT", f"Received {payload.amount} from {customer.name}. Remaining: {customer.khata_balance}", actor=current_user.full_name)
    db.commit()
    return {"id": customer.id, "khata_balance": customer.khata_balance}


# --- Sales / POS Checkout ---
@app.post("/api/sales")
def create_sale(payload: SaleIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Cart is empty.")

    subtotal = 0.0
    tax_total = 0.0
    total_cost = 0.0
    sale_items = []

    for req_item in payload.items:
        product = db.query(Product).filter(Product.id == req_item.product_id, Product.is_active.is_(True)).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product ID {req_item.product_id} not found")
        bs = get_or_create_branch_stock(db, payload.branch_id, product.id)
        if bs.stock_qty < req_item.qty:
            raise HTTPException(status_code=400, detail=f"Insufficient branch stock: {product.name} (Available: {bs.stock_qty})")

        line_sub = product.sale_price * req_item.qty
        line_tax = line_sub * (product.tax_rate / 100.0)
        line_total = round(line_sub + line_tax, 2)

        subtotal += line_sub
        tax_total += line_tax
        total_cost += product.cost_price * req_item.qty

        bs.stock_qty = round(bs.stock_qty - req_item.qty, 2)
        sync_product_total_stock(db, product)

        sale_items.append(
            SaleItem(
                product_id=product.id, product_name=product.name, barcode=product.barcode,
                qty=req_item.qty, unit_price=product.sale_price, cost_price=product.cost_price,
                tax_rate=product.tax_rate, line_total=line_total,
            )
        )

    grand_total = max(0.0, round(subtotal + tax_total - payload.discount, 2))
    paid = payload.paid_amount
    change_amount = max(0.0, round(paid - grand_total, 2))

    unpaid = round(grand_total - paid, 2)
    customer_name = "Walk-in Customer"
    customer_phone = ""
    if payload.customer_id:
        customer = db.query(Customer).filter(Customer.id == payload.customer_id).first()
        if customer:
            customer_name = customer.name
            customer_phone = customer.phone or ""
            if payload.payment_method == "khata" or unpaid > 0:
                due_to_add = grand_total if payload.payment_method == "khata" else unpaid
                customer.khata_balance = round(customer.khata_balance + due_to_add, 2)
                if payload.payment_method == "khata":
                    paid = 0.0
                    change_amount = 0.0

    invoice_no = f"INV-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{db.query(Sale).count() + 1:03d}"
    sale = Sale(
        invoice_no=invoice_no, branch_id=payload.branch_id, cashier_name=current_user.full_name, customer_id=payload.customer_id,
        subtotal=round(subtotal, 2), discount=round(payload.discount, 2), tax_total=round(tax_total, 2),
        grand_total=grand_total, total_cost=round(total_cost, 2), payment_method=payload.payment_method,
        paid_amount=round(paid, 2), change_amount=change_amount, status="completed", note=payload.note, items=sale_items,
    )
    db.add(sale)
    log_audit(db, "SALE_CREATED", f"Invoice {invoice_no} | Total: {grand_total} | Method: {payload.payment_method}", actor=current_user.full_name)
    db.commit()
    db.refresh(sale)

    return {
        "id": sale.id, "invoice_no": sale.invoice_no, "created_at": sale.created_at.isoformat(),
        "customer_name": customer_name, "customer_phone": customer_phone, "cashier_name": sale.cashier_name,
        "subtotal": sale.subtotal, "discount": sale.discount, "tax_total": sale.tax_total,
        "grand_total": sale.grand_total, "payment_method": sale.payment_method,
        "paid_amount": sale.paid_amount, "change_amount": sale.change_amount,
        "items": [{"product_name": i.product_name, "qty": i.qty, "unit_price": i.unit_price, "line_total": i.line_total} for i in sale.items],
    }


@app.get("/api/sales")
def list_sales(limit: int = 50, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = db.query(Sale).order_by(Sale.id.desc()).limit(limit).all()
    return [
        {
            "id": s.id, "invoice_no": s.invoice_no, "created_at": s.created_at.isoformat(),
            "customer_name": s.customer.name if s.customer else "Walk-in Customer",
            "customer_phone": s.customer.phone if s.customer else "",
            "cashier_name": s.cashier_name, "subtotal": s.subtotal, "discount": s.discount,
            "tax_total": s.tax_total, "grand_total": s.grand_total, "payment_method": s.payment_method,
            "paid_amount": s.paid_amount, "change_amount": s.change_amount, "status": s.status,
            "items": [{"product_name": i.product_name, "qty": i.qty, "unit_price": i.unit_price, "line_total": i.line_total} for i in s.items],
        }
        for s in rows
    ]


@app.post("/api/sales/{sale_id}/return")
def return_sale(sale_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    sale = db.query(Sale).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if sale.status == "returned":
        raise HTTPException(status_code=400, detail="This invoice has already been returned.")
    for item in sale.items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        if product:
            bs = get_or_create_branch_stock(db, sale.branch_id or 1, product.id)
            bs.stock_qty = round(bs.stock_qty + item.qty, 2)
            sync_product_total_stock(db, product)
    sale.status = "returned"
    log_audit(db, "SALE_RETURN", f"Returned invoice {sale.invoice_no} & restored branch stock", actor=current_user.full_name)
    db.commit()
    return {"message": f"Invoice {sale.invoice_no} returned and stock restored"}


# --- Expenses & Dashboard & Audit ---
@app.get("/api/expenses")
def list_expenses(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    rows = db.query(Expense).order_by(Expense.id.desc()).limit(50).all()
    return [{"id": e.id, "category": e.category, "amount": e.amount, "note": e.note, "created_at": e.created_at.isoformat()} for e in rows]


@app.post("/api/expenses")
def create_expense(payload: ExpenseIn, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    exp = Expense(**payload.model_dump())
    db.add(exp)
    log_audit(db, "EXPENSE_ADD", f"{payload.category}: {payload.amount} ({payload.note})", actor=current_user.full_name)
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "message": "Expense saved"}


@app.get("/api/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    completed_sales = db.query(Sale).filter(Sale.status == "completed").all()
    total_revenue = round(sum(s.grand_total for s in completed_sales), 2)
    total_cost = round(sum(s.total_cost for s in completed_sales), 2)
    total_expenses = round(db.query(func.coalesce(func.sum(Expense.amount), 0.0)).scalar() or 0.0, 2)
    gross_profit = round(total_revenue - total_cost, 2)
    net_profit = round(gross_profit - total_expenses, 2)
    total_khata = round(db.query(func.coalesce(func.sum(Customer.khata_balance), 0.0)).scalar() or 0.0, 2)
    total_supplier_payable = round(db.query(func.coalesce(func.sum(Supplier.payable_balance), 0.0)).scalar() or 0.0, 2)
    low_stock_count = db.query(Product).filter(Product.is_active.is_(True), Product.stock_qty <= Product.low_stock_alert).count()
    total_products = db.query(Product).filter(Product.is_active.is_(True)).count()

    return {
        "total_invoices": len(completed_sales),
        "total_revenue": total_revenue,
        "gross_profit": gross_profit,
        "total_expenses": total_expenses,
        "net_profit": net_profit,
        "total_khata_receivable": total_khata,
        "total_supplier_payable": total_supplier_payable,
        "low_stock_count": low_stock_count,
        "total_products": total_products,
    }


@app.get("/api/audit-logs")
def get_audit_logs(limit: int = 30, db: Session = Depends(get_db), current_user: User = Depends(require_roles("admin", "manager"))):
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return [{"id": a.id, "actor": a.actor, "action": a.action, "details": a.details, "created_at": a.created_at.isoformat()} for a in rows]


# ---------- Excel (.xlsx) Export & PyInstaller Resource Support ----------
import io
import sys
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

# Fix frontend static mount when bundled with PyInstaller (_MEIPASS)
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    _bundled_fe = Path(sys._MEIPASS) / "frontend"
    if _bundled_fe.exists():
        FRONTEND_DIR = _bundled_fe
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static_bundled")


@app.get("/api/export/excel")
def export_excel_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    wb = Workbook()
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
        ws.freeze_panes = "A2"

    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    summary = dashboard_summary(db=db, current_user=current_user)
    ws_sum.append(["Metric", "Value"])
    ws_sum.append(["Total Completed Invoices", summary["total_invoices"]])
    ws_sum.append(["Total Revenue (Rs.)", summary["total_revenue"]])
    ws_sum.append(["Gross Profit (Rs.)", summary["gross_profit"]])
    ws_sum.append(["Total Expenses (Rs.)", summary["total_expenses"]])
    ws_sum.append(["Net Profit (Rs.)", summary["net_profit"]])
    ws_sum.append(["Customer Khata Receivable (Rs.)", summary["total_khata_receivable"]])
    ws_sum.append(["Supplier Payable (Rs.)", summary["total_supplier_payable"]])
    ws_sum.append(["Low Stock Products", summary["low_stock_count"]])
    style_header(ws_sum)
    ws_sum.column_dimensions["A"].width = 34
    ws_sum.column_dimensions["B"].width = 18

    # Sheet 2: Sales
    ws_sales = wb.create_sheet("Sales")
    ws_sales.append(["Invoice #", "Date", "Cashier", "Customer", "Payment", "Subtotal", "Tax", "Discount", "Grand Total", "Status"])
    for s in db.query(Sale).order_by(Sale.id.desc()).all():
        ws_sales.append([
            s.invoice_no,
            s.created_at.strftime("%Y-%m-%d %H:%M"),
            s.cashier_name,
            s.customer.name if s.customer else "Walk-in",
            s.payment_method.upper(),
            s.subtotal,
            s.tax_total,
            s.discount,
            s.grand_total,
            s.status,
        ])
    style_header(ws_sales)

    # Sheet 3: Inventory
    ws_inv = wb.create_sheet("Inventory")
    ws_inv.append(["SKU", "Barcode", "Product Name", "Category", "Variant", "Cost Price", "Sale Price", "Tax %", "Total Stock", "Low Alert"])
    for p in db.query(Product).filter(Product.is_active.is_(True)).order_by(Product.id.asc()).all():
        ws_inv.append([p.sku, p.barcode, p.name, p.category, p.variant, p.cost_price, p.sale_price, p.tax_rate, p.stock_qty, p.low_stock_alert])
    style_header(ws_inv)

    # Sheet 4: Customers Khata
    ws_cust = wb.create_sheet("Customers_Khata")
    ws_cust.append(["Name", "Phone", "Address", "Credit Limit", "Khata Balance"])
    for c in db.query(Customer).order_by(Customer.id.asc()).all():
        ws_cust.append([c.name, c.phone, c.address, c.credit_limit, round(c.khata_balance, 2)])
    style_header(ws_cust)

    # Sheet 5: Suppliers Payable
    ws_sup = wb.create_sheet("Suppliers_Payable")
    ws_sup.append(["Supplier Name", "Company", "Phone", "Payable Balance"])
    for sup in db.query(Supplier).order_by(Supplier.id.asc()).all():
        ws_sup.append([sup.name, sup.company, sup.phone, round(sup.payable_balance, 2)])
    style_header(ws_sup)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    log_audit(db, "EXCEL_EXPORT", "Exported full Excel business report", actor=current_user.full_name)
    db.commit()

    fname = f"OmniPOS_Report_{datetime.now(timezone.utc).strftime('%Y%m%d')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---------- Product-Wise Sales & Profit Analytics (v2.5) ----------
from datetime import timedelta


@app.get("/api/reports/product-sales")
def product_wise_sales_report(
    period: str = Query(default="today"),  # today, week, month, all, custom
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    q: str = Query(default=""),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    now = datetime.now(timezone.utc)
    query = (
        db.query(SaleItem, Sale, Product)
        .join(Sale, SaleItem.sale_id == Sale.id)
        .outerjoin(Product, SaleItem.product_id == Product.id)
        .filter(Sale.status == "completed")
    )

    if period == "today":
        start_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
        query = query.filter(Sale.created_at >= start_dt)
    elif period == "week":
        query = query.filter(Sale.created_at >= now - timedelta(days=7))
    elif period == "month":
        query = query.filter(Sale.created_at >= now - timedelta(days=30))
    elif period == "custom":
        if start_date:
            sd = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            query = query.filter(Sale.created_at >= sd)
        if end_date:
            ed = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            query = query.filter(Sale.created_at <= ed)

    rows = query.all()
    term = q.strip().lower()
    grouped: dict[int, dict] = {}

    for item, sale, prod in rows:
        cat = prod.category if prod else "General"
        sku = prod.sku if prod else ""
        if term:
            haystack = f"{item.product_name} {item.barcode} {cat} {sku}".lower()
            if term not in haystack:
                continue

        if item.product_id not in grouped:
            grouped[item.product_id] = {
                "product_id": item.product_id,
                "product_name": item.product_name,
                "category": cat,
                "qty_sold": 0.0,
                "total_sales": 0.0,
                "total_cost": 0.0,
                "profit": 0.0,
            }

        g = grouped[item.product_id]
        line_cost = item.cost_price * item.qty
        g["qty_sold"] = round(g["qty_sold"] + item.qty, 2)
        g["total_sales"] = round(g["total_sales"] + item.line_total, 2)
        g["total_cost"] = round(g["total_cost"] + line_cost, 2)
        g["profit"] = round(g["total_sales"] - g["total_cost"], 2)

    items_list = sorted(grouped.values(), key=lambda x: x["profit"], reverse=True)
    for row in items_list:
        row["margin_pct"] = round((row["profit"] / row["total_sales"]) * 100, 1) if row["total_sales"] > 0 else 0.0

    totals = {
        "total_qty": round(sum(r["qty_sold"] for r in items_list), 2),
        "total_sales": round(sum(r["total_sales"] for r in items_list), 2),
        "total_cost": round(sum(r["total_cost"] for r in items_list), 2),
        "total_profit": round(sum(r["profit"] for r in items_list), 2),
    }

    return {"period": period, "filter": q, "totals": totals, "items": items_list}


# ---------- Nexora POS v3.0: Shop Settings & Slow/Low/Expiry Stock Alerts ----------
from backend.models import ShopSettings

Base.metadata.create_all(bind=engine)


class ShopSettingsIn(BaseModel):
    shop_name: str = Field(min_length=1, max_length=150)
    tagline: str = "Mall & Shop Management"
    address: str = ""
    phone: str = ""
    tax_number: str = ""
    currency_symbol: str = "Rs."
    receipt_footer: str = "Thank you for shopping with us!"
    slow_stock_days: int = Field(default=30, ge=1, le=365)


def get_or_create_settings(db: Session) -> ShopSettings:
    s = db.query(ShopSettings).first()
    if not s:
        s = ShopSettings(
            shop_name="Nexora POS",
            tagline="Mall & Shop Management",
            address="Main Commercial Market",
            phone="0300-0000000",
            currency_symbol="Rs.",
            receipt_footer="Thank you for shopping with us!",
            slow_stock_days=30,
        )
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


@app.get("/api/settings")
def read_shop_settings(db: Session = Depends(get_db)):
    s = get_or_create_settings(db)
    return {
        "shop_name": s.shop_name,
        "tagline": s.tagline,
        "address": s.address,
        "phone": s.phone,
        "tax_number": s.tax_number,
        "currency_symbol": s.currency_symbol,
        "receipt_footer": s.receipt_footer,
        "slow_stock_days": s.slow_stock_days,
    }


@app.put("/api/settings")
def update_shop_settings(
    payload: ShopSettingsIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    s = get_or_create_settings(db)
    for k, v in payload.model_dump().items():
        setattr(s, k, v)
    log_audit(db, "SETTINGS_UPDATE", f"Updated Shop Name to '{s.shop_name}' (Slow Stock Days: {s.slow_stock_days})", actor=current_user.full_name)
    db.commit()
    db.refresh(s)
    return read_shop_settings(db)


@app.get("/api/reports/stock-alerts")
def stock_alerts_report(
    slow_days: Optional[int] = Query(default=None, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    settings = get_or_create_settings(db)
    days = slow_days if slow_days is not None else (settings.slow_stock_days or 30)
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    active_products = db.query(Product).filter(Product.is_active.is_(True)).all()

    # Map last sale date & recent qty sold per product
    last_sale_map: dict[int, datetime] = {}
    recent_qty_map: dict[int, float] = {}
    sale_rows = (
        db.query(SaleItem.product_id, SaleItem.qty, Sale.created_at)
        .join(Sale, SaleItem.sale_id == Sale.id)
        .filter(Sale.status == "completed")
        .all()
    )
    for pid, qty, dt in sale_rows:
        dt_utc = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        if pid not in last_sale_map or dt_utc > last_sale_map[pid]:
            last_sale_map[pid] = dt_utc
        if dt_utc >= cutoff:
            recent_qty_map[pid] = round(recent_qty_map.get(pid, 0.0) + qty, 2)

    low_stock = []
    slow_stock = []
    expiring_soon = []

    for p in active_products:
        # 1. Low Stock Alert
        if p.stock_qty <= p.low_stock_alert:
            low_stock.append({
                "id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "stock_qty": p.stock_qty,
                "low_stock_alert": p.low_stock_alert,
            })

        # 2. Slow / Dead Stock Alert (stock > 0 and 0 sales in last `days`)
        recent_sold = recent_qty_map.get(p.id, 0.0)
        if p.stock_qty > 0 and recent_sold == 0:
            last_dt = last_sale_map.get(p.id)
            days_idle = (now - last_dt).days if last_dt else None
            slow_stock.append({
                "id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "stock_qty": p.stock_qty,
                "cost_price": p.cost_price,
                "tied_capital": round(p.stock_qty * p.cost_price, 2),
                "last_sold": last_dt.strftime("%Y-%m-%d") if last_dt else "Never Sold",
                "days_idle": days_idle,
            })

        # 3. Expiring Soon / Expired Alert (within 30 days)
        if p.expiry_date and p.expiry_date.strip():
            try:
                exp_dt = datetime.strptime(p.expiry_date.strip(), "%Y-%m-%d").replace(tzinfo=timezone.utc)
                days_left = (exp_dt - now).days
                if days_left <= 30:
                    expiring_soon.append({
                        "id": p.id,
                        "name": p.name,
                        "expiry_date": p.expiry_date.strip(),
                        "days_left": days_left,
                        "stock_qty": p.stock_qty,
                    })
            except ValueError:
                pass

    slow_stock.sort(key=lambda x: x["tied_capital"], reverse=True)
    return {
        "slow_days_threshold": days,
        "low_stock_count": len(low_stock),
        "slow_stock_count": len(slow_stock),
        "expiring_count": len(expiring_soon),
        "total_slow_capital": round(sum(x["tied_capital"] for x in slow_stock), 2),
        "low_stock": low_stock,
        "slow_stock": slow_stock,
        "expiring_soon": expiring_soon,
    }
