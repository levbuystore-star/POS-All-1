from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from backend.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Branch(Base):
    __tablename__ = "branches"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    address = Column(String(255), default="")
    phone = Column(String(40), default="")
    tax_number = Column(String(80), default="")
    created_at = Column(DateTime, default=utc_now)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(60), unique=True, index=True, nullable=False)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), default="cashier")  # admin, manager, cashier
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utc_now)


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(64), unique=True, index=True, nullable=False)
    barcode = Column(String(64), unique=True, index=True, nullable=False)
    name = Column(String(180), index=True, nullable=False)
    category = Column(String(80), index=True, default="General")
    variant = Column(String(80), default="")
    batch_no = Column(String(60), default="")
    expiry_date = Column(String(20), default="")
    cost_price = Column(Float, nullable=False, default=0.0)
    sale_price = Column(Float, nullable=False, default=0.0)
    tax_rate = Column(Float, default=0.0)
    stock_qty = Column(Float, default=0.0)  # Total stock across branches
    low_stock_alert = Column(Float, default=5.0)
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


class BranchStock(Base):
    __tablename__ = "branch_stocks"
    __table_args__ = (UniqueConstraint("branch_id", "product_id", name="uq_branch_product"),)

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    stock_qty = Column(Float, default=0.0)

    branch = relationship("Branch")
    product = relationship("Product")


class StockTransfer(Base):
    __tablename__ = "stock_transfers"

    id = Column(Integer, primary_key=True, index=True)
    transfer_no = Column(String(40), unique=True, index=True, nullable=False)
    from_branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    to_branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(180), nullable=False)
    qty = Column(Float, nullable=False)
    transferred_by = Column(String(80), default="Admin")
    note = Column(String(255), default="")
    created_at = Column(DateTime, default=utc_now, index=True)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), index=True, nullable=False)
    phone = Column(String(40), index=True, default="")
    address = Column(String(255), default="")
    credit_limit = Column(Float, default=50000.0)
    khata_balance = Column(Float, default=0.0)
    created_at = Column(DateTime, default=utc_now)


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    company = Column(String(150), default="")
    phone = Column(String(40), default="")
    payable_balance = Column(Float, default=0.0)
    created_at = Column(DateTime, default=utc_now)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    po_no = Column(String(40), unique=True, index=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    branch_id = Column(Integer, ForeignKey("branches.id"), default=1)
    created_by = Column(String(80), default="Admin")
    total_amount = Column(Float, default=0.0)
    paid_amount = Column(Float, default=0.0)
    due_amount = Column(Float, default=0.0)
    status = Column(String(20), default="received")
    note = Column(Text, default="")
    created_at = Column(DateTime, default=utc_now, index=True)

    supplier = relationship("Supplier")
    items = relationship("PurchaseItem", back_populates="purchase", cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    id = Column(Integer, primary_key=True, index=True)
    purchase_id = Column(Integer, ForeignKey("purchase_orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(180), nullable=False)
    qty = Column(Float, nullable=False)
    unit_cost = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)

    purchase = relationship("PurchaseOrder", back_populates="items")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    invoice_no = Column(String(40), unique=True, index=True, nullable=False)
    branch_id = Column(Integer, ForeignKey("branches.id"), default=1)
    cashier_name = Column(String(80), default="Admin")
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    subtotal = Column(Float, default=0.0)
    discount = Column(Float, default=0.0)
    tax_total = Column(Float, default=0.0)
    grand_total = Column(Float, default=0.0)
    total_cost = Column(Float, default=0.0)
    payment_method = Column(String(40), default="cash")
    paid_amount = Column(Float, default=0.0)
    change_amount = Column(Float, default=0.0)
    status = Column(String(20), default="completed")
    note = Column(Text, default="")
    created_at = Column(DateTime, default=utc_now, index=True)

    items = relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan")
    customer = relationship("Customer")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True, index=True)
    sale_id = Column(Integer, ForeignKey("sales.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(180), nullable=False)
    barcode = Column(String(64), default="")
    qty = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False)
    cost_price = Column(Float, nullable=False)
    tax_rate = Column(Float, default=0.0)
    line_total = Column(Float, nullable=False)

    sale = relationship("Sale", back_populates="items")


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(80), nullable=False)
    amount = Column(Float, nullable=False)
    note = Column(String(255), default="")
    created_at = Column(DateTime, default=utc_now, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String(80), default="Admin")
    action = Column(String(80), nullable=False)
    details = Column(Text, default="")
    created_at = Column(DateTime, default=utc_now, index=True)


class ShopSettings(Base):
    __tablename__ = "shop_settings"

    id = Column(Integer, primary_key=True, index=True)
    shop_name = Column(String(150), default="Nexora POS")
    tagline = Column(String(150), default="Mall & Shop Management")
    address = Column(String(255), default="Main Commercial Market")
    phone = Column(String(60), default="0300-0000000")
    tax_number = Column(String(80), default="")
    currency_symbol = Column(String(12), default="Rs.")
    receipt_footer = Column(String(255), default="Thank you for shopping with us!")
    slow_stock_days = Column(Integer, default=30)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
