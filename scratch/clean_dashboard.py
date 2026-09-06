import sqlite3

conn = sqlite3.connect('data/dashboard.db')
cur = conn.cursor()
cur.execute("DELETE FROM pinned_charts WHERE title LIKE '%Test%' OR title LIKE '%Release%'")
conn.commit()
count = cur.execute("SELECT COUNT(*) FROM pinned_charts").fetchone()[0]
print(f"Remaining pinned charts: {count}")
conn.close()
