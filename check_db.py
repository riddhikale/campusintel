import sqlite3

c = sqlite3.connect("campusintel.db")

print("sources columns:", [r[1] for r in c.execute("PRAGMA table_info(sources)")])
print("quarantined_rows table:",
      [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE name = 'quarantined_rows'")])
print("users:", c.execute("SELECT username, role FROM users").fetchall())
print("source statuses:", c.execute("SELECT name, status FROM sources").fetchall())