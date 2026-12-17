"""Build sample benchmark SQLite databases and golden datasets for SQL-EvalForge."""
import csv
import json
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "dbs"
DB_DIR.mkdir(parents=True, exist_ok=True)


def build_sales_db() -> Path:
    db_path = DB_DIR / "sales_db.sqlite"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            country TEXT NOT NULL,
            segment TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL
        );

        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
            product_id INTEGER NOT NULL REFERENCES products(product_id),
            quantity INTEGER NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            order_date TEXT NOT NULL
        );
        """
    )

    customers = [
        (1, "Acme Corp", "billing@acme.io", "USA", "Enterprise", "2024-01-10"),
        (2, "Globex Inc", "ap@globex.com", "USA", "Enterprise", "2024-02-14"),
        (3, "Soylent Labs", "finance@soylent.co", "UK", "Mid-Market", "2024-03-01"),
        (4, "Initech", "accounts@initech.dev", "Canada", "Mid-Market", "2024-03-22"),
        (5, "Umbrella Tech", "pay@umbrella.org", "Germany", "Enterprise", "2024-04-05"),
        (6, "Stark Industries", "ops@stark.ai", "USA", "Enterprise", "2024-05-12"),
        (7, "Wayne Retail", "vendor@wayne.biz", "UK", "SMB", "2024-06-18"),
        (8, "Hooli Cloud", "cloud@hooli.net", "India", "SMB", "2024-07-09"),
    ]
    cur.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers)

    products = [
        (1, "EvalForge Pro License", "Software", 1200.00),
        (2, "LLM Gateway Seat", "Software", 350.00),
        (3, "Dedicated Vector Node", "Infrastructure", 2500.00),
        (4, "Enterprise Audit Pack", "Compliance", 800.00),
        (5, "Prompt Analytics Add-on", "Analytics", 450.00),
    ]
    cur.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)

    orders = [
        (101, 6, 3, 4, 10000.0, "completed", "2025-01-15"),
        (102, 1, 3, 3, 7500.0, "completed", "2025-01-20"),
        (103, 2, 1, 5, 6000.0, "completed", "2025-02-02"),
        (104, 5, 3, 2, 5000.0, "completed", "2025-02-11"),
        (105, 3, 1, 3, 3600.0, "completed", "2025-02-19"),
        (106, 6, 4, 2, 1600.0, "completed", "2025-03-04"),
        (107, 4, 2, 6, 2100.0, "completed", "2025-03-10"),
        (108, 1, 5, 4, 1800.0, "completed", "2025-03-18"),
        (109, 7, 2, 3, 1050.0, "completed", "2025-04-01"),
        (110, 8, 5, 2, 900.0, "cancelled", "2025-04-05"),
        (111, 2, 4, 2, 1600.0, "completed", "2025-04-12"),
        (112, 5, 1, 2, 2400.0, "completed", "2025-04-22"),
    ]
    cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)", orders)
    conn.commit()
    conn.close()
    return db_path


def build_ipl_db() -> Path:
    db_path = DB_DIR / "ipl_cricket.sqlite"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE matches (
            id INTEGER PRIMARY KEY,
            season TEXT NOT NULL,
            city TEXT NOT NULL,
            date TEXT NOT NULL,
            team1 TEXT NOT NULL,
            team2 TEXT NOT NULL,
            toss_winner TEXT NOT NULL,
            toss_decision TEXT NOT NULL,
            winner TEXT,
            result_margin INTEGER
        );

        CREATE TABLE deliveries (
            match_id INTEGER NOT NULL REFERENCES matches(id),
            inning INTEGER NOT NULL,
            batting_team TEXT NOT NULL,
            bowling_team TEXT NOT NULL,
            over INTEGER NOT NULL,
            ball INTEGER NOT NULL,
            batter TEXT NOT NULL,
            bowler TEXT NOT NULL,
            batsman_runs INTEGER NOT NULL,
            extra_runs INTEGER NOT NULL,
            total_runs INTEGER NOT NULL,
            is_wicket INTEGER NOT NULL,
            dismissal_kind TEXT
        );
        """
    )

    matches = [
        (1, "2023", "Ahmedabad", "2023-03-31", "Gujarat Titans", "Chennai Super Kings", "Gujarat Titans", "field", "Gujarat Titans", 5),
        (2, "2023", "Mumbai", "2023-04-08", "Mumbai Indians", "Chennai Super Kings", "Chennai Super Kings", "field", "Chennai Super Kings", 7),
        (3, "2024", "Kolkata", "2024-03-23", "Kolkata Knight Riders", "Sunrisers Hyderabad", "Sunrisers Hyderabad", "field", "Kolkata Knight Riders", 4),
        (4, "2024", "Bengaluru", "2024-04-15", "Royal Challengers Bengaluru", "Sunrisers Hyderabad", "Royal Challengers Bengaluru", "field", "Sunrisers Hyderabad", 25),
    ]
    cur.executemany("INSERT INTO matches VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", matches)

    deliveries = [
        (1, 1, "Chennai Super Kings", "Gujarat Titans", 0, 1, "RD Gaikwad", "Mohammed Shami", 4, 0, 4, 0, None),
        (1, 1, "Chennai Super Kings", "Gujarat Titans", 1, 2, "RD Gaikwad", "Rashid Khan", 6, 0, 6, 0, None),
        (1, 2, "Gujarat Titans", "Chennai Super Kings", 18, 4, "Shubman Gill", "RA Jadeja", 6, 0, 6, 0, None),
        (2, 1, "Mumbai Indians", "Chennai Super Kings", 2, 3, "RG Sharma", "RA Jadeja", 0, 0, 0, 1, "bowled"),
        (2, 2, "Chennai Super Kings", "Mumbai Indians", 15, 1, "AM Rahane", "JJ Bumrah", 4, 0, 4, 0, None),
        (3, 1, "Kolkata Knight Riders", "Sunrisers Hyderabad", 17, 2, "AD Russell", "PJ Cummins", 6, 0, 6, 0, None),
        (3, 2, "Sunrisers Hyderabad", "Kolkata Knight Riders", 19, 5, "H Klaasen", "SP Narine", 0, 0, 0, 1, "caught"),
        (4, 1, "Sunrisers Hyderabad", "Royal Challengers Bengaluru", 5, 6, "TM Head", "Mohammed Siraj", 6, 0, 6, 0, None),
        (4, 2, "Royal Challengers Bengaluru", "Sunrisers Hyderabad", 16, 3, "V Kohli", "PJ Cummins", 4, 0, 4, 0, None),
    ]
    cur.executemany("INSERT INTO deliveries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", deliveries)
    conn.commit()
    conn.close()
    return db_path


def run_query_json(db_path: Path, sql: str) -> dict:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = [list(r) for r in cur.fetchall()]
    conn.close()
    return {"columns": cols, "rows": rows}


def build_datasets(sales_db: Path, ipl_db: Path) -> None:
    sales_cases = [
        {
            "id": 1,
            "question": "Find the top 5 customers by total sales.",
            "db_id": "sales_db",
            "difficulty": "medium",
            "tags": ["aggregation", "top-k"],
            "order_sensitive": True,
            "reference_sql": "SELECT customer_id, SUM(amount) AS total_sales FROM orders GROUP BY customer_id ORDER BY total_sales DESC LIMIT 5",
        },
        {
            "id": 2,
            "question": "List each customer name and their total completed order amount, ordered from highest to lowest.",
            "db_id": "sales_db",
            "difficulty": "medium",
            "tags": ["join", "filter", "aggregation"],
            "order_sensitive": True,
            "reference_sql": "SELECT c.name, SUM(o.amount) AS total_spent FROM customers c JOIN orders o ON c.customer_id = o.customer_id WHERE o.status = 'completed' GROUP BY c.customer_id, c.name ORDER BY total_spent DESC",
        },
        {
            "id": 3,
            "question": "How many orders are in each status?",
            "db_id": "sales_db",
            "difficulty": "easy",
            "tags": ["group-by", "count"],
            "order_sensitive": False,
            "reference_sql": "SELECT status, COUNT(*) AS order_count FROM orders GROUP BY status",
        },
        {
            "id": 4,
            "question": "Which product category generated the highest total revenue from completed orders?",
            "db_id": "sales_db",
            "difficulty": "hard",
            "tags": ["join", "aggregation"],
            "order_sensitive": False,
            "reference_sql": "SELECT p.category, SUM(o.amount) AS revenue FROM products p JOIN orders o ON p.product_id = o.product_id WHERE o.status = 'completed' GROUP BY p.category ORDER BY revenue DESC LIMIT 1",
        },
        {
            "id": 5,
            "question": "Find the average order amount for Enterprise customers.",
            "db_id": "sales_db",
            "difficulty": "medium",
            "tags": ["join", "avg"],
            "order_sensitive": False,
            "reference_sql": "SELECT AVG(o.amount) AS avg_amount FROM orders o JOIN customers c ON o.customer_id = c.customer_id WHERE c.segment = 'Enterprise'",
        },
    ]

    for c in sales_cases:
        c["expected_result"] = run_query_json(sales_db, c["reference_sql"])

    with open(BASE_DIR / "sales_eval.json", "w", encoding="utf-8") as f:
        json.dump(sales_cases, f, indent=2)

    cricket_cases = [
        {
            "id": 1,
            "question": "Which batter scored the most total batsman runs across all deliveries?",
            "db_id": "ipl_cricket",
            "difficulty": "easy",
            "tags": ["aggregation", "ipl"],
            "order_sensitive": False,
            "reference_sql": "SELECT batter, SUM(batsman_runs) AS total_runs FROM deliveries GROUP BY batter ORDER BY total_runs DESC LIMIT 1",
        },
        {
            "id": 2,
            "question": "How many matches did each team win?",
            "db_id": "ipl_cricket",
            "difficulty": "easy",
            "tags": ["group-by", "ipl"],
            "order_sensitive": False,
            "reference_sql": "SELECT winner, COUNT(*) AS wins FROM matches WHERE winner IS NOT NULL GROUP BY winner",
        },
        {
            "id": 3,
            "question": "Find the total runs scored in each season.",
            "db_id": "ipl_cricket",
            "difficulty": "medium",
            "tags": ["join", "aggregation", "ipl"],
            "order_sensitive": True,
            "reference_sql": "SELECT m.season, SUM(d.total_runs) AS season_runs FROM matches m JOIN deliveries d ON m.id = d.match_id GROUP BY m.season ORDER BY m.season",
        },
    ]

    with open(BASE_DIR / "cricket_eval.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["id", "question", "db_id", "reference_sql", "difficulty", "tags", "order_sensitive", "expected_result"],
        )
        writer.writeheader()
        for c in cricket_cases:
            c["expected_result"] = json.dumps(run_query_json(ipl_db, c["reference_sql"]))
            c["tags"] = ",".join(c["tags"])
            writer.writerow(c)


if __name__ == "__main__":
    s_db = build_sales_db()
    i_db = build_ipl_db()
    build_datasets(s_db, i_db)
    print(f"Built {s_db}, {i_db}, sales_eval.json, and cricket_eval.csv")
