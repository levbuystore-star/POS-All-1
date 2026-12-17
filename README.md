# Nexora POS v4.0 — Windows EXE & Android APK

Enterprise Shop & Mall Management Software in 100% Professional English.

## Key Features
- **Fast POS Billing**: Barcode scanning, multi-branch stock deduction, Paid Amount vs. Remaining Balance (Due), and **Automatic Previous Balance Carry-Forward** into the next bill.
- **Pending Receivables Ledger**: Dedicated page listing all customers with due balances, payment recovery, full account statements, and WhatsApp PNG reminders.
- **Thermal-Style PNG Receipts & Reports for WhatsApp**: Generates crisp 80mm thermal receipt PNG images (plus daily, product-profit, and stock-alert PNG images) ready to share directly on WhatsApp.
- **Excel (.xlsx / .csv) Bulk Import & Export**: Download an Excel template, import hundreds of store products in one click, and export full store workbooks.
- **Product-Wise Profit Calculator & Stock Alerts**: Exact profit per item/category plus Low Stock, Slow/Dead Stock, and Expiry alerts.
- **Multi-Device Gmail Cloud Sync**: Synchronize one shop's live data across multiple Android phones and Windows PCs using a free Google Drive Apps Script bridge (copyable in 1 click inside **Shop Settings & Sync**).

## Automated GitHub Actions Builds (EXE & APK)
1. Upload all files in this folder (including `.github/workflows/`) to a new GitHub repository.
2. Open the **Actions** tab in your GitHub repository.
3. Both workflows run automatically on push (or click **Run workflow**):
   - **Build Nexora POS Windows EXE** -> Download `Nexora-POS-v4.0-Windows-EXE` (`Nexora_POS.exe`)
   - **Build Nexora POS Android APK** -> Download `Nexora-POS-v4.0-Android-APK` (`Nexora_POS_v4.0.apk`)

> Note: If your file manager hides folders starting with a dot (`.github`), visible backup copies of both workflow files are also included inside `github_workflows_backup/`.
