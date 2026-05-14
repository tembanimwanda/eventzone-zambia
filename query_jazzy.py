import os
import sqlite3
from pathlib import Path

print('static files:')
print('\n'.join(sorted(os.listdir('static'))))
print('---')

db = Path('instance/lodge.db')
if db.exists():
    conn = sqlite3.connect(str(db))
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, title, image_url FROM events WHERE title LIKE ? OR title LIKE ? OR title LIKE ?",
            ["%jazzy%", "%Jazzy%", "%Jazz%"],
        )
        rows = cur.fetchall()
        print('matching events:')
        for row in rows:
            print(row)
    except Exception as e:
        print('query error', e)
    finally:
        conn.close()
else:
    print('lodge.db not found')
