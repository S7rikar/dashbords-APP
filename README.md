# 📊 AI-Powered Excel Dashboard Generator

> Turn raw spreadsheets into live, interactive dashboards — automatically.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](#license)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](#technology-stack)
[![Status](https://img.shields.io/badge/status-active--development-orange.svg)](#future-enhancements)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#contributing)

---

## 1. Project Description

**AI-Powered Excel Dashboard Generator** is a web application that automatically converts large Excel (`.xlsx`) or CSV datasets into modern, interactive dashboards — with minimal user interaction.

Simply **upload a file**, and the application will:

- Analyze the structure and content of the data
- Detect column types (numeric, text, date, categorical)
- Automatically choose the most suitable visualizations
- Generate KPIs, charts, and data tables
- Produce a fully interactive, filterable, responsive dashboard

Whenever the source Excel file is updated, **refreshing the app regenerates the entire dashboard** using the latest data — no manual redesign, no rebuilding charts, no repeated configuration.

This tool is built for **business users, analysts, operations teams, and managers** who need fast, professional dashboards without manually building charts in Excel, Power BI, or Tableau.

---

## 2. Features

### 📁 Data Upload
- Upload `.xlsx` and `.csv` files
- Support for **multiple sheets** within a single workbook
- Efficient handling of datasets containing **thousands of rows**

### 🔍 Data Analysis
Automatically identifies:
- Numeric columns
- Text/categorical columns
- Date/time columns
- Missing or null values
- Relationships and correlations between columns

### 📈 Dashboard Generation
Automatically builds:
- KPI Cards (totals, averages, growth rates, etc.)
- Bar Charts
- Line Charts
- Pie / Donut Charts
- Area Charts
- Data Tables (sortable, searchable)
- Trend Analysis widgets

### 🖱️ Interactive Dashboard
- Date range filters
- Global search
- Category filters
- Multi-select filters
- Fully responsive layout (desktop, tablet, mobile)

### 🔄 Live Refresh
Refreshing the application:
- Reloads the latest version of the source file
- Recalculates all KPIs
- Rebuilds every chart
- Reflects new data instantly — **without redesigning the dashboard**

### 🎨 Customization
- Light / Dark mode
- Drag-and-rearrange dashboard widgets
- Show/hide individual charts
- Fully responsive design across devices

### 📤 Export
- Export the full dashboard as **PDF**
- Export individual charts as **PNG**
- Download the cleaned/processed dataset

### 🤖 AI-Driven Visualization Selection
Instead of applying fixed, rule-based chart mappings, the application intelligently selects the most appropriate visualization for each dataset pattern:

| Data Pattern | Suggested Visualization |
|---|---|
| Time-series data | Line Chart |
| Category comparison | Bar Chart |
| Distribution / proportion | Pie / Donut Chart |
| Correlation between variables | Scatter Plot |
| Multiple related metrics | Combined Multi-Widget Dashboard |

---

## 3. Objectives

- Eliminate the need for manual chart creation in Excel, Power BI, or Tableau
- Provide a **zero-configuration** dashboard experience — upload and go
- Automatically detect the structure and intent of uploaded data
- Deliver **production-quality**, interactive, and exportable dashboards
- Support **live data refresh** so dashboards always reflect the latest information
- Offer an **extensible architecture** that can plug in new chart types, data connectors, and AI models over time

---

## 4. Technology Stack

### Frontend
- **HTML5** — structure
- **CSS3** — styling and responsive layout
- **JavaScript (ES6+)** — interactivity and dashboard logic
- **Apache ECharts** — dynamic, interactive charting
- **DataTables.js** — searchable, sortable data tables

### Backend
- **Python 3.10+**
- **Flask** or **FastAPI** — REST API layer

### Data Processing Libraries
- **Pandas** — data cleaning, transformation, and analysis
- **OpenPyXL** — reading/writing `.xlsx` files and handling multiple sheets

### Other (Recommended/Optional)
- **Jinja2** — server-side templating (if using Flask)
- **Uvicorn** — ASGI server (if using FastAPI)
- **python-dotenv** — environment configuration management

---

## 5. System Architecture

```
                        ┌────────────────────────┐
                        │      User Browser       │
                        │  (HTML / CSS / JS UI)   │
                        └────────────┬────────────┘
                                     │  Upload File / Request Dashboard
                                     ▼
                        ┌────────────────────────┐
                        │      Backend API         │
                        │   (Flask / FastAPI)      │
                        └────────────┬────────────┘
                                     │
              ┌──────────────────────┼──────────────────────┐
              ▼                      ▼                      ▼
   ┌────────────────────┐ ┌────────────────────┐ ┌────────────────────┐
   │   File Handler       │ │  Data Analysis      │ │  AI Visualization    │
   │ (Pandas/OpenPyXL)    │ │  Engine (Pandas)     │ │  Selector Engine      │
   │ - Parse Excel/CSV    │ │ - Type detection     │ │ - Pattern detection   │
   │ - Multi-sheet support│ │ - Missing value scan │ │ - Chart recommendation│
   └──────────┬──────────┘ └──────────┬──────────┘ └──────────┬──────────┘
              └──────────────────────┼──────────────────────┘
                                     ▼
                        ┌────────────────────────┐
                        │   Dashboard Builder      │
                        │  - KPI computation        │
                        │  - Chart data formatting  │
                        │  - JSON response payload  │
                        └────────────┬────────────┘
                                     │
                                     ▼
                        ┌────────────────────────┐
                        │     Frontend Renderer    │
                        │  - ECharts visualizations │
                        │  - DataTables.js grids     │
                        │  - Filters & interactivity │
                        └────────────────────────┘
```

**Flow Summary:**
1. User uploads an Excel/CSV file through the browser.
2. The backend parses the file and performs data analysis.
3. The AI selection engine determines optimal chart types.
4. The dashboard builder computes KPIs and formats chart-ready data.
5. The frontend renders the dashboard using ECharts and DataTables.js.
6. On refresh, the entire pipeline re-executes using the latest uploaded/source file.

---

## 6. Folder Structure (Recommended)

```
ai-excel-dashboard-generator/
│
├── backend/
│   ├── app.py                     # Main Flask/FastAPI entry point
│   ├── config.py                  # App configuration
│   ├── requirements.txt           # Python dependencies
│   │
│   ├── routes/
│   │   ├── upload_routes.py       # File upload endpoints
│   │   └── dashboard_routes.py    # Dashboard data endpoints
│   │
│   ├── services/
│   │   ├── file_parser.py         # Excel/CSV parsing (Pandas, OpenPyXL)
│   │   ├── data_analyzer.py       # Column type & pattern detection
│   │   ├── kpi_engine.py          # KPI calculation logic
│   │   ├── chart_selector.py      # AI-based visualization selection
│   │   └── dashboard_builder.py   # Assembles final dashboard payload
│   │
│   └── utils/
│       ├── validators.py          # File/data validation helpers
│       └── exporters.py           # PDF/PNG export utilities
│
├── frontend/
│   ├── index.html                 # Main dashboard page
│   ├── upload.html                # File upload page
│   │
│   ├── css/
│   │   ├── styles.css             # Core styling
│   │   └── theme.css              # Light/Dark mode styling
│   │
│   ├── js/
│   │   ├── main.js                # App initialization
│   │   ├── upload.js              # Upload handling
│   │   ├── dashboard.js           # Dashboard rendering logic
│   │   ├── charts.js              # ECharts configuration
│   │   ├── filters.js             # Filtering & search logic
│   │   └── export.js              # PDF/PNG export handling
│   │
│   └── assets/
│       ├── icons/
│       └── images/
│
├── data/
│   ├── uploads/                   # Uploaded source files
│   └── processed/                 # Cleaned/processed data cache
│
├── tests/
│   ├── test_file_parser.py
│   ├── test_data_analyzer.py
│   └── test_kpi_engine.py
│
├── docs/
│   └── screenshots/                # Dashboard screenshots for README
│
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

---

## 7. Installation Guide

### Prerequisites
- Python 3.10 or higher
- pip (Python package manager)
- Node.js (optional, only if using a build step for frontend assets)
- Git

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/ai-excel-dashboard-generator.git
cd ai-excel-dashboard-generator

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate      # On Windows: venv\Scripts\activate

# 3. Install backend dependencies
cd backend
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# Edit .env to set upload directory, host, port, etc.

# 5. Run the backend server
python app.py
# or, if using FastAPI:
# uvicorn app:app --reload

# 6. Open the frontend
# Navigate to http://localhost:5000 (Flask) or http://localhost:8000 (FastAPI)
```

---

## 8. Usage Instructions

1. **Launch the application** using the steps above.
2. **Upload a file** — click "Upload" and select an `.xlsx` or `.csv` file.
3. **Automatic analysis** — the app detects column types, missing values, and relationships.
4. **Dashboard generation** — KPIs, charts, and tables are generated automatically.
5. **Interact with the dashboard**:
   - Apply date, category, or multi-select filters
   - Use the global search bar
   - Rearrange or hide/show widgets
   - Toggle Light/Dark mode
6. **Refresh anytime** — update the source Excel file and refresh the browser; the dashboard rebuilds with the latest data.
7. **Export results**:
   - Export the dashboard as a PDF
   - Export individual charts as PNG images
   - Download the processed dataset

---

## 9. Dashboard Workflow

```
Upload File → Parse & Validate → Detect Column Types → Analyze Patterns
     → AI Chart Selection → Compute KPIs → Build Dashboard Payload
     → Render Charts & Tables → Apply Filters/Interactivity → Export (optional)
```

**On Refresh:**

```
Refresh Triggered → Reload Source File → Re-run Analysis
     → Recalculate KPIs → Rebuild Charts → Re-render Dashboard (same layout)
```

---

## 10. Future Enhancements

- 🔌 Support for additional data sources (Google Sheets, SQL databases, APIs)
- 🧠 Deeper AI-driven insights (anomaly detection, forecasting, natural language summaries)
- 💬 Natural language query interface ("Show me sales trends for Q3")
- 👥 Multi-user collaboration and shared dashboards
- 🔐 Authentication and role-based access control
- ☁️ Cloud deployment templates (Docker, AWS, Azure, GCP)
- 📱 Native mobile app companion
- 🗂️ Dashboard versioning and history tracking
- ⚡ WebSocket-based real-time data refresh (no manual refresh required)

---

## 11. Screenshots

> _Screenshots will be added here as the project develops (e.g., upload screen, dashboard overview, dark mode view)._

---

## 12. Contributing

Contributions are welcome and appreciated! To contribute:

1. **Fork** the repository
2. Create a new branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Make your changes and commit:
   ```bash
   git commit -m "Add: brief description of your change"
   ```
4. Push to your fork:
   ```bash
   git push origin feature/your-feature-name
   ```
5. Open a **Pull Request** with a clear description of your changes

Please ensure your code follows existing style conventions and includes relevant tests where applicable.

---

## 13. License

This project is licensed under the **MIT License**.

---

<p align="center">
  Made with ❤️ for analysts and teams who deserve dashboards without the busywork.
</p>
