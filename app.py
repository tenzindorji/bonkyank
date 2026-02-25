import os
import sqlite3
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

DB_PATH = 'events.db'

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            image_name TEXT,
            x_pos     REAL DEFAULT 0,
            y_pos     REAL DEFAULT 0,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed'}), 400

    ext = file.filename.rsplit('.', 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(save_path)

    return jsonify({'filename': filename, 'url': f'/static/uploads/{filename}'})


@app.route('/event', methods=['POST'])
def record_event():
    data = request.get_json(silent=True) or {}
    event_type = data.get('type', 'unknown')
    image_name = data.get('image', '')
    x = float(data.get('x', 0))
    y = float(data.get('y', 0))

    conn = get_db()
    cur = conn.execute(
        'INSERT INTO events (event_type, image_name, x_pos, y_pos) VALUES (?, ?, ?, ?)',
        (event_type, image_name, x, y)
    )
    conn.commit()
    event_id = cur.lastrowid
    conn.close()

    return jsonify({'id': event_id, 'status': 'recorded'})


@app.route('/upload-hammer', methods=['POST'])
def upload_hammer():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file'}), 400
    ext = file.filename.rsplit('.', 1)[1].lower()
    filename = f"hammer_{uuid.uuid4().hex}.{ext}"
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(save_path)
    return jsonify({'filename': filename, 'url': f'/static/uploads/{filename}'})


@app.route('/trends')
def trends():
    conn = get_db()

    # Total counts per event type
    rows = conn.execute(
        'SELECT event_type, COUNT(*) AS cnt FROM events GROUP BY event_type'
    ).fetchall()
    totals = {r['event_type']: r['cnt'] for r in rows}

    # Per-day counts for the last 7 days
    rows = conn.execute('''
        SELECT date(timestamp) AS day, event_type, COUNT(*) AS cnt
        FROM   events
        WHERE  timestamp >= date('now', '-6 days')
        GROUP  BY day, event_type
        ORDER  BY day
    ''').fetchall()
    daily = [{'day': r['day'], 'type': r['event_type'], 'count': r['cnt']} for r in rows]

    # Last 30 events
    rows = conn.execute(
        'SELECT id, event_type, image_name, x_pos, y_pos, timestamp FROM events ORDER BY timestamp DESC LIMIT 30'
    ).fetchall()
    recent = [dict(r) for r in rows]

    conn.close()

    return jsonify({'totals': totals, 'daily': daily, 'recent': recent})


if __name__ == '__main__':
    init_db()
    print('\n  BonkYank is running  →  http://127.0.0.1:5000\n')
    app.run(debug=True, port=5000)
