import os
import asyncpg
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.filters import Command
from dotenv import load_dotenv
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram.types import BufferedInputFile

load_dotenv()
API_TOKEN = os.getenv("BOT_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL")
TZ_NAME = os.getenv("TIMEZONE", "Europe/Moscow")
TZ = ZoneInfo(TZ_NAME)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

edit_context_notes = {}
edit_context_tasks = {}
pending_state = {}
pending_task_text = {}

# --- Keyboards ---
def _labels():
    return {
        'ru': {
            'menu_notes': '🗒 Заметки', 'menu_tasks': '✅ Задачи', 'menu_planning': '🗓 Планирование', 'menu_habits': '💡 Привычки',
            'menu_finance': '📊 Финансы', 'menu_health': '🥗 Здоровье', 'menu_settings': '⚙️ Настройки', 'menu_help': '❓ Помощь',
            'back': '⬅️ Назад', 'cancel': '❌ Отмена',
            'add_note': '➕ Добавить заметку', 'list_notes': '📃 Список заметок', 'paged_notes': '📑 Список (страницы)', 'export_notes_csv': '⬇️ Экспорт Заметки CSV',
            'add_task': '➕ Добавить задачу', 'list_tasks': '📋 Список задач', 'tasks_today': '📅 Задачи на сегодня', 'paged_tasks': '📑 Задачи (страницы)', 'export_tasks_csv': '⬇️ Экспорт Задачи CSV',
            'add_event': '➕ Добавить событие', 'upcoming_events': '🗒 Ближайшие события', 'events_today': '📅 События сегодня',
            'add_habit': '➕ Добавить привычку', 'mark_today': '✅ Отметить сегодня', 'progress': '📈 Прогресс',
            'add_txn': '➕ Добавить операцию', 'summary': '📊 Сводка', 'recent': '🧾 Последние операции', 'by_category': '📈 По категориям', 'export_finance_csv': '⬇️ Экспорт Финансы CSV',
            'water_plus': '💧 +250 мл воды', 'food_log': '🍽 Лог еды (ккал)', 'sleep': '😴 Сон (часы)', 'sport': '🏃 Спорт (мин)', 'health_today': '📋 Итоги за сегодня', 'export_health_csv': '⬇️ Экспорт Здоровье CSV',
            'settings_tz': '🌍 Часовой пояс', 'settings_df': '📅 Формат даты', 'settings_lang': '🗣 Язык',
            # inline labels
            'edit': '✏️ Редактировать', 'delete': '🗑 Удалить', 'deadline': '🕒 Дедлайн', 'change_time': '🕒 Изменить время',
            'confirm': '✅ Подтвердить', 'abort': '❌ Отмена', 'done': '✅ Готово', 'pending': '↩️ В работу',
            'prev': '◀️ Пред', 'next': 'След ▶️',
        },
        'en': {
            'menu_notes': '🗒 Notes', 'menu_tasks': '✅ Tasks', 'menu_planning': '🗓 Planning', 'menu_habits': '💡 Habits',
            'menu_finance': '📊 Finance', 'menu_health': '🥗 Health', 'menu_settings': '⚙️ Settings', 'menu_help': '❓ Help',
            'back': '⬅️ Back', 'cancel': '❌ Cancel',
            'add_note': '➕ Add note', 'list_notes': '📃 Notes list', 'paged_notes': '📑 Notes (pages)', 'export_notes_csv': '⬇️ Export Notes CSV',
            'add_task': '➕ Add task', 'list_tasks': '📋 Tasks list', 'tasks_today': '📅 Tasks today', 'paged_tasks': '📑 Tasks (pages)', 'export_tasks_csv': '⬇️ Export Tasks CSV',
            'add_event': '➕ Add event', 'upcoming_events': '🗒 Upcoming', 'events_today': '📅 Events today',
            'add_habit': '➕ Add habit', 'mark_today': '✅ Mark today', 'progress': '📈 Progress',
            'add_txn': '➕ Add transaction', 'summary': '📊 Summary', 'recent': '🧾 Recent', 'by_category': '📈 By category', 'export_finance_csv': '⬇️ Export Finance CSV',
            'water_plus': '💧 +250 ml water', 'food_log': '🍽 Food (kcal)', 'sleep': '😴 Sleep (hrs)', 'sport': '🏃 Sport (min)', 'health_today': '📋 Today summary', 'export_health_csv': '⬇️ Export Health CSV',
            'settings_tz': '🌍 Timezone', 'settings_df': '📅 Date format', 'settings_lang': '🗣 Language',
            'edit': '✏️ Edit', 'delete': '🗑 Delete', 'deadline': '🕒 Deadline', 'change_time': '🕒 Change time',
            'confirm': '✅ Confirm', 'abort': '❌ Cancel', 'done': '✅ Done', 'pending': '↩️ Pending',
            'prev': '◀️ Prev', 'next': 'Next ▶️',
        }
    }

async def get_lang(user_id):
    row = await get_user_settings(user_id)
    return (row["language"] if row and "language" in row else None) or "ru"

def L(lang, key):
    return _labels().get(lang, _labels()['ru']).get(key, key)

async def main_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'menu_notes')), KeyboardButton(text=L(lang,'menu_tasks'))],
            [KeyboardButton(text=L(lang,'menu_planning')), KeyboardButton(text=L(lang,'menu_habits'))],
            [KeyboardButton(text=L(lang,'menu_finance')), KeyboardButton(text=L(lang,'menu_health'))],
            [KeyboardButton(text=L(lang,'menu_settings')), KeyboardButton(text=L(lang,'menu_help'))],
        ],
        resize_keyboard=True
    )

async def notes_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'add_note'))],
            [KeyboardButton(text=L(lang,'list_notes')), KeyboardButton(text=L(lang,'paged_notes'))],
            [KeyboardButton(text=L(lang,'export_notes_csv'))],
            [KeyboardButton(text=L(lang,'back')), KeyboardButton(text=L(lang,'cancel'))],
        ],
        resize_keyboard=True
    )

async def tasks_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'add_task'))],
            [KeyboardButton(text=L(lang,'list_tasks')), KeyboardButton(text=L(lang,'tasks_today'))],
            [KeyboardButton(text=L(lang,'paged_tasks')), KeyboardButton(text=L(lang,'export_tasks_csv'))],
            [KeyboardButton(text=L(lang,'back')), KeyboardButton(text=L(lang,'cancel'))],
        ],
        resize_keyboard=True
    )

async def planning_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'add_event'))],
            [KeyboardButton(text=L(lang,'upcoming_events')), KeyboardButton(text=L(lang,'events_today'))],
            [KeyboardButton(text=L(lang,'back')), KeyboardButton(text=L(lang,'cancel'))],
        ],
        resize_keyboard=True
    )

async def habits_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'add_habit'))],
            [KeyboardButton(text=L(lang,'mark_today'))],
            [KeyboardButton(text=L(lang,'progress'))],
            [KeyboardButton(text=L(lang,'back')), KeyboardButton(text=L(lang,'cancel'))],
        ],
        resize_keyboard=True
    )

async def finance_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'add_txn'))],
            [KeyboardButton(text=L(lang,'summary')), KeyboardButton(text=L(lang,'recent'))],
            [KeyboardButton(text=L(lang,'by_category')), KeyboardButton(text=L(lang,'export_finance_csv'))],
            [KeyboardButton(text=L(lang,'back')), KeyboardButton(text=L(lang,'cancel'))],
        ],
        resize_keyboard=True
    )

async def health_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'water_plus')), KeyboardButton(text=L(lang,'food_log'))],
            [KeyboardButton(text=L(lang,'sleep')), KeyboardButton(text=L(lang,'sport'))],
            [KeyboardButton(text=L(lang,'health_today')), KeyboardButton(text=L(lang,'export_health_csv'))],
            [KeyboardButton(text=L(lang,'back')), KeyboardButton(text=L(lang,'cancel'))],
        ],
        resize_keyboard=True
    )

