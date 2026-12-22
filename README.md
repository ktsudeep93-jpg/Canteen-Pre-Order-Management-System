# Canteen Pre-Order Management System

A small Streamlit and SQLite application that lets students pre-order food and gives canteen staff a menu editor, order queue, status controls, and daily sales summary.

## Features

- Add menu items and pause or restore availability.
- Place one order with multiple food items and quantities.
- Calculate the order total from current database prices and save item price snapshots.
- Update order status through Placed, Preparing, Ready, Completed, and Cancelled.
- Review daily orders and completed sales.
- Download a date-filtered, item-level CSV of daily orders.
- Keep menu, order, and order item data in `canteen.db`.

## Requirements

- Python 3.10 or newer
- Git
- Visual Studio Code (recommended)

## Setup and run

Open this folder in VS Code, then run these commands in its terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. On first launch it creates `canteen.db`, the three required tables, and a starter menu. You can remove `canteen.db` to reset the local demo data.

## Database design

`menu_items` stores menu names, category, current price, and availability. `orders` stores the student, order timestamp, calculated total, and current status. `order_items` links each order to one or more menu items and records quantity and the price at the time of ordering. Foreign keys and checks protect the relationships and valid values.

## Run checks

Run the small acceptance check suite with:

```powershell
python -m unittest discover -s tests -v
```

## Git workflow

The project starts with a base implementation commit. The CSV export enhancement is developed on `feature/csv-order-export`. After connecting a GitHub remote, push the feature branch with:

```powershell
git push -u origin feature/csv-order-export
```

## Screenshots and demo

The short demo walkthrough is in [`docs/demo.md`](docs/demo.md). Capture the order form, dashboard, and menu management screens into `docs/screenshots/` when running the app in a browser that can access localhost; see the folder note for suggested filenames.

## AI-assisted development

ChatGPT was used to turn the assessment requirements into an implementation plan, generate the Streamlit interface and SQLite data layer, and refine validation and reporting behavior. The generated code was reviewed locally and checked against the required menu, ordering, multi-item totals, status updates, and daily summary workflows. The database and acceptance checks provide a repeatable way to inspect the result.
