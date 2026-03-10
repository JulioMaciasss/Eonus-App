# Eonus Tech — Business Management Web App

Internal ERP-style web application built for **Eonus Tech**, a business automation startup. Developed as a university course project.

## Features

- 🧾 **Automated invoice generation** — create and export invoices as PDF
- 👥 **Client management** — add, edit and consult client records
- 📁 **Project management** — track active projects and associated modules
- 💰 **Cost control** — monitor project costs and service catalogue
- 🔐 **Authentication** — login/signup system with Flask-Login

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python · Flask |
| Database | MySQL (via MySQL Workbench) |
| ORM | SQLAlchemy + mysql-connector-python |
| Frontend | HTML · CSS · Tailwind · JavaScript |
| Auth | Flask-Login |
| PDF generation | WeasyPrint / ReportLab |

## Project Structure

```
eonus_project/
├── flask_app.py          # Main app & routes
├── models.py             # SQLAlchemy models
├── DBcm.py               # Database context manager & custom exceptions
├── constans.py           # Config loaded from .env
├── requirements.txt      # Python dependencies
├── templates/            # HTML templates (Jinja2)
├── static/
│   ├── css/              # Stylesheets
│   ├── js/               # JavaScript
│   └── uploads/          # Generated PDFs (not tracked in git)
└── DB/
    ├── schema.sql        # Database schema
    └── database_dump.sql # Sample data
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/JulioMaciasss/eonus-project.git
cd eonus-project
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

```env
DB_HOST=127.0.0.1
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=eonusbase
SECRET_KEY=your_secret_key
```

### 5. Set up the database

Import the schema into MySQL Workbench or via CLI:

```bash
mysql -u root -p eonusbase < DB/schema.sql
```

Optionally load sample data:

```bash
mysql -u root -p eonusbase < DB/database_dump.sql
```

### 6. Run the app

```bash
python flask_app.py
```

Open your browser at `http://127.0.0.1:5000`

## Notes

- This project runs locally — it is not deployed to a public server
- The `static/uploads/` folder is excluded from version control as it contains real invoice data
- Developed and tested on Python 3.13

## Author

**Julio Macías Macías** — [linkedin.com/in/juliomaciass](https://www.linkedin.com/in/juliomaciass/) · [github.com/JulioMaciasss](https://github.com/JulioMaciasss)