async def settings_menu_kb_for(user_id: int):
    lang = await get_lang(user_id)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=L(lang,'settings_tz')), KeyboardButton(text=L(lang,'settings_df'))],
            [KeyboardButton(text=L(lang,'settings_lang'))],
            [KeyboardButton(text=L(lang,'back'))],
        ],
        resize_keyboard=True
    )

# --- DB ---
async def create_db():
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS notes (
        id SERIAL PRIMARY KEY,
        user_id BIGINT,
        text TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    );
    """)
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id SERIAL PRIMARY KEY,
        user_id BIGINT,
        text TEXT,
        due_date TIMESTAMP,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    );
    """)
    # Safe alters for reminders flags
    await conn.execute("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS notified BOOLEAN DEFAULT FALSE")
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id SERIAL PRIMARY KEY,
        user_id BIGINT,
        title TEXT,
        start_at TIMESTAMP,
        end_at TIMESTAMP,
        location TEXT,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    );
    """)
    await conn.execute("ALTER TABLE events ADD COLUMN IF NOT EXISTS notified BOOLEAN DEFAULT FALSE")
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS habits (
        id SERIAL PRIMARY KEY,
        user_id BIGINT,
        name TEXT,
        target_per_day INT DEFAULT 1,
        created_at TIMESTAMP,
        updated_at TIMESTAMP
    );
    """)
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS habit_logs (
        id SERIAL PRIMARY KEY,
        habit_id INT REFERENCES habits(id) ON DELETE CASCADE,
        user_id BIGINT,
        logged_at DATE,
        count INT DEFAULT 1
    );
    """)
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id SERIAL PRIMARY KEY,
        user_id BIGINT,
        type TEXT,
        amount NUMERIC,
        category TEXT,
        note TEXT,
        created_at TIMESTAMP
    );
    """)
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS health_logs (
        id SERIAL PRIMARY KEY,
        user_id BIGINT,
        date DATE,
        water_ml INT DEFAULT 0,
        calories INT DEFAULT 0,
        sleep_hours NUMERIC,
        sport_minutes INT DEFAULT 0,
        updated_at TIMESTAMP
    );
    """)
    await conn.execute("""
    CREATE TABLE IF NOT EXISTS user_settings (
        user_id BIGINT PRIMARY KEY,
        timezone TEXT,
        date_format TEXT,
        language TEXT
    );
    """)
    await conn.close()

# --- Utils (time formatting) ---
def fmt_dt(dt: datetime | None) -> str:
    if not dt:
        return "-"
    try:
        # treat stored naive as local
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TZ)
        return dt.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(dt)

async def get_user_settings(user_id):
    conn = await asyncpg.connect(DATABASE_URL)
    row = await conn.fetchrow("SELECT timezone, date_format, language FROM user_settings WHERE user_id=$1", user_id)
    await conn.close()
    return row

def tz_from_settings(row):
    try:
        name = row["timezone"] if row and row.get("timezone") else TZ_NAME
        return ZoneInfo(name)
    except Exception:
        return TZ

def fmt_for_user(user_id, dt: datetime | None, settings_row=None) -> str:
    if not dt:
        return "-"
    row = settings_row
    fmt = (row.get("date_format") if row and row.get("date_format") else "%d.%m.%Y %H:%M") if isinstance(row, dict) else (row["date_format"] if row else "%d.%m.%Y %H:%M")
    tz = tz_from_settings(row if isinstance(row, dict) else row)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.strftime(fmt)

async def set_user_timezone(user_id, tz_name: str):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute("INSERT INTO user_settings (user_id, timezone) VALUES ($1,$2) ON CONFLICT (user_id) DO UPDATE SET timezone=$2", user_id, tz_name)
    await conn.close()

async def set_user_date_format(user_id, fmt: str):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute("INSERT INTO user_settings (user_id, date_format) VALUES ($1,$2) ON CONFLICT (user_id) DO UPDATE SET date_format=$2", user_id, fmt)
    await conn.close()

async def set_user_language(user_id, lang: str):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute("INSERT INTO user_settings (user_id, language) VALUES ($1,$2) ON CONFLICT (user_id) DO UPDATE SET language=$2", user_id, lang)
    await conn.close()

# --- I18N ---
TRANSLATIONS = {
    'ru': {
        'greet': "Привет! Я твой помощник для заметок и задач 📝\n\nВыбирай действия через меню ниже. Команды тоже работают, но не обязательны.",
        'help': "Я помогу управлять заметками и задачами. Используй кнопки:\n\n— 🗒 Заметки → добавить или посмотреть заметки\n— ✅ Задачи → добавить или посмотреть задачи\n— 🗓 Планирование, 💡 Привычки, 📊 Финансы, 🥗 Здоровье\n\nКоманды для справки: /addnote, /notes, /addtask, /tasks",
        'notes_section': "Раздел Заметок:",
        'tasks_section': "Раздел Задач:",
        'planning_section': "Раздел Планирования:",
        'habits_section': "Раздел Привычек:",
        'finance_section': "Раздел Финансов:",
        'health_section': "Раздел Здоровья:",
        'main_menu': "Главное меню:",
        'enter_note_text': "✏️ Введи текст заметки:",
        'no_notes': "📭 У тебя пока нет заметок.",
        'note_added': "✅ Заметка добавлена!",
        'no_tasks': "Сегодня задач нет.",
        'no_events': "Сегодня событий нет.",
        'cancelled': "Отменено.",
        'settings_section': "Раздел Настройки:",
        'ask_lang': "Выбери язык / Choose language",
        'lang_set_ru': "Язык: русский",
        'lang_set_en': "Language set: English",
    },
    'en': {
        'greet': "Hi! I'm your notes and tasks assistant 📝\n\nUse the menu below. Commands also work but are optional.",
        'help': "I help with notes and tasks. Use the buttons:\n\n— 🗒 Notes → add or view notes\n— ✅ Tasks → add or view tasks\n— 🗓 Planning, 💡 Habits, 📊 Finance, 🥗 Health\n\nCommands: /addnote, /notes, /addtask, /tasks",
        'notes_section': "Notes:",
        'tasks_section': "Tasks:",
        'planning_section': "Planning:",
        'habits_section': "Habits:",
        'finance_section': "Finance:",
        'health_section': "Health:",
        'main_menu': "Main menu:",
        'enter_note_text': "✏️ Enter note text:",
        'no_notes': "📭 You have no notes yet.",
        'note_added': "✅ Note added!",
        'no_tasks': "No tasks for today.",
        'no_events': "No events today.",
        'cancelled': "Cancelled.",
        'settings_section': "Settings:",
        'ask_lang': "Choose language / Выбери язык",
        'lang_set_ru': "Language set: Russian",
        'lang_set_en': "Language set: English",
    }
}

async def t(user_id, key):
    row = await get_user_settings(user_id)
    lang = (row["language"] if row and "language" in row else None) or "ru"
    return TRANSLATIONS.get(lang, TRANSLATIONS['ru']).get(key, key)

# --- Notes functions ---
async def add_note(user_id, text):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute(
        "INSERT INTO notes (user_id, text, created_at, updated_at) VALUES ($1,$2,$3,$3)",
        user_id, text, datetime.now()
    )
    await conn.close()

async def get_notes(user_id):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT id, text FROM notes WHERE user_id=$1 ORDER BY id", user_id)
    await conn.close()
    return rows

async def update_note(user_id, note_id, new_text):
    conn = await asyncpg.connect(DATABASE_URL)
    result = await conn.execute(
        "UPDATE notes SET text=$1, updated_at=$2 WHERE id=$3 AND user_id=$4",
        new_text, datetime.now(), note_id, user_id
    )
    await conn.close()
    return result

async def delete_note(user_id, note_id):
    conn = await asyncpg.connect(DATABASE_URL)
    result = await conn.execute(
        "DELETE FROM notes WHERE id=$1 AND user_id=$2", note_id, user_id
    )
    await conn.close()
    return result

@dp.message(lambda m: m.text in ("⬇️ Экспорт Заметки CSV", "⬇️ Export Notes CSV"))
async def export_notes_csv(message: types.Message):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT id, text, created_at, updated_at FROM notes WHERE user_id=$1 ORDER BY id", message.from_user.id)
    await conn.close()
    import csv, io
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id","text","created_at","updated_at"])
    for r in rows:
        writer.writerow([r['id'], r['text'], r['created_at'], r['updated_at']])
    data = buf.getvalue().encode('utf-8')
    file = BufferedInputFile(data, filename='notes.csv')
    await message.answer_document(file, caption="Экспорт заметок")

# --- Tasks functions ---
async def add_task(user_id, text, due_date):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute(
        "INSERT INTO tasks (user_id, text, due_date, created_at, updated_at) VALUES ($1,$2,$3,$4,$4)",
        user_id, text, due_date, datetime.now()
    )
    await conn.close()

async def get_tasks(user_id):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch(
        "SELECT id, text, due_date, status FROM tasks WHERE user_id=$1 ORDER BY due_date", user_id
    )
    await conn.close()
    return rows

async def get_tasks_today(user_id):
    from datetime import date
    today = date.today()
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch(
        "SELECT id, text, due_date, status FROM tasks WHERE user_id=$1 AND DATE(due_date)=$2 ORDER BY due_date",
        user_id, today
    )
    await conn.close()
    return rows

async def update_task(user_id, task_id, new_text=None, new_status=None, new_due=None):
    conn = await asyncpg.connect(DATABASE_URL)
    query_parts = []
    params = []
    i = 1
    if new_text:
        query_parts.append(f"text=${i}"); params.append(new_text); i+=1
    if new_status:
        query_parts.append(f"status=${i}"); params.append(new_status); i+=1
    if new_due:
        query_parts.append(f"due_date=${i}"); params.append(new_due); i+=1
    params.extend([datetime.now(), task_id, user_id])
    query = f"UPDATE tasks SET {', '.join(query_parts)}, updated_at=${i} WHERE id=${i+1} AND user_id=${i+2}"
    await conn.execute(query, *params)
    await conn.close()

async def delete_task(user_id, task_id):
    conn = await asyncpg.connect(DATABASE_URL)
    result = await conn.execute(
        "DELETE FROM tasks WHERE id=$1 AND user_id=$2", task_id, user_id
    )
    await conn.close()
    return result

# --- Planning functions ---
async def add_event(user_id, title, start_at, end_at=None, location=None):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute(
        "INSERT INTO events (user_id, title, start_at, end_at, location, created_at, updated_at) VALUES ($1,$2,$3,$4,$5,$6,$6)",
        user_id, title, start_at, end_at, location, datetime.now()
    )
    await conn.close()

async def get_upcoming_events(user_id, limit=5):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch(
        "SELECT id, title, start_at, end_at, location FROM events WHERE user_id=$1 AND start_at >= $2 ORDER BY start_at LIMIT $3",
        user_id, datetime.now(), limit
    )
    await conn.close()
    return rows

async def get_events_today(user_id):
    from datetime import date
    today = date.today()
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch(
        "SELECT id, title, start_at, end_at, location FROM events WHERE user_id=$1 AND DATE(start_at)=$2 ORDER BY start_at",
        user_id, today
    )
    await conn.close()
    return rows

# --- Habits functions ---
async def add_habit(user_id, name, target_per_day=1):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute(
        "INSERT INTO habits (user_id, name, target_per_day, created_at, updated_at) VALUES ($1,$2,$3,$4,$4)",
        user_id, name, target_per_day, datetime.now()
    )
    await conn.close()

async def get_habits(user_id):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT id, name, target_per_day FROM habits WHERE user_id=$1 ORDER BY id", user_id)
    await conn.close()
    return rows

async def log_habit_today(user_id, habit_id, inc=1):
    from datetime import date
    today = date.today()
    conn = await asyncpg.connect(DATABASE_URL)
    existing = await conn.fetchrow("SELECT id, count FROM habit_logs WHERE user_id=$1 AND habit_id=$2 AND logged_at=$3", user_id, habit_id, today)
    if existing:
        await conn.execute("UPDATE habit_logs SET count=count+$1 WHERE id=$2", inc, existing["id"])
    else:
        await conn.execute("INSERT INTO habit_logs (habit_id, user_id, logged_at, count) VALUES ($1,$2,$3,$4)", habit_id, user_id, today, inc)
    await conn.close()

async def get_habits_progress_today(user_id):
    from datetime import date
    today = date.today()
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch(
        """
        SELECT h.id, h.name, h.target_per_day, COALESCE(l.count, 0) AS done
        FROM habits h
        LEFT JOIN habit_logs l ON l.habit_id=h.id AND l.user_id=h.user_id AND l.logged_at=$2
        WHERE h.user_id=$1
        ORDER BY h.id
        """,
        user_id, today
    )
    await conn.close()
    return rows

# --- Finance functions ---
async def add_transaction(user_id, ttype, amount, category, note=None):
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute(
        "INSERT INTO transactions (user_id, type, amount, category, note, created_at) VALUES ($1,$2,$3,$4,$5,$6)",
        user_id, ttype, amount, category, note, datetime.now()
    )
    await conn.close()

async def get_recent_transactions(user_id, limit=5):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT id, type, amount, category, note, created_at FROM transactions WHERE user_id=$1 ORDER BY created_at DESC LIMIT $2", user_id, limit)
    await conn.close()
    return rows

async def get_finance_summary(user_id):
    from datetime import date
    today = date.today()
    first_day = today.replace(day=1)
    conn = await asyncpg.connect(DATABASE_URL)
    month_rows = await conn.fetch("SELECT type, SUM(amount)::float AS sum FROM transactions WHERE user_id=$1 AND created_at >= $2 GROUP BY type", user_id, first_day)
    today_rows = await conn.fetch("SELECT type, SUM(amount)::float AS sum FROM transactions WHERE user_id=$1 AND DATE(created_at)=$2 GROUP BY type", user_id, today)
    await conn.close()
    def to_dict(rows):
        d = {"income": 0.0, "expense": 0.0}
        for r in rows:
            d[r["type"]] = float(r["sum"] or 0)
        return d
    return to_dict(month_rows), to_dict(today_rows)

# --- Health functions ---
async def upsert_health_today(user_id, water_delta=0, calories_delta=0, sleep_hours=None, sport_minutes_delta=0):
    from datetime import date
    today = date.today()
    conn = await asyncpg.connect(DATABASE_URL)
    row = await conn.fetchrow("SELECT id, water_ml, calories, sleep_hours, sport_minutes FROM health_logs WHERE user_id=$1 AND date=$2", user_id, today)
    if row:
        new_water = (row["water_ml"] or 0) + water_delta
        new_cal = (row["calories"] or 0) + calories_delta
        new_sleep = sleep_hours if sleep_hours is not None else row["sleep_hours"]
        new_sport = (row["sport_minutes"] or 0) + sport_minutes_delta
        await conn.execute(
            "UPDATE health_logs SET water_ml=$1, calories=$2, sleep_hours=$3, sport_minutes=$4, updated_at=$5 WHERE id=$6",
            new_water, new_cal, new_sleep, new_sport, datetime.now(), row["id"]
        )
    else:
        await conn.execute(
            "INSERT INTO health_logs (user_id, date, water_ml, calories, sleep_hours, sport_minutes, updated_at) VALUES ($1,$2,$3,$4,$5,$6,$7)",
            user_id, today, max(0, water_delta), max(0, calories_delta), sleep_hours, max(0, sport_minutes_delta), datetime.now()
        )
    await conn.close()

async def get_health_today(user_id):
    from datetime import date
    today = date.today()
    conn = await asyncpg.connect(DATABASE_URL)
    row = await conn.fetchrow("SELECT water_ml, calories, sleep_hours, sport_minutes FROM health_logs WHERE user_id=$1 AND date=$2", user_id, today)
    await conn.close()
    return row

# --- Handlers ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(await t(message.from_user.id, 'greet'), reply_markup=await main_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("❓ Помощь", "❓ Help"))
async def show_help(message: types.Message):
    await message.answer(await t(message.from_user.id, 'help'), reply_markup=await main_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("🗒 Заметки", "🗒 Notes"))
async def menu_notes(message: types.Message):
    await message.answer(await t(message.from_user.id, 'notes_section'), reply_markup=await notes_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("✅ Задачи", "✅ Tasks"))
async def menu_tasks(message: types.Message):
    await message.answer(await t(message.from_user.id, 'tasks_section'), reply_markup=await tasks_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("⬅️ Назад", "⬅️ Back"))
async def back_to_main(message: types.Message):
    await message.answer(await t(message.from_user.id, 'main_menu'), reply_markup=await main_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("🗓 Планирование", "🗓 Planning"))
async def menu_planning(message: types.Message):
    await message.answer(await t(message.from_user.id, 'planning_section'), reply_markup=await planning_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("💡 Привычки", "💡 Habits"))
async def menu_habits(message: types.Message):
    await message.answer(await t(message.from_user.id, 'habits_section'), reply_markup=await habits_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("📊 Финансы", "📊 Finance"))
async def menu_finance(message: types.Message):
    await message.answer(await t(message.from_user.id, 'finance_section'), reply_markup=await finance_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("🥗 Здоровье", "🥗 Health"))
async def menu_health(message: types.Message):
    await message.answer(await t(message.from_user.id, 'health_section'), reply_markup=await health_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("⚙️ Настройки", "⚙️ Settings"))
async def menu_settings(message: types.Message):
    await message.answer(await t(message.from_user.id, 'settings_section'), reply_markup=await settings_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("🗣 Язык", "🗣 Language"))
async def settings_language(message: types.Message):
    kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Русский"), KeyboardButton(text="English")],[KeyboardButton(text="⬅️ Назад")]], resize_keyboard=True)
    await message.answer(await t(message.from_user.id, 'ask_lang'), reply_markup=kb)

@dp.message(lambda m: m.text in ("Русский", "English"))
async def set_language_choice(message: types.Message):
    lang = 'ru' if message.text == 'Русский' else 'en'
    await set_user_language(message.from_user.id, lang)
    await message.answer((await t(message.from_user.id, 'lang_set_ru')) if lang=='ru' else (await t(message.from_user.id, 'lang_set_en')), reply_markup=await main_menu_kb_for(message.from_user.id))

@dp.message(lambda m: m.text in ("➕ Добавить заметку", "➕ Add note"))
async def add_note_flow(message: types.Message):
    pending_state[message.from_user.id] = "add_note"
    await message.answer(await t(message.from_user.id, 'enter_note_text'))

@dp.message(lambda m: m.text in ("📃 Список заметок", "📃 Notes list"))
async def list_notes_flow(message: types.Message):
    # Reuse the command handler logic
    await cmd_list_notes(message)

@dp.message(lambda m: m.text in ("📑 Список (страницы)", "📑 Notes (pages)"))
async def list_notes_paged(message: types.Message):
    await show_notes_page(message, page=0)

async def get_notes_page(user_id, page=0, page_size=5):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT id, text FROM notes WHERE user_id=$1 ORDER BY id LIMIT $2 OFFSET $3", user_id, page_size, page*page_size)
    total = await conn.fetchval("SELECT COUNT(*) FROM notes WHERE user_id=$1", user_id)
    await conn.close()
    return rows, total

async def show_notes_page(message: types.Message, page=0):
    rows, total = await get_notes_page(message.from_user.id, page)
    if not rows:
        await message.answer(await t(message.from_user.id, 'no_notes'))
        return
    start = page*5 + 1
    lines = [f"{r['id']}. {r['text']}" for r in rows]
    nav = []
    if page>0:
        nav.append(InlineKeyboardButton(text=L(await get_lang(message.from_user.id),'prev'), callback_data=f"notes_page:{page-1}"))
    if (page+1)*5 < total:
        nav.append(InlineKeyboardButton(text=L(await get_lang(message.from_user.id),'next'), callback_data=f"notes_page:{page+1}"))
    kb = InlineKeyboardMarkup(inline_keyboard=[nav] if nav else [])
    await message.answer("\n".join(lines), reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("notes_page:"))
async def cb_notes_page(callback: types.CallbackQuery):
    page = int(callback.data.split(":")[1])
    await show_notes_page(callback.message, page)
    await callback.answer()

async def add_task_flow(message: types.Message):
    pending_state[message.from_user.id] = "add_task_text"
    await message.answer("✏️ Введи текст задачи:")

@dp.message(lambda m: m.text in ("⬇️ Экспорт Финансы CSV", "⬇️ Export Finance CSV"))
async def export_finance_csv(message: types.Message):
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT id, type, amount, category, note, created_at FROM transactions WHERE user_id=$1 ORDER BY created_at DESC", message.from_user.id)
    await conn.close()
    import csv, io
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id","type","amount","category","note","created_at"])
    for r in rows:
        writer.writerow([r['id'], r['type'], float(r['amount']), r['category'], r['note'] or '', r['created_at']])
    data = buf.getvalue().encode('utf-8')
    file = BufferedInputFile(data, filename='finance.csv')
    await message.answer_document(file, caption="Экспорт финансов")

# (Removed erroneous duplicate and placeholder block that caused IndentationError)

@dp.message(lambda m: m.text in ("📈 По категориям", "📈 By category"))
async def finance_by_category_flow(message: types.Message):
    from datetime import date
    today = date.today()
    first_day = today.replace(day=1)
    conn = await asyncpg.connect(DATABASE_URL)
    rows = await conn.fetch("SELECT category, type, SUM(amount)::float AS sum FROM transactions WHERE user_id=$1 AND created_at >= $2 GROUP BY category, type ORDER BY category", message.from_user.id, first_day)
    await conn.close()
    if not rows:
        await message.answer("Нет операций за месяц.")
        return
    by_cat = {}
    for r in rows:
        cat = r['category'] or 'Без категории'
        by_cat.setdefault(cat, {'income': 0.0, 'expense': 0.0})
        by_cat[cat][r['type']] = float(r['sum'] or 0)
    lines = [f"{cat}: +{v['income']:.2f} / -{v['expense']:.2f} = {(v['income']-v['expense']):.2f}" for cat, v in by_cat.items()]
    await message.answer("Итоги по категориям (месяц):\n" + "\n".join(lines))

# --- Planning flows ---
@dp.message(lambda m: m.text in ("➕ Добавить событие", "➕ Add event"))
async def add_event_flow(message: types.Message):
    pending_state[message.from_user.id] = "add_event_title"
    await message.answer("📌 Введи название события:")

@dp.message(lambda m: m.text in ("🗒 Ближайшие события", "🗒 Upcoming"))
async def upcoming_events_flow(message: types.Message):
    events = await get_upcoming_events(message.from_user.id)
    if not events:
        await message.answer("📭 Ближайших событий нет.")
        return
    settings_row = await get_user_settings(message.from_user.id)
    lang = await get_lang(message.from_user.id)
    for e in events:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=L(lang,'change_time'), callback_data=f"time_event:{e['id']}"), InlineKeyboardButton(text=L(lang,'delete'), callback_data=f"del_event:{e['id']}")]])
        await message.answer(f"🗓 {e['id']}. {e['title']}\nНачало: {fmt_for_user(message.from_user.id, e['start_at'], settings_row)}\nКонец: {fmt_for_user(message.from_user.id, e['end_at'], settings_row)}\nМесто: {e['location'] or '-'}", reply_markup=kb)

@dp.message(lambda m: m.text in ("📅 События сегодня", "📅 Events today"))
async def events_today_flow(message: types.Message):
    events = await get_events_today(message.from_user.id)
    if not events:
        await message.answer(await t(message.from_user.id, 'no_events'))
        return
    lang = await get_lang(message.from_user.id)
    for e in events:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=L(lang,'change_time'), callback_data=f"time_event:{e['id']}"), InlineKeyboardButton(text=L(lang,'delete'), callback_data=f"del_event:{e['id']}")]])
        await message.answer(f"🗓 {e['id']}. {e['title']}\nНачало: {fmt_dt(e['start_at'])}\nКонец: {fmt_dt(e['end_at'])}\nМесто: {e['location'] or '-'}", reply_markup=kb)

# --- Habits flows ---
@dp.message(lambda m: m.text in ("➕ Добавить привычку", "➕ Add habit"))
async def add_habit_flow(message: types.Message):
    pending_state[message.from_user.id] = "add_habit_name"
    await message.answer("🆕 Введи название привычки:")

@dp.message(lambda m: m.text in ("✅ Отметить сегодня", "✅ Mark today"))
async def mark_habit_today_flow(message: types.Message):
    habits = await get_habits(message.from_user.id)
    if not habits:
        await message.answer("Пока нет привычек. Добавь новую.")
        return
    kb_rows = []
    for h in habits:
        kb_rows.append([InlineKeyboardButton(text=f"{h['name']} (🎯{h['target_per_day']})", callback_data=f"habit_done:{h['id']}")])
    await message.answer("Выбери, что выполнить сегодня:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))

@dp.message(lambda m: m.text in ("📈 Прогресс", "📈 Progress"))
async def habits_progress_flow(message: types.Message):
    rows = await get_habits_progress_today(message.from_user.id)
    if not rows:
        await message.answer("Пока нет привычек.")
        return
    lines = [f"{r['name']}: {r['done']}/{r['target_per_day']}" for r in rows]
    await message.answer("Сегодняшний прогресс:\n" + "\n".join(lines))

# --- Finance flows ---
@dp.message(lambda m: m.text in ("➕ Добавить операцию", "➕ Add transaction"))
async def add_transaction_flow(message: types.Message):
    pending_state[message.from_user.id] = "txn_type"
    await message.answer("Выбери тип: Доход или Расход")

@dp.message(lambda m: m.text in ("🧾 Последние операции", "🧾 Recent"))
async def recent_transactions_flow(message: types.Message):
    rows = await get_recent_transactions(message.from_user.id)
    if not rows:
        await message.answer("Операций пока нет.")
        return
    for r in rows:
        await message.answer(f"{r['created_at']:%Y-%m-%d %H:%M} • {r['type']} • {float(r['amount'])} • {r['category']}{' • ' + r['note'] if r['note'] else ''}")

@dp.message(lambda m: m.text in ("📊 Сводка", "📊 Summary"))
async def finance_summary_flow(message: types.Message):
    month, today = await get_finance_summary(message.from_user.id)
    await message.answer(
        "Сводка:\n"+
        f"Сегодня — Доход: {today['income']:.2f}, Расход: {today['expense']:.2f}, Баланс: {today['income']-today['expense']:.2f}\n"+
        f"Месяц — Доход: {month['income']:.2f}, Расход: {month['expense']:.2f}, Баланс: {month['income']-month['expense']:.2f}"
    )

# Health flows
@dp.message(lambda m: m.text in ("💧 +250 мл воды", "💧 +250 ml water"))
async def add_water_quick(message: types.Message):
    await upsert_health_today(message.from_user.id, water_delta=250)
    row = await get_health_today(message.from_user.id)
    await message.answer(f"💧 Вода сегодня: {row['water_ml'] if row and row['water_ml'] else 250} мл")

@dp.message(lambda m: m.text in ("🍽 Лог еды (ккал)", "🍽 Food (kcal)"))
async def log_food_flow(message: types.Message):
    pending_state[message.from_user.id] = "health_food"
    await message.answer("Укажи калории (число):")

@dp.message(lambda m: m.text in ("😴 Сон (часы)", "😴 Sleep (hrs)"))
async def log_sleep_flow(message: types.Message):
    pending_state[message.from_user.id] = "health_sleep"
    await message.answer("Сколько часов сна?")

@dp.message(lambda m: m.text in ("🏃 Спорт (мин)", "🏃 Sport (min)"))
async def log_sport_flow(message: types.Message):
    pending_state[message.from_user.id] = "health_sport"
    await message.answer("Сколько минут спорта?")

@dp.message(lambda m: m.text in ("📋 Итоги за сегодня", "📋 Today summary"))
async def health_summary_today(message: types.Message):
    row = await get_health_today(message.from_user.id)
    # If no row yet for today, show zeros to reflect daily reset
    water = (row['water_ml'] if row and row['water_ml'] is not None else 0)
    calories = (row['calories'] if row and row['calories'] is not None else 0)
    sleep = (row['sleep_hours'] if row and row['sleep_hours'] is not None else 0)
    sport = (row['sport_minutes'] if row and row['sport_minutes'] is not None else 0)
    await message.answer(
        f"Сегодня:\n💧 Вода: {water} мл\n🍽 Калории: {calories}\n😴 Сон: {sleep} ч\n🏃 Спорт: {sport} мин"
    )

@dp.message(lambda m: m.text in ("📅 Задачи на сегодня", "📅 Tasks today"))
async def list_tasks_today_flow(message: types.Message):
    tasks = await get_tasks_today(message.from_user.id)
    if not tasks:
        await message.answer(await t(message.from_user.id, 'no_tasks'))
        return
    for row in tasks:
        task_id, text, due, status = row["id"], row["text"], row["due_date"], row["status"]
        lang = await get_lang(message.from_user.id)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=(L(lang,'done') if status=="pending" else L(lang,'pending')), callback_data=f"toggle_task:{task_id}"),
             InlineKeyboardButton(text=L(lang,'edit'), callback_data=f"edit_task:{task_id}"),
             InlineKeyboardButton(text=L(lang,'delete'), callback_data=f"del_task:{task_id}")],
            [InlineKeyboardButton(text=L(lang,'deadline'), callback_data=f"due_task:{task_id}")]
        ])
        settings_row = await get_user_settings(message.from_user.id)
        await message.answer(f"📌 {task_id}. [{status}] {text}\nДедлайн: {fmt_for_user(message.from_user.id, due, settings_row)}", reply_markup=kb)

# Notes handlers
@dp.message(Command("addnote"))
async def cmd_add_note(message: types.Message):
    text = message.text.partition(" ")[2]
    if not text:
        await message.answer("❌ Напиши текст заметки после команды.")
        return
    await add_note(message.from_user.id, text)
    await message.answer(f"✅ Заметка добавлена: {text}")

@dp.message(Command("notes"))
async def cmd_list_notes(message: types.Message):
    notes = await get_notes(message.from_user.id)
    if not notes:
        await message.answer(await t(message.from_user.id, 'no_notes'))
        return
    lang = await get_lang(message.from_user.id)
    for row in notes:
        note_id, text = row["id"], row["text"]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=L(lang,'edit'), callback_data=f"edit_note:{note_id}"),
             InlineKeyboardButton(text=L(lang,'delete'), callback_data=f"del_note:{note_id}")]
        ])
        await message.answer(f"📝 {note_id}. {text}", reply_markup=kb)

# Tasks handlers
@dp.message(Command("addtask"))
async def cmd_add_task(message: types.Message):
    content = message.text.partition(" ")[2]
    if "|" not in content:
        await message.answer("❌ Используй формат: /addtask <текст> | <YYYY-MM-DD HH:MM>")
        return
    text, due_str = map(str.strip, content.split("|",1))
    try:
        due_date = datetime.strptime(due_str, "%Y-%m-%d %H:%M")
    except ValueError:
        await message.answer("❌ Дата неверного формата, используй YYYY-MM-DD HH:MM")
        return
    await add_task(message.from_user.id, text, due_date)
    await message.answer(f"✅ Задача добавлена: {text}, дедлайн: {due_str}")

@dp.message(Command("tasks"))
async def cmd_list_tasks(message: types.Message):
    tasks = await get_tasks(message.from_user.id)
    if not tasks:
        await message.answer("📭 У тебя пока нет задач.")
        return
    for row in tasks:
        task_id, text, due, status = row["id"], row["text"], row["due_date"], row["status"]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=("✅ Done" if status=="pending" else "↩️ Pending"), callback_data=f"toggle_task:{task_id}"),
             InlineKeyboardButton(text="✏️ Edit", callback_data=f"edit_task:{task_id}"),
             InlineKeyboardButton(text="🗑 Delete", callback_data=f"del_task:{task_id}")],
            [InlineKeyboardButton(text="🕒 Дедлайн", callback_data=f"due_task:{task_id}")]
        ])
        await message.answer(f"📌 {task_id}. [{status}] {text}\nДедлайн: {fmt_dt(due)}", reply_markup=kb)

# Callbacks for notes
@dp.callback_query(lambda c: c.data.startswith("edit_note:"))
async def cb_edit_note(callback: types.CallbackQuery):
    note_id = int(callback.data.split(":")[1])
    edit_context_notes[callback.from_user.id] = note_id
    lang = await get_lang(callback.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=L(lang,'abort'), callback_data="cancel_edit")]])
    await callback.message.answer(f"✏️ Введи новый текст для заметки {note_id}:", reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("del_note:"))
async def cb_del_note(callback: types.CallbackQuery):
    note_id = int(callback.data.split(":")[1])
    lang = await get_lang(callback.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=L(lang,'confirm'), callback_data=f"confirm_del_note:{note_id}"), InlineKeyboardButton(text=L(lang,'abort'), callback_data="abort_del")]])
    await callback.message.answer(f"Удалить заметку {note_id}?", reply_markup=kb)
    await callback.answer()

# Callbacks for tasks
@dp.callback_query(lambda c: c.data.startswith("toggle_task:"))
async def cb_toggle_task(callback: types.CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    tasks = await get_tasks(callback.from_user.id)
    task = next((t for t in tasks if t["id"]==task_id), None)
    if not task:
        await callback.answer("⚠️ Задача не найдена", show_alert=True)
        return
    new_status = "done" if task["status"]=="pending" else "pending"
    await update_task(callback.from_user.id, task_id, new_status=new_status)
    await callback.message.answer(f"✅ Статус задачи {task_id} изменен на {new_status}")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("edit_task:"))
async def cb_edit_task(callback: types.CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    edit_context_tasks[callback.from_user.id] = task_id
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_edit")]])
    await callback.message.answer(f"✏️ Введи новый текст для задачи {task_id}:", reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "cancel_edit")
async def cb_cancel_edit(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    edit_context_notes.pop(user_id, None)
    edit_context_tasks.pop(user_id, None)
    pending_state.pop(user_id, None)
    pending_task_text.pop(user_id, None)
    await callback.message.answer("Редактирование отменено.")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("due_task:"))
async def cb_due_task(callback: types.CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    pending_state[callback.from_user.id] = "edit_task_due"
    pending_task_text[callback.from_user.id] = task_id
    await callback.message.answer("⏰ Введи новый дедлайн (YYYY-MM-DD HH:MM) или 'Пропустить' чтобы убрать:", reply_markup=presets_kb("preset_due"))
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("time_event:"))
async def cb_time_event(callback: types.CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    pending_state[callback.from_user.id] = "edit_event_time_start"
    pending_task_text[callback.from_user.id] = event_id
    await callback.message.answer("⏰ Введи новое время начала (YYYY-MM-DD HH:MM):", reply_markup=presets_kb("preset_event"))
    await callback.answer()

def apply_preset(now: datetime, what: str):
    if what == 'plus1h':
        return now + timedelta(hours=1)
    elif what == 'today1800':
        return now.replace(hour=18, minute=0, second=0, microsecond=0)
    elif what == 'tomorrow0900':
        nxt = now + timedelta(days=1)
        return nxt.replace(hour=9, minute=0, second=0, microsecond=0)
    return now

def presets_kb(kind: str) -> InlineKeyboardMarkup:
    # kind: 'preset_due' or 'preset_event'
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="+1 час", callback_data=f"{kind}:plus1h"),
            InlineKeyboardButton(text="Сегодня 18:00", callback_data=f"{kind}:today1800"),
            InlineKeyboardButton(text="Завтра 09:00", callback_data=f"{kind}:tomorrow0900"),
        ]
    ])

@dp.callback_query(lambda c: c.data.startswith("preset_due:"))
async def cb_preset_due(callback: types.CallbackQuery):
    what = callback.data.split(":")[1]
    user_id = callback.from_user.id
    settings_row = await get_user_settings(user_id)
    tz = tz_from_settings(settings_row)
    now = datetime.now(tz)
    dt = apply_preset(now, what)
    # move to text handler path
    pending_state[user_id] = "edit_task_due"
    # we need a task_id already stored; if not, ignore
    await callback.message.answer(f"Дедлайн установлен: {dt.strftime('%Y-%m-%d %H:%M')} (можешь ввести другой)")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("preset_event:"))
async def cb_preset_event(callback: types.CallbackQuery):
    what = callback.data.split(":")[1]
    user_id = callback.from_user.id
    settings_row = await get_user_settings(user_id)
    tz = tz_from_settings(settings_row)
    now = datetime.now(tz)
    dt = apply_preset(now, what)
    pending_state[user_id] = "edit_event_time_start"
    await callback.message.answer(f"Время начала: {dt.strftime('%Y-%m-%d %H:%M')} (можешь ввести другое)")
    await callback.answer()

# Settings flows
@dp.message(lambda m: m.text in ("🌍 Часовой пояс", "🌍 Timezone"))
async def set_timezone_prompt(message: types.Message):
    await message.answer("Введи название часового пояса, например Europe/Moscow, Asia/Baku, UTC")
    pending_state[message.from_user.id] = "set_timezone"

@dp.message(lambda m: m.text in ("📅 Формат даты", "📅 Date format"))
async def set_dateformat_prompt(message: types.Message):
    await message.answer("Введи формат даты, напр. %d.%m.%Y %H:%M или %Y-%m-%d %H:%M")
    pending_state[message.from_user.id] = "set_dateformat"

@dp.callback_query(lambda c: c.data.startswith("del_event:"))
async def cb_del_event(callback: types.CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    lang = await get_lang(callback.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=L(lang,'confirm'), callback_data=f"confirm_del_event:{event_id}"), InlineKeyboardButton(text=L(lang,'abort'), callback_data="abort_del")]])
    await callback.message.answer(f"Удалить событие {event_id}?", reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("confirm_del_event:"))
async def cb_confirm_del_event(callback: types.CallbackQuery):
    event_id = int(callback.data.split(":")[1])
    conn = await asyncpg.connect(DATABASE_URL)
    await conn.execute("DELETE FROM events WHERE id=$1 AND user_id=$2", event_id, callback.from_user.id)
    await conn.close()
    await callback.message.answer(f"🗑 Событие {event_id} удалено.")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("del_task:"))
async def cb_del_task(callback: types.CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    lang = await get_lang(callback.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=L(lang,'confirm'), callback_data=f"confirm_del_task:{task_id}"), InlineKeyboardButton(text=L(lang,'abort'), callback_data="abort_del")]])
    await callback.message.answer(f"Удалить задачу {task_id}?", reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("confirm_del_note:"))
async def cb_confirm_del_note(callback: types.CallbackQuery):
    note_id = int(callback.data.split(":")[1])
    await delete_note(callback.from_user.id, note_id)
    await callback.message.answer(f"🗑 Заметка {note_id} удалена.")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("confirm_del_task:"))
async def cb_confirm_del_task(callback: types.CallbackQuery):
    task_id = int(callback.data.split(":")[1])
    await delete_task(callback.from_user.id, task_id)
    await callback.message.answer(f"🗑 Задача {task_id} удалена.")
    await callback.answer()

@dp.callback_query(lambda c: c.data == "abort_del")
async def cb_abort_del(callback: types.CallbackQuery):
    await callback.message.answer(await t(callback.from_user.id, 'cancelled'))
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("habit_done:"))
async def cb_habit_done(callback: types.CallbackQuery):
    habit_id = int(callback.data.split(":")[1])
    await log_habit_today(callback.from_user.id, habit_id, inc=1)
    await callback.message.answer("Отмечено! ✅")
    await callback.answer()

# Text handlers for edits
@dp.message()
async def process_edits_and_inputs(message: types.Message):
    user_id = message.from_user.id

    # Global cancel
    if message.text and message.text.strip() in ("❌ Отмена", "❌ Cancel"):
        st = pending_state.pop(user_id, None)
        pending_task_text.pop(user_id, None)
        # route back to relevant submenu
        if st and st.startswith("add_task"):
            await message.answer(await t(user_id, 'cancelled'), reply_markup=await tasks_menu_kb_for(user_id))
        elif st and st.startswith("add_event"):
            await message.answer(await t(user_id, 'cancelled'), reply_markup=await planning_menu_kb_for(user_id))
        elif st and st.startswith("add_habit"):
            await message.answer(await t(user_id, 'cancelled'), reply_markup=await habits_menu_kb_for(user_id))
        elif st and st.startswith("txn_"):
            await message.answer(await t(user_id, 'cancelled'), reply_markup=await finance_menu_kb_for(user_id))
        elif st and st.startswith("health_"):
            await message.answer(await t(user_id, 'cancelled'), reply_markup=await health_menu_kb_for(user_id))
        else:
            await message.answer(await t(user_id, 'cancelled'), reply_markup=await main_menu_kb_for(user_id))
        return

    # Handle conversational states from menus first
    state = pending_state.get(user_id)
    if state == "add_note":
        text = message.text.strip()
        if not text:
            await message.answer("❌ Текст не должен быть пустым. Введи текст заметки:")
            return
        await add_note(user_id, text)
        pending_state.pop(user_id, None)
        await message.answer("✅ Заметка добавлена!", reply_markup=await notes_menu_kb_for(user_id))
        return
    elif state == "add_task_text":
        text = message.text.strip()
        if not text:
            await message.answer("❌ Текст не должен быть пустым. Введи текст задачи:")
            return
        pending_task_text[user_id] = text
        pending_state[user_id] = "add_task_due"
        await message.answer("📅 Введи дедлайн в формате YYYY-MM-DD HH:MM:")
        return
    elif state == "add_task_due":
        due_str = message.text.strip()
        try:
            due_date = datetime.strptime(due_str, "%Y-%m-%d %H:%M")
        except ValueError:
            await message.answer("❌ Дата неверного формата, используй YYYY-MM-DD HH:MM:")
            return
        text = pending_task_text.pop(user_id, "")
        await add_task(user_id, text, due_date)
        pending_state.pop(user_id, None)
        await message.answer("✅ Задача добавлена!", reply_markup=await tasks_menu_kb_for(user_id))
        return
    elif state == "set_timezone":
        tz_name = message.text.strip()
        try:
            _ = ZoneInfo(tz_name)
        except Exception:
            await message.answer("Неверный часовой пояс. Пример: Europe/Moscow, Asia/Baku, UTC")
            return
        await set_user_timezone(user_id, tz_name)
        pending_state.pop(user_id, None)
        await message.answer("Часовой пояс обновлён.", reply_markup=await settings_menu_kb_for(user_id))
        return
    elif state == "set_dateformat":
        fmt = message.text.strip()
        try:
            _ = datetime.now().strftime(fmt)
        except Exception:
            await message.answer("Неверный формат даты. Пример: %d.%m.%Y %H:%M")
            return
        await set_user_date_format(user_id, fmt)
        pending_state.pop(user_id, None)
        await message.answer("Формат даты обновлён.", reply_markup=await settings_menu_kb_for(user_id))
        return
    elif state == "edit_task_due":
        raw = message.text.strip()
        task_id = pending_task_text.get(user_id)
        if raw.lower() == "пропустить":
            await update_task(user_id, task_id, new_due=None)
            pending_state.pop(user_id, None)
            pending_task_text.pop(user_id, None)
            await message.answer("🕒 Дедлайн удалён.", reply_markup=await tasks_menu_kb_for(user_id))
            return
        try:
            due_date = datetime.strptime(raw, "%Y-%m-%d %H:%M")
        except ValueError:
            await message.answer("❌ Формат даты неверен. Пример: 2025-09-13 18:30 или 'Пропустить'")
            return
        await update_task(user_id, task_id, new_due=due_date)
        pending_state.pop(user_id, None)
        pending_task_text.pop(user_id, None)
        await message.answer("✅ Дедлайн обновлён.", reply_markup=await tasks_menu_kb_for(user_id))
        return
    elif state == "edit_event_time_start":
        try:
            start_at = datetime.strptime(message.text.strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            await message.answer("❌ Формат даты неверен. Пример: 2025-09-13 18:30")
            return
        pending_task_text[user_id] = (pending_task_text.get(user_id), start_at)
        pending_state[user_id] = "edit_event_time_end"
        await message.answer("➡️ Введи новое время окончания (или 'Пропустить'):")
        return
    elif state == "edit_event_time_end":
        event_id, start_at = pending_task_text.get(user_id, (None, None))
        raw = message.text.strip()
        end_at = None
        if raw.lower() != "пропустить":
            try:
                end_at = datetime.strptime(raw, "%Y-%m-%d %H:%M")
            except ValueError:
                await message.answer("❌ Формат даты неверен. Пример: 2025-09-13 20:00 или 'Пропустить'")
                return
        # update event times
        conn = await asyncpg.connect(DATABASE_URL)
        await conn.execute("UPDATE events SET start_at=$1, end_at=$2, updated_at=$3 WHERE id=$4 AND user_id=$5", start_at, end_at, datetime.now(), event_id, user_id)
        await conn.close()
    elif state == "add_event_title":
        title = message.text.strip()
        if not title:
            await message.answer("Название не должно быть пустым. Введи название события:")
            return
        pending_task_text[user_id] = title  # reuse temp storage
        pending_state[user_id] = "add_event_start"
        await message.answer("⏰ Введи дату и время начала (YYYY-MM-DD HH:MM):")
        return
    elif state == "add_event_start":
        try:
            start_at = datetime.strptime(message.text.strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            await message.answer("❌ Формат даты неверен. Пример: 2025-09-13 18:30")
            return
        pending_task_text[user_id] = (pending_task_text.get(user_id, ""), start_at)
        pending_state[user_id] = "add_event_end"
        await message.answer("➡️ Введи дату и время окончания (или напиши 'Пропустить'):")
        return
    elif state == "add_event_end":
        title, start_at = pending_task_text.get(user_id, ("", None))
        text_val = message.text.strip()
        end_at = None
        if text_val.lower() != "пропустить":
            try:
                end_at = datetime.strptime(text_val, "%Y-%m-%d %H:%M")
            except ValueError:
                await message.answer("❌ Формат даты неверен. Пример: 2025-09-13 20:00 или 'Пропустить'")
                return
        await add_event(user_id, title, start_at, end_at)
        pending_state.pop(user_id, None)
        pending_task_text.pop(user_id, None)
        await message.answer("✅ Событие добавлено!", reply_markup=await planning_menu_kb_for(user_id))
        return
    elif state == "add_habit_name":
        name = message.text.strip()
        if not name:
            await message.answer("Название не должно быть пустым. Введи название привычки:")
            return
        pending_task_text[user_id] = name
        pending_state[user_id] = "add_habit_target"
        await message.answer("🎯 Введи ежедневную цель (число, по умолчанию 1):")
        return
    elif state == "add_habit_target":
        txt = message.text.strip()
        try:
            target = int(txt) if txt else 1
        except ValueError:
            await message.answer("Введи число, например 1, 2, 3...")
            return
        await add_habit(user_id, pending_task_text.pop(user_id), target)
        pending_state.pop(user_id, None)
        await message.answer("✅ Привычка добавлена!", reply_markup=await habits_menu_kb_for(user_id))
        return
    elif state == "txn_type":
        t = message.text.strip().lower()
        if t not in ("доход", "расход"):
            await message.answer("Выбери: Доход или Расход")
            return
        pending_task_text[user_id] = t
        pending_state[user_id] = "txn_amount"
        await message.answer("💵 Введи сумму (число):", reply_markup=ReplyKeyboardRemove())
        return
    elif state == "txn_amount":
        try:
            amount = float(message.text.strip().replace(",", "."))
        except ValueError:
            await message.answer("Введи корректную сумму, например 1250.50")
            return
        pending_task_text[user_id] = (pending_task_text.get(user_id), amount)
        pending_state[user_id] = "txn_category"
        await message.answer("🏷 Введи категорию (например, Продукты, Зарплата):")
        return
    elif state == "txn_category":
        prev_type, amount = pending_task_text.get(user_id, ("расход", 0.0))
        category = message.text.strip()
        pending_task_text[user_id] = (prev_type, amount, category)
        pending_state[user_id] = "txn_note"
        await message.answer("📝 Примечание (или 'Пропустить'):")
        return
    elif state == "txn_note":
        prev_type, amount, category = pending_task_text.get(user_id, ("расход", 0.0, ""))
        note = None if message.text.strip().lower() == "пропустить" else message.text.strip()
        await add_transaction(user_id, "income" if prev_type == "доход" else "expense", amount, category, note)
        pending_state.pop(user_id, None)
        pending_task_text.pop(user_id, None)
        await message.answer("✅ Операция добавлена!", reply_markup=await finance_menu_kb_for(user_id))
        return
    elif state == "health_food":
        try:
            kcal = int(float(message.text.strip()))
        except ValueError:
            await message.answer("Введи число (ккал)")
            return
        await upsert_health_today(user_id, calories_delta=kcal)
        pending_state.pop(user_id, None)
        await message.answer("🍽 Добавлено!", reply_markup=await health_menu_kb_for(user_id))
        return
    elif state == "health_sleep":
        try:
            hours = float(message.text.strip().replace(",", "."))
        except ValueError:
            await message.answer("Введи число часов, например 7.5")
            return
        await upsert_health_today(user_id, sleep_hours=hours)
        pending_state.pop(user_id, None)
        await message.answer("😴 Сохранено!", reply_markup=await health_menu_kb_for(user_id))
        return
    elif state == "health_sport":
        try:
            minutes = int(float(message.text.strip()))
        except ValueError:
            await message.answer("Введи число минут")
            return
        await upsert_health_today(user_id, sport_minutes_delta=minutes)
        pending_state.pop(user_id, None)
        await message.answer("🏃 Готово!", reply_markup=await health_menu_kb_for(user_id))
        return

    # Then handle edit contexts
    if user_id in edit_context_notes:
        note_id = edit_context_notes.pop(user_id)
        await update_note(user_id, note_id, message.text)
        await message.answer(f"✅ Заметка {note_id} обновлена: {message.text}")
        return
    if user_id in edit_context_tasks:
        task_id = edit_context_tasks.pop(user_id)
        await update_task(user_id, task_id, new_text=message.text)
        await message.answer(f"✅ Задача {task_id} обновлена: {message.text}")
        return

# --- Run bot ---
async def main():
    await create_db()
    # Scheduler for reminders
    scheduler = AsyncIOScheduler()
    async def notify_due():
        conn = await asyncpg.connect(DATABASE_URL)
        # Tasks due within next 10 minutes and not notified and pending
        tasks = await conn.fetch("SELECT id, user_id, text, due_date FROM tasks WHERE status='pending' AND notified=FALSE AND due_date IS NOT NULL AND due_date <= CURRENT_TIMESTAMP + INTERVAL '10 minutes' AND due_date >= CURRENT_TIMESTAMP")
        for t in tasks:
            try:
                await bot.send_message(t['user_id'], f"⏰ Скоро дедлайн задачи: {t['text']} — {t['due_date']}")
            except Exception:
                pass
            await conn.execute("UPDATE tasks SET notified=TRUE WHERE id=$1", t['id'])
        # Events starting within next 10 minutes
        events = await conn.fetch("SELECT id, user_id, title, start_at FROM events WHERE notified=FALSE AND start_at IS NOT NULL AND start_at <= CURRENT_TIMESTAMP + INTERVAL '10 minutes' AND start_at >= CURRENT_TIMESTAMP")
        for e in events:
            try:
                await bot.send_message(e['user_id'], f"📣 Скоро начнётся событие: {e['title']} — {e['start_at']}")
            except Exception:
                pass
            await conn.execute("UPDATE events SET notified=TRUE WHERE id=$1", e['id'])
        await conn.close()

    async def daily_rollover():
        """Reset per-day conversational state and ensure health rows for today exist for all users.
        Runs at server midnight (cron)."""
        # clear conversational daily state
        pending_state.clear()
        pending_task_text.clear()
        # ensure a fresh health row exists for all known users
        from datetime import date
        today = date.today()
        conn = await asyncpg.connect(DATABASE_URL)
        user_ids = await conn.fetch("SELECT DISTINCT user_id FROM user_settings")
        for u in user_ids:
            uid = u['user_id']
            exists = await conn.fetchval("SELECT 1 FROM health_logs WHERE user_id=$1 AND date=$2", uid, today)
            if not exists:
                await conn.execute(
                    "INSERT INTO health_logs (user_id, date, water_ml, calories, sleep_hours, sport_minutes, updated_at) VALUES ($1,$2,0,0,NULL,0,$3)",
                    uid, today, datetime.now()
                )
        await conn.close()

    async def user_local_rollover():
        """Ensure health row exists for each user for their local date (by timezone).
        This runs periodically to approximate per-user midnight without per-user cron."""
        conn = await asyncpg.connect(DATABASE_URL)
        rows = await conn.fetch("SELECT user_id, COALESCE(timezone, $1) AS tz FROM user_settings", TZ_NAME)
        for r in rows:
            uid = r['user_id']
            tzname = r['tz']
            try:
                tz = ZoneInfo(tzname)
            except Exception:
                tz = TZ
            local_today = datetime.now(tz).date()
            exists = await conn.fetchval("SELECT 1 FROM health_logs WHERE user_id=$1 AND date=$2", uid, local_today)
            if not exists:
                await conn.execute(
                    "INSERT INTO health_logs (user_id, date, water_ml, calories, sleep_hours, sport_minutes, updated_at) VALUES ($1,$2,0,0,NULL,0,$3)",
                    uid, local_today, datetime.now()
                )
        await conn.close()

    scheduler.add_job(notify_due, 'interval', minutes=1)
    scheduler.add_job(daily_rollover, 'cron', hour=0, minute=0)
    scheduler.add_job(user_local_rollover, 'interval', minutes=10)
    scheduler.start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
