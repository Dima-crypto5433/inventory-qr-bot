import sqlite3

DB_NAME = "inventory.db"


def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            model TEXT NOT NULL,
            serial_number TEXT NOT NULL,
            location TEXT NOT NULL,
            responsible TEXT NOT NULL
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM equipment")
    if cursor.fetchone()[0] == 0:
        sample_data = [
            ("Ноутбук", "Lenovo ThinkPad T14", "SN-LNV-88412", "Кабинет 101", "Иванов И.И. (Системный администратор)"),
            ("МФУ (Принтер)", "HP LaserJet Pro M428fdw", "SN-HP-99301", "Кабинет 204 (Бухгалтерия)", "Петрова А.С. (Бухгалтер)"),
            ("Монитор", "Dell UltraSharp U2422H", "SN-DEL-44109", "Кабинет 105", "Сидоров В.П. (Инженер)"),
        ]
        cursor.executemany(
            "INSERT INTO equipment (name, model, serial_number, location, responsible) VALUES (?, ?, ?, ?, ?)",
            sample_data
        )
    conn.commit()
    conn.close()


def add_equipment(name: str, model: str, serial_number: str, location: str, responsible: str) -> int:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO equipment (name, model, serial_number, location, responsible) VALUES (?, ?, ?, ?, ?)",
        (name, model, serial_number, location, responsible)
    )
    item_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return item_id


def get_equipment_by_id(item_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, model, serial_number, location, responsible FROM equipment WHERE id = ?", (item_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def get_all_equipment():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, model, location FROM equipment ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return rows


def update_equipment_field(item_id: int, field: str, value: str):
    allowed_fields = {"location", "responsible", "name", "model", "serial_number"}
    if field not in allowed_fields:
        return
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(f"UPDATE equipment SET {field} = ? WHERE id = ?", (value, item_id))
    conn.commit()
    conn.close()
