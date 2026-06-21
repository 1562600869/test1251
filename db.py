import sqlite3
from datetime import date

DB_PATH = 'club.db'


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS aircraft (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_name TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('固定翼','直升机','多旋翼','滑翔机')),
            wingspan_cm INTEGER NOT NULL CHECK(wingspan_cm > 0),
            power_type TEXT NOT NULL CHECK(power_type IN ('油动','电动')),
            member_name TEXT NOT NULL,
            member_phone TEXT NOT NULL
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS field (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('草坪','硬地','水面','室内')),
            max_slots INTEGER NOT NULL CHECK(max_slots > 0),
            status TEXT NOT NULL CHECK(status IN ('开放','关闭','维修'))
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS reservation (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            field_id INTEGER NOT NULL,
            member_name TEXT NOT NULL,
            member_phone TEXT NOT NULL,
            date TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            aircraft_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (field_id) REFERENCES field(id),
            FOREIGN KEY (aircraft_id) REFERENCES aircraft(id)
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS flight_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_name TEXT NOT NULL,
            aircraft_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            duration_min INTEGER NOT NULL CHECK(duration_min > 0),
            weather TEXT NOT NULL CHECK(weather IN ('晴','多云','阴')),
            FOREIGN KEY (aircraft_id) REFERENCES aircraft(id)
        )
    ''')

    conn.commit()
    conn.close()


def add_aircraft(model_name, category, wingspan_cm, power_type, member_name, member_phone):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        'INSERT INTO aircraft (model_name, category, wingspan_cm, power_type, member_name, member_phone) VALUES (?, ?, ?, ?, ?, ?)',
        (model_name, category, wingspan_cm, power_type, member_name, member_phone)
    )
    conn.commit()
    aid = c.lastrowid
    conn.close()
    return aid


def list_aircraft():
    conn = get_conn()
    rows = conn.execute('SELECT * FROM aircraft ORDER BY id DESC').fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_field(name, ftype, max_slots, status):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        'INSERT INTO field (name, type, max_slots, status) VALUES (?, ?, ?, ?)',
        (name, ftype, max_slots, status)
    )
    conn.commit()
    fid = c.lastrowid
    conn.close()
    return fid


def list_fields():
    conn = get_conn()
    rows = conn.execute('SELECT * FROM field ORDER BY id DESC').fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_field_status(field_id, status):
    conn = get_conn()
    conn.execute('UPDATE field SET status = ? WHERE id = ?', (status, field_id))
    conn.commit()
    conn.close()


def make_reservation(field_id, member_name, member_phone, date_str, time_slot, aircraft_id=None):
    conn = get_conn()
    try:
        conn.execute('BEGIN')

        field = conn.execute('SELECT * FROM field WHERE id = ?', (field_id,)).fetchone()
        if not field:
            raise ValueError('场地不存在')
        if field['status'] in ('关闭', '维修'):
            raise ValueError(f'场地当前状态为{field["status"]}，不可预约')

        current = conn.execute(
            'SELECT COUNT(*) as cnt FROM reservation WHERE field_id = ? AND date = ? AND time_slot = ?',
            (field_id, date_str, time_slot)
        ).fetchone()

        if current['cnt'] + 1 > field['max_slots']:
            raise ValueError(f'该时段预约已满，最大架数{field["max_slots"]}')

        c = conn.cursor()
        c.execute(
            'INSERT INTO reservation (field_id, member_name, member_phone, date, time_slot, aircraft_id) VALUES (?, ?, ?, ?, ?, ?)',
            (field_id, member_name, member_phone, date_str, time_slot, aircraft_id)
        )
        rid = c.lastrowid
        conn.execute('COMMIT')
        return rid
    except Exception as e:
        conn.execute('ROLLBACK')
        raise e
    finally:
        conn.close()


def list_reservations():
    conn = get_conn()
    rows = conn.execute('''
        SELECT r.*, f.name as field_name, f.type as field_type
        FROM reservation r
        JOIN field f ON r.field_id = f.id
        ORDER BY r.date DESC, r.time_slot ASC
    ''').fetchall()
    conn.close()
    return [dict(r) for r in rows]


def today_reservations(field_id=None):
    today = date.today().isoformat()
    conn = get_conn()
    if field_id:
        rows = conn.execute('''
            SELECT r.*, f.name as field_name, f.type as field_type
            FROM reservation r
            JOIN field f ON r.field_id = f.id
            WHERE r.date = ? AND r.field_id = ?
            ORDER BY r.time_slot ASC
        ''', (today, field_id)).fetchall()
    else:
        rows = conn.execute('''
            SELECT r.*, f.name as field_name, f.type as field_type
            FROM reservation r
            JOIN field f ON r.field_id = f.id
            WHERE r.date = ?
            ORDER BY r.time_slot ASC
        ''', (today,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_flight_log(member_name, aircraft_id, date_str, duration_min, weather):
    VALID_WEATHER = ('晴', '多云', '阴')
    if weather not in VALID_WEATHER:
        raise ValueError(f'天气必须是: {", ".join(VALID_WEATHER)}')
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        'INSERT INTO flight_log (member_name, aircraft_id, date, duration_min, weather) VALUES (?, ?, ?, ?, ?)',
        (member_name, aircraft_id, date_str, duration_min, weather)
    )
    conn.commit()
    lid = c.lastrowid
    conn.close()
    return lid


def list_flight_logs():
    conn = get_conn()
    rows = conn.execute('''
        SELECT fl.*, a.model_name as aircraft_model
        FROM flight_log fl
        JOIN aircraft a ON fl.aircraft_id = a.id
        ORDER BY fl.date DESC, fl.id DESC
    ''').fetchall()
    conn.close()
    return [dict(r) for r in rows]


def monthly_field_type_stats():
    today = date.today()
    month_start = today.replace(day=1).isoformat()
    conn = get_conn()
    rows = conn.execute('''
        SELECT f.type as field_type, COUNT(r.id) as reservation_count
        FROM field f
        LEFT JOIN reservation r ON f.id = r.field_id
        WHERE r.date >= ? OR r.id IS NULL
        GROUP BY f.type
        ORDER BY reservation_count DESC
    ''', (month_start,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
