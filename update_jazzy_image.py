import sqlite3
from pathlib import Path

db_path = Path('instance/lodge.db')
if not db_path.exists():
    raise SystemExit('Database not found: ' + str(db_path))

conn = sqlite3.connect(str(db_path))
cur = conn.cursor()
cur.execute(
    "SELECT id, title, image_url FROM events WHERE title LIKE ? OR title LIKE ? OR title LIKE ?",
    ["%jazzy%", "%Jazzy%", "%Jazz%"],
)
rows = cur.fetchall()
print('found rows:')
for row in rows:
    print(row)

if not rows:
    print('No Jazzy-related event found. No changes made.')
else:
    cur.execute(
        "UPDATE events SET image_url = ? WHERE id = ?",
        ['static/GALA.webp', rows[0][0]],
    )
    conn.commit()
    print('Updated image_url for event id', rows[0][0])

conn.close()
