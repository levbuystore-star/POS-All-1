# Nexora POS v3.1 — Enterprise Shop & Mall Management System

Professional all-in-one Point of Sale, Inventory, Multi-Branch, Accounting, and Analytics suite built with HTML5, CSS3, Vanilla JavaScript, Python (FastAPI), and SQLAlchemy (SQLite / MySQL Ready).

## Key Features

1. **Fast POS Billing:** Barcode scanner support (`Enter`), keyboard shortcuts (`F2`, `F4`, `F8`), per-item tax, flat discounts, multiple payment methods (Cash, Card, Mobile Wallets, Account Credit), 80mm thermal receipt printing, and 1-click WhatsApp Invoice sharing.
2. **Role-Based Access Control (RBAC):** Admin (`admin/admin123`), Manager (`manager/mgr123`), and Cashier (`cashier/cash123`) accounts with strict backend permission enforcement and Staff Account Management.
3. **Inventory & Offline Barcode Label Printing:** Full CRUD, variants, expiry tracking, low-stock indicators, and an offline Code39 SVG Barcode Sticker Printer (1–60 stickers per batch).
4. **Purchase Orders (Stock-In) & Supplier Payables:** Multi-item stock-in POs, automatic cost-price updates, supplier payable ledger, and 1-click Supplier Payments.
5. **Multi-Branch & Warehouse Transfers:** Branch-wise stock matrix and atomic inter-branch stock transfers with full audit history.
6. **Analytics, Stock Alerts & Exports:**
   - **Product-Wise Sales & Profit Calculator** (filter by product/category and Today / 7 Days / 30 Days / Custom Dates).
   - **Slow/Dead Stock, Low Stock & Expiry Alerts** with tied-up capital calculation and WhatsApp alert sharing.
   - **5-Sheet Excel (`.xlsx`) Business Export** (`Summary`, `Sales`, `Inventory`, `Customers_Khata`, `Suppliers_Payable`).
   - **Customizable Shop Profile** (Store Name, Address, Phone, NTN/Tax ID, Currency, Receipt Footer, Slow-Stock Days).

## Quick Start

1. `pip install -r requirements.txt`
2. Run `start_pos.bat` (Windows) or `uvicorn backend.main:app --host 0.0.0.0 --port 8000`
3. Open `http://127.0.0.1:8000` (for MySQL multi-counter deployments, rename `.env.example` to `.env` and uncomment `DATABASE_URL`).

## Automated Builds (GitHub Actions)

Push this repository to GitHub (`main` branch) to automatically compile:
- **Windows Standalone EXE:** `Nexora_POS.exe` (via `.github/workflows/build-exe.yml`)
- **Android APK (Capacitor):** `Nexora_POS.apk` (via `.github/workflows/build-android-apk.yml`)
