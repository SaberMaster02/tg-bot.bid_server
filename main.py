import asyncio
import sqlite3
import os
from datetime import datetime, date
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
import logging
from dotenv import load_dotenv



# Загружаем переменные окружения из .env файла
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Конфигурация (теперь токен берется из .env файла)
API_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = "2061960043"  # Замените на ваш ID
DEVELOPER_CHANNEL = "https://t.me/Development_tgBot_googleSheets"  # Замените на ссылку вашего канала
DEVELOPER_PROFILE = "https://t.me/Berserker_0_1"  # Замените на ссылку на ваш профиль

# Проверка наличия токена
if not API_TOKEN:
    logger.error("❌ BOT_TOKEN не найден в переменных окружения!")
    logger.error("Пожалуйста, создайте файл .env и добавьте BOT_TOKEN=ваш_токен")
    exit(1)

# Инициализация бота и диспетчера
bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Состояния для FSM
class ApplicationStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_project = State()
    waiting_for_contact = State()
    confirmation = State()

class BroadcastStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_media = State()
    confirmation = State()

class AdminDeleteStates(StatesGroup):
    waiting_for_app_id = State()

# Класс для работы с базой данных
class Database:
    def __init__(self, db_name='applications.db'):
        self.db_name = db_name
        self.init_db()
    
    def init_db(self):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER UNIQUE,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    registered_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    name TEXT,
                    project_description TEXT,
                    contact_profile TEXT,
                    status TEXT DEFAULT 'ожидание',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS bot_visits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    visit_date DATE,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            conn.commit()
    
    def add_user(self, user_id, username, first_name, last_name):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO users (user_id, username, first_name, last_name)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, username, first_name, last_name))
                conn.commit()
                return True
            except Exception as e:
                logger.error(f"Error adding user: {e}")
                return False
    
    def log_visit(self, user_id):
        today = date.today()
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO bot_visits (user_id, visit_date)
                    VALUES (?, ?)
                ''', (user_id, today))
                conn.commit()
                return True
            except Exception as e:
                logger.error(f"Error logging visit: {e}")
                return False
    
    def get_today_visits(self):
        today = date.today()
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT COUNT(DISTINCT user_id) FROM bot_visits 
                WHERE visit_date = ?
            ''', (today,))
            return cursor.fetchone()[0]
    
    def create_application(self, user_id, name, project_description, contact_profile):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO applications (user_id, name, project_description, contact_profile)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, name, project_description, contact_profile))
                conn.commit()
                return cursor.lastrowid
            except Exception as e:
                logger.error(f"Error creating application: {e}")
                return None
    
    def get_user_applications(self, user_id):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, name, project_description, contact_profile, status, created_at
                FROM applications
                WHERE user_id = ?
                ORDER BY created_at DESC
            ''', (user_id,))
            return cursor.fetchall()
    
    def get_application(self, application_id):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM applications WHERE id = ?
            ''', (application_id,))
            return cursor.fetchone()
    
    def delete_application(self, application_id):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM applications WHERE id = ?', (application_id,))
            conn.commit()
            return cursor.rowcount > 0
    
    def update_application_status(self, application_id, status):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE applications SET status = ? WHERE id = ?
            ''', (status, application_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def get_all_applications(self, status_filter=None):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            if status_filter == 'current':
                cursor.execute('''
                    SELECT * FROM applications 
                    WHERE status IN ('ожидание', 'в работе')
                    ORDER BY created_at DESC
                ''')
            elif status_filter == 'completed':
                cursor.execute('''
                    SELECT * FROM applications 
                    WHERE status = 'выполнена'
                    ORDER BY created_at DESC
                ''')
            else:
                cursor.execute('SELECT * FROM applications ORDER BY created_at DESC')
            return cursor.fetchall()
    
    def get_all_users(self):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT user_id FROM users')
            return [row[0] for row in cursor.fetchall()]

# Инициализация базы данных
db = Database()

# ==================== КЛАВИАТУРЫ ====================

def get_main_menu():
    """Главное меню пользователя"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="📝 Оставить заявку", 
        callback_data="create_application"
    )
    builder.button(
        text="📋 Мои заявки", 
        callback_data="my_applications"
    )
    builder.button(
        text="📢 Канал разработчика", 
        url=DEVELOPER_CHANNEL
    )
    builder.button(
        text="👨‍💻 Связь с разработчиком", 
        url=DEVELOPER_PROFILE
    )
    
    builder.adjust(1, 1, 2)
    return builder.as_markup()

def get_back_to_menu_button():
    """Кнопка возврата в главное меню"""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="⬅️ В главное меню", 
        callback_data="main_menu"
    )
    return builder.as_markup()

def get_back_to_applications_button():
    """Кнопка возврата к списку заявок"""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="⬅️ Назад к моим заявкам", 
        callback_data="my_applications"
    )
    return builder.as_markup()

def get_contact_confirmation():
    """Кнопки подтверждения контакта"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="✅ Да, все верно", 
        callback_data="confirm_contact"
    )
    builder.button(
        text="⬅️ Главное меню", 
        callback_data="main_menu"
    )
    
    builder.adjust(1, 1)
    return builder.as_markup()

def get_application_confirmation():
    """Кнопки подтверждения заявки"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="✅ Все правильно, подтвердить", 
        callback_data="submit_application"
    )
    builder.button(
        text="✏️ Редактировать", 
        callback_data="edit_application"
    )
    builder.button(
        text="⬅️ Главное меню", 
        callback_data="main_menu"
    )
    
    builder.adjust(1, 1, 1)
    return builder.as_markup()

def get_admin_menu():
    """Админ панель"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="📋 Все заявки", 
        callback_data="admin_applications"
    )
    builder.button(
        text="🗑️ Удалить заявку", 
        callback_data="admin_delete_app"
    )
    builder.button(
        text="📊 Посещаемость сегодня", 
        callback_data="admin_stats"
    )
    builder.button(
        text="📢 Сделать рассылку", 
        callback_data="admin_broadcast"
    )
    
    builder.adjust(1, 1, 1, 1)
    return builder.as_markup()

def get_admin_applications_menu():
    """Меню управления заявками админа"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="📝 Текущие заявки", 
        callback_data="admin_current_apps"
    )
    builder.button(
        text="✅ Отработанные заявки", 
        callback_data="admin_completed_apps"
    )
    builder.button(
        text="⬅️ Админ меню", 
        callback_data="admin_menu"
    )
    
    builder.adjust(1, 1, 1)
    return builder.as_markup()

def get_back_to_admin_menu():
    """Кнопка возврата в админ меню"""
    builder = InlineKeyboardBuilder()
    builder.button(
        text="⬅️ Админ меню", 
        callback_data="admin_menu"
    )
    return builder.as_markup()

def get_broadcast_text_keyboard():
    """Клавиатура после ввода текста для рассылки"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="📷 Добавить фото", 
        callback_data="add_photo"
    )
    builder.button(
        text="🎬 Добавить GIF", 
        callback_data="add_gif"
    )
    builder.button(
        text="📋 Предпросмотр", 
        callback_data="preview_broadcast"
    )
    builder.button(
        text="✅ Отправить без медиа", 
        callback_data="send_without_media"
    )
    builder.button(
        text="⬅️ Админ меню", 
        callback_data="admin_menu"
    )
    
    builder.adjust(2, 1, 1, 1)
    return builder.as_markup()

def get_broadcast_media_keyboard():
    """Клавиатура после добавления медиа"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="📋 Предпросмотр", 
        callback_data="preview_broadcast"
    )
    builder.button(
        text="🗑️ Удалить медиа", 
        callback_data="remove_media"
    )
    builder.button(
        text="✅ Отправить", 
        callback_data="confirm_broadcast"
    )
    builder.button(
        text="⬅️ Админ меню", 
        callback_data="admin_menu"
    )
    
    builder.adjust(1, 2, 1)
    return builder.as_markup()

def get_broadcast_preview_keyboard():
    """Клавиатура предпросмотра рассылки"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text="✅ Отправить", 
        callback_data="confirm_broadcast"
    )
    builder.button(
        text="✏️ Изменить текст", 
        callback_data="edit_broadcast_text"
    )
    builder.button(
        text="📷 Изменить медиа", 
        callback_data="edit_broadcast_media"
    )
    builder.button(
        text="❌ Отменить", 
        callback_data="admin_menu"
    )
    
    builder.adjust(1, 2, 1)
    return builder.as_markup()

def get_applications_list_buttons(applications):
    """Кнопки списка заявок для пользователя"""
    builder = InlineKeyboardBuilder()
    
    for app in applications:
        app_id = app[0]
        status = app[4]
        
        if status == 'ожидание':
            emoji = "🔴"
        elif status == 'в работе':
            emoji = "🟡"
        elif status == 'выполнена':
            emoji = "🟢"
        else:
            emoji = "⚪"
        
        builder.button(
            text=f"{emoji} Заявка #{app_id}", 
            callback_data=f"view_app_{app_id}"
        )
    
    builder.button(
        text="⬅️ Главное меню", 
        callback_data="main_menu"
    )
    
    builder.adjust(1)
    return builder.as_markup()

def get_admin_application_buttons(applications):
    """Кнопки управления заявками для админа"""
    builder = InlineKeyboardBuilder()
    
    for app in applications:
        app_id = app[0]
        status = app[5]
        
        if status == 'ожидание':
            builder.button(
                text=f"🔄 В работу #{app_id}", 
                callback_data=f"set_inwork_{app_id}"
            )
        elif status == 'в работе':
            builder.button(
                text=f"✅ Выполнена #{app_id}", 
                callback_data=f"set_completed_{app_id}"
            )
        else:
            builder.button(
                text=f"⏳ В ожидание #{app_id}", 
                callback_data=f"set_waiting_{app_id}"
            )
    
    builder.button(
        text="⬅️ Админ меню", 
        callback_data="admin_menu"
    )
    
    builder.adjust(1)
    return builder.as_markup()

def get_delete_application_confirmation(app_id):
    """Кнопки подтверждения удаления заявки админом"""
    builder = InlineKeyboardBuilder()
    
    builder.button(
        text=f"✅ Да, удалить заявку #{app_id}", 
        callback_data=f"confirm_delete_{app_id}"
    )
    builder.button(
        text="❌ Нет, отменить", 
        callback_data="admin_menu"
    )
    
    builder.adjust(1, 1)
    return builder.as_markup()

# ==================== ОБРАБОТЧИКИ ====================

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    
    db.add_user(user_id, username, first_name, last_name)
    db.log_visit(user_id)
    
    welcome_text = f"""
👋 Привет, {first_name}!

Я бот для сбора заявок на разработку. 

Выберите действие:
"""
    await message.answer(welcome_text, reply_markup=get_main_menu())

@dp.callback_query(lambda c: c.data == "main_menu")
async def main_menu_callback(callback_query: types.CallbackQuery):
    """Обработчик главного меню"""
    await callback_query.answer()
    user_id = callback_query.from_user.id
    db.log_visit(user_id)
    
    text = "🏠 Главное меню:\n\nВыберите действие:"
    await callback_query.message.edit_text(text, reply_markup=get_main_menu())

@dp.callback_query(lambda c: c.data == "create_application")
async def start_application(callback_query: types.CallbackQuery, state: FSMContext):
    """Начало создания заявки - отправляем новое сообщение"""
    await callback_query.answer()
    user_id = callback_query.from_user.id
    db.log_visit(user_id)
    
    await state.set_state(ApplicationStates.waiting_for_name)
    
    text = "📝 Создание заявки\n\nПожалуйста, введите ваше имя:"
    await callback_query.message.answer(text, reply_markup=get_back_to_menu_button())

@dp.message(ApplicationStates.waiting_for_name)
async def process_name(message: types.Message, state: FSMContext):
    """Обработка имени - отправляем новое сообщение"""
    await state.update_data(name=message.text)
    await state.set_state(ApplicationStates.waiting_for_project)
    
    text = "📝 Отлично! Теперь опишите кратко проект, который вы хотите:"
    
    await message.answer(text, reply_markup=get_back_to_menu_button())

@dp.message(ApplicationStates.waiting_for_project)
async def process_project(message: types.Message, state: FSMContext):
    """Обработка описания проекта - отправляем новое сообщение"""
    await state.update_data(project_description=message.text)
    await state.set_state(ApplicationStates.waiting_for_contact)
    
    username = message.from_user.username
    user_id = message.from_user.id
    first_name = message.from_user.first_name
    
    contact_text = f"@{username}" if username else f"ID: {user_id}"
    
    text = f"""
📝 Подтверждение контакта

Мы будем использовать ваш телеграмм профиль для связи: 
{contact_text}

Имя: {first_name}

Вы подтверждаете использование этого профиля для связи?
"""
    
    await message.answer(text, reply_markup=get_contact_confirmation())

@dp.callback_query(lambda c: c.data == "confirm_contact", ApplicationStates.waiting_for_contact)
async def confirm_contact(callback_query: types.CallbackQuery, state: FSMContext):
    """Подтверждение контакта - отправляем новое сообщение"""
    await callback_query.answer()
    
    user_data = await state.get_data()
    user_id = callback_query.from_user.id
    username = callback_query.from_user.username
    
    contact_profile = f"https://t.me/{username}" if username else f"ID: {user_id}"
    
    text = f"""
📋 Проверьте заявку:

👤 Имя: {user_data['name']}
📝 Проект: {user_data['project_description']}
📞 Контакт: {contact_profile}

Всё правильно?
"""
    await state.update_data(contact_profile=contact_profile)
    await state.set_state(ApplicationStates.confirmation)
    
    await callback_query.message.answer(text, reply_markup=get_application_confirmation())

@dp.callback_query(lambda c: c.data == "submit_application", ApplicationStates.confirmation)
async def submit_application(callback_query: types.CallbackQuery, state: FSMContext):
    """Подтверждение заявки - отправляем новое сообщение"""
    await callback_query.answer()
    
    user_data = await state.get_data()
    user_id = callback_query.from_user.id
    
    app_id = db.create_application(
        user_id=user_id,
        name=user_data['name'],
        project_description=user_data['project_description'],
        contact_profile=user_data['contact_profile']
    )
    
    if app_id:
        admin_text = f"""
📢 Новая заявка #{app_id}

👤 Имя: {user_data['name']}
📝 Проект: {user_data['project_description']}
📞 Контакт: {user_data['contact_profile']}
👤 Пользователь: @{callback_query.from_user.username if callback_query.from_user.username else 'Нет username'}
🆔 ID: {user_id}
"""
        await bot.send_message(ADMIN_ID, admin_text)
        
        text = """
✅ Заявка отправлена разработчику!

После рассмотрения заявки:
1. Вы получите уведомление в боте
2. С вами свяжутся в личных сообщениях

Спасибо за вашу заявку! 🙏
"""
        await callback_query.message.answer(text, reply_markup=get_back_to_menu_button())
    else:
        text = "❌ Произошла ошибка при сохранении заявки. Попробуйте позже."
        await callback_query.message.answer(text, reply_markup=get_back_to_menu_button())
    
    await state.clear()

@dp.callback_query(lambda c: c.data == "edit_application", ApplicationStates.confirmation)
async def edit_application(callback_query: types.CallbackQuery, state: FSMContext):
    """Редактирование заявки - отправляем новое сообщение"""
    await callback_query.answer()
    await state.set_state(ApplicationStates.waiting_for_name)
    
    text = "📝 Редактирование заявки\n\nВведите ваше имя:"
    await callback_query.message.answer(text, reply_markup=get_back_to_menu_button())

@dp.callback_query(lambda c: c.data == "my_applications")
async def show_my_applications(callback_query: types.CallbackQuery):
    """Просмотр заявок пользователя - показываем список"""
    await callback_query.answer()
    user_id = callback_query.from_user.id
    db.log_visit(user_id)
    
    applications = db.get_user_applications(user_id)
    
    if not applications:
        text = "📭 У вас пока нет заявок.\n\nСоздайте свою первую заявку!"
        await callback_query.message.edit_text(text, reply_markup=get_main_menu())
        return
    
    text = "📋 Ваши заявки:\n\n"
    
    for app in applications:
        app_id = app[0]
        status = app[4]
        
        if status == 'ожидание':
            status_text = "🔴 В ожидании"
        elif status == 'в работе':
            status_text = "🟡 В работе"
        elif status == 'выполнена':
            status_text = "🟢 Выполнена"
        else:
            status_text = status
        
        text += f"📄 Заявка #{app_id} - {status_text}\n"
    
    text += "\n👇 Нажмите на заявку, чтобы увидеть подробности:"
    
    await callback_query.message.edit_text(
        text, 
        reply_markup=get_applications_list_buttons(applications)
    )

@dp.callback_query(lambda c: c.data.startswith("view_app_"))
async def view_application_details(callback_query: types.CallbackQuery):
    """Просмотр деталей заявки"""
    await callback_query.answer()
    
    app_id = int(callback_query.data.split("_")[2])
    app = db.get_application(app_id)
    
    if not app:
        text = "❌ Заявка не найдена."
        await callback_query.message.edit_text(text, reply_markup=get_back_to_menu_button())
        return
    
    user_id = callback_query.from_user.id
    if str(user_id) != str(ADMIN_ID) and app[1] != user_id:
        text = "❌ У вас нет доступа к этой заявке."
        await callback_query.message.edit_text(text, reply_markup=get_back_to_menu_button())
        return
    
    _, _, name, project, contact, status, created_at = app
    
    if status == 'ожидание':
        status_text = "🔴 В ожидании"
    elif status == 'в работе':
        status_text = "🟡 В работе"
    elif status == 'выполнена':
        status_text = "🟢 Выполнена"
    else:
        status_text = status
    
    text = f"""
📋 Детали заявки #{app_id}

👤 Имя: {name}
📝 Проект: {project}
📞 Контакт: {contact}
📊 Статус: {status_text}
📅 Дата создания: {created_at}
"""
    
    await callback_query.message.edit_text(
        text, 
        reply_markup=get_back_to_applications_button()
    )

@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    """Админ команда - отправляем новое сообщение"""
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("⛔ У вас нет доступа к админ панели.")
        return
    
    text = "👨‍💻 Админ панель\n\nВыберите действие:"
    await message.answer(text, reply_markup=get_admin_menu())

@dp.callback_query(lambda c: c.data == "admin_menu")
async def admin_menu_callback(callback_query: types.CallbackQuery):
    """Админ меню - редактируем текущее сообщение"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    text = "👨‍💻 Админ панель\n\nВыберите действие:"
    await callback_query.message.edit_text(text, reply_markup=get_admin_menu())

@dp.callback_query(lambda c: c.data == "admin_applications")
async def admin_applications(callback_query: types.CallbackQuery):
    """Просмотр заявок админом - редактируем текущее сообщение"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    text = "📋 Управление заявками\n\nВыберите тип заявки:"
    await callback_query.message.edit_text(text, reply_markup=get_admin_applications_menu())

@dp.callback_query(lambda c: c.data == "admin_delete_app")
async def admin_delete_application_start(callback_query: types.CallbackQuery, state: FSMContext):
    """Начало удаления заявки админом"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    await state.set_state(AdminDeleteStates.waiting_for_app_id)
    
    text = "🗑️ Удаление заявки\n\nВведите номер заявки, которую хотите удалить:"
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.message(AdminDeleteStates.waiting_for_app_id)
async def admin_delete_application_process(message: types.Message, state: FSMContext):
    """Обработка ввода номера заявки для удаления"""
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("⛔ У вас нет доступа.")
        return
    
    try:
        app_id = int(message.text)
        
        app = db.get_application(app_id)
        
        if not app:
            text = f"❌ Заявка #{app_id} не найдена."
            await message.answer(text, reply_markup=get_back_to_admin_menu())
            await state.clear()
            return
        
        _, user_id, name, project, contact, status, created_at = app
        
        text = f"""
🗑️ Вы действительно хотите удалить заявку #{app_id}?

📋 Информация о заявке:
👤 Имя: {name}
📝 Проект: {project[:50]}...
📞 Контакт: {contact}
📊 Статус: {status}
📅 Дата: {created_at[:10]}

⚠️ Это действие нельзя отменить!
"""
        
        await message.answer(text, reply_markup=get_delete_application_confirmation(app_id))
        await state.clear()
        
    except ValueError:
        text = "❌ Пожалуйста, введите корректный номер заявки (только цифры)."
        await message.answer(text, reply_markup=get_back_to_admin_menu())

@dp.callback_query(lambda c: c.data.startswith("confirm_delete_"))
async def admin_delete_application_confirm(callback_query: types.CallbackQuery):
    """Подтверждение удаления заявки админом"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    app_id = int(callback_query.data.split("_")[2])
    
    app = db.get_application(app_id)
    
    if db.delete_application(app_id):
        if app:
            user_id = app[1]
            try:
                await bot.send_message(
                    user_id,
                    f"🗑️ Ваша заявка #{app_id} была удалена администратором."
                )
            except Exception as e:
                logger.error(f"Error notifying user about deletion: {e}")
        
        text = f"✅ Заявка #{app_id} успешно удалена!"
        await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())
    else:
        text = f"❌ Не удалось удалить заявку #{app_id}. Попробуйте позже."
        await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.callback_query(lambda c: c.data == "admin_current_apps")
async def show_current_applications(callback_query: types.CallbackQuery):
    """Текущие заявки - редактируем текущее сообщение"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    applications = db.get_all_applications('current')
    
    if not applications:
        text = "📭 Нет текущих заявок."
        await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())
        return
    
    text = "📝 Текущие заявки:\n\n"
    
    for app in applications:
        app_id, user_id, name, project, contact, status, created_at = app
        
        if status == 'ожидание':
            status_text = "🔴 Ожидание"
        elif status == 'в работе':
            status_text = "🟡 В работе"
        else:
            status_text = status
        
        text += f"""
📄 Заявка #{app_id}
👤 Имя: {name}
📝 Проект: {project[:100]}...
📞 Контакт: {contact}
📊 Статус: {status_text}
📅 Дата: {created_at[:10]}
{'-'*30}
"""
    
    await callback_query.message.edit_text(
        text, 
        reply_markup=get_admin_application_buttons(applications)
    )

@dp.callback_query(lambda c: c.data == "admin_completed_apps")
async def show_completed_applications(callback_query: types.CallbackQuery):
    """Завершенные заявки - редактируем текущее сообщение"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    applications = db.get_all_applications('completed')
    
    if not applications:
        text = "📭 Нет завершенных заявки."
        await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())
        return
    
    text = "✅ Завершенные заявки:\n\n"
    
    for app in applications:
        app_id, user_id, name, project, contact, status, created_at = app
        
        text += f"""
📄 Заявка #{app_id}
👤 Имя: {name}
📝 Проект: {project[:50]}...
📞 Контакт: {contact}
📅 Дата создания: {created_at[:10]}
{'-'*30}
"""
    
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.callback_query(lambda c: c.data.startswith("set_"))
async def change_application_status(callback_query: types.CallbackQuery):
    """Изменение статуса заявки - редактируем текущее сообщение"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    data = callback_query.data.split("_")
    action = data[1]
    app_id = int(data[2])
    
    if action == 'waiting':
        new_status = 'ожидание'
        status_text = "🔴 в ожидании"
    elif action == 'inwork':
        new_status = 'в работе'
        status_text = "🟡 в работе"
    elif action == 'completed':
        new_status = 'выполнена'
        status_text = "🟢 выполнена"
    else:
        new_status = 'ожидание'
        status_text = "🔴 в ожидании"
    
    if db.update_application_status(app_id, new_status):
        app = db.get_application(app_id)
        if app:
            user_id = app[1]
            
            try:
                await bot.send_message(
                    user_id,
                    f"📢 Статус вашей заявки #{app_id} изменен на: {status_text}"
                )
            except Exception as e:
                logger.error(f"Error notifying user: {e}")
        
        await callback_query.answer(f"✅ Статус заявки #{app_id} изменен", show_alert=True)
        await show_current_applications(callback_query)
    else:
        await callback_query.answer("❌ Ошибка при изменении статуса", show_alert=True)

@dp.callback_query(lambda c: c.data == "admin_stats")
async def show_stats(callback_query: types.CallbackQuery):
    """Статистика посещаемости - редактируем текущее сообщение"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    today_visits = db.get_today_visits()
    
    text = f"""
📊 Статистика за сегодня ({date.today()})

👥 Уникальных посетителей: {today_visits}
"""
    
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

# ==================== СИСТЕМА РАССЫЛКИ ====================

@dp.callback_query(lambda c: c.data == "admin_broadcast")
async def start_broadcast(callback_query: types.CallbackQuery, state: FSMContext):
    """Начало рассылки"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    await state.set_state(BroadcastStates.waiting_for_text)
    
    text = "📢 Создание рассылки\n\nВведите текст для рассылки:"
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.message(BroadcastStates.waiting_for_text)
async def process_broadcast_text(message: types.Message, state: FSMContext):
    """Обработка текста для рассылки"""
    if str(message.from_user.id) != str(ADMIN_ID):
        return
    
    await state.update_data(broadcast_text=message.text, broadcast_media=None, media_type=None)
    await state.set_state(BroadcastStates.waiting_for_media)
    
    text = f"""
📢 Текст для рассылки сохранен:

{message.text}

Теперь вы можете:
1. 📷 Добавить фото к тексту
2. 🎬 Добавить GIF к тексту
3. 📋 Посмотреть предпросмотр
4. ✅ Отправить только текст
"""
    
    await message.answer(text, reply_markup=get_broadcast_text_keyboard())

@dp.callback_query(lambda c: c.data == "add_photo", BroadcastStates.waiting_for_media)
async def add_photo_to_broadcast(callback_query: types.CallbackQuery, state: FSMContext):
    """Добавление фото к рассылке"""
    await callback_query.answer()
    
    text = "📷 Отправьте фото для рассылки:"
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.callback_query(lambda c: c.data == "add_gif", BroadcastStates.waiting_for_media)
async def add_gif_to_broadcast(callback_query: types.CallbackQuery, state: FSMContext):
    """Добавление GIF к рассылке"""
    await callback_query.answer()
    
    text = "🎬 Отправьте GIF для рассылки:"
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.message(BroadcastStates.waiting_for_media)
async def process_broadcast_media(message: types.Message, state: FSMContext):
    """Обработка медиа для рассылки"""
    if str(message.from_user.id) != str(ADMIN_ID):
        return
    
    user_data = await state.get_data()
    broadcast_text = user_data.get('broadcast_text', '')
    
    if message.photo:
        photo = message.photo[-1]
        await state.update_data(
            broadcast_media=photo.file_id,
            media_type="photo",
            caption=broadcast_text  # Текст будет использован как подпись
        )
        media_info = "📷 Фото добавлено к рассылке"
        
    elif message.animation:
        await state.update_data(
            broadcast_media=message.animation.file_id,
            media_type="animation",
            caption=broadcast_text  # Текст будет использован как подпись
        )
        media_info = "🎬 GIF добавлен к рассылке"
        
    elif message.video:
        await state.update_data(
            broadcast_media=message.video.file_id,
            media_type="video",
            caption=broadcast_text  # Текст будет использован как подпись
        )
        media_info = "🎥 Видео добавлено к рассылке"
        
    elif message.document:
        if message.document.mime_type == "video/mp4":
            await state.update_data(
                broadcast_media=message.document.file_id,
                media_type="animation",
                caption=broadcast_text  # Текст будет использован как подпись
            )
            media_info = "🎬 GIF добавлен к рассылке"
        else:
            await message.answer("❌ Поддерживаются только фото, GIF и видео.")
            return
    else:
        await message.answer("❌ Поддерживаются только фото, GIF и видео.")
        return
    
    await state.set_state(BroadcastStates.confirmation)
    
    text = f"""
{media_info}

Текст рассылки:
{broadcast_text}

Теперь вы можете:
1. 📋 Посмотреть предпросмотр
2. 🗑️ Удалить медиа
3. ✅ Отправить рассылку
"""
    
    await message.answer(text, reply_markup=get_broadcast_media_keyboard())

@dp.callback_query(lambda c: c.data == "preview_broadcast", BroadcastStates.confirmation)
async def preview_broadcast(callback_query: types.CallbackQuery, state: FSMContext):
    """Предпросмотр рассылки"""
    await callback_query.answer()
    
    user_data = await state.get_data()
    broadcast_text = user_data.get('broadcast_text', '')
    broadcast_media = user_data.get('broadcast_media')
    media_type = user_data.get('media_type')
    
    if broadcast_media:
        # Добавляем заголовок для предпросмотра
        caption_with_header = f"📢 Рассылка от разработчика:\n\n{broadcast_text}"
        
        preview_text = f"""
📋 Предпросмотр рассылки:

{'📷 Фото с текстом:' if media_type == 'photo' else '🎬 GIF с текстом:' if media_type == 'animation' else '🎥 Видео с текстом:'}
"""
        
        try:
            if media_type == 'photo':
                await callback_query.message.answer_photo(
                    photo=broadcast_media,
                    caption=caption_with_header
                )
            elif media_type == 'animation':
                await callback_query.message.answer_animation(
                    animation=broadcast_media,
                    caption=caption_with_header
                )
            elif media_type == 'video':
                await callback_query.message.answer_video(
                    video=broadcast_media,
                    caption=caption_with_header
                )
            
            await callback_query.message.answer(
                text="👆 Это предпросмотр вашей рассылки",
                reply_markup=get_broadcast_preview_keyboard()
            )
        except Exception as e:
            logger.error(f"Error in preview: {e}")
            await callback_query.message.answer(
                text=f"❌ Ошибка при создании предпросмотра: {e}\n\nПопробуйте заново добавить медиа.",
                reply_markup=get_broadcast_media_keyboard()
            )
    else:
        # Добавляем заголовок для текстовой рассылки
        text_with_header = f"📢 Рассылка от разработчика:\n\n{broadcast_text}"
        
        preview_text = f"""
📋 Предпросмотр рассылки (только текст):

{text_with_header}
"""
        await callback_query.message.edit_text(
            preview_text,
            reply_markup=get_broadcast_preview_keyboard()
        )

@dp.callback_query(lambda c: c.data == "send_without_media", BroadcastStates.waiting_for_media)
async def send_without_media(callback_query: types.CallbackQuery, state: FSMContext):
    """Отправка рассылки без медиа"""
    await callback_query.answer()
    
    user_data = await state.get_data()
    broadcast_text = user_data.get('broadcast_text', '')
    
    await state.update_data(broadcast_media=None, media_type=None)
    await state.set_state(BroadcastStates.confirmation)
    
    # Добавляем заголовок для предпросмотра
    text_with_header = f"📢 Рассылка от разработчика:\n\n{broadcast_text}"
    
    preview_text = f"""
📋 Предпросмотр рассылки (только текст):

{text_with_header}
"""
    await callback_query.message.edit_text(
        preview_text,
        reply_markup=get_broadcast_preview_keyboard()
    )

@dp.callback_query(lambda c: c.data == "remove_media", BroadcastStates.confirmation)
async def remove_media_from_broadcast(callback_query: types.CallbackQuery, state: FSMContext):
    """Удаление медиа из рассылки"""
    await callback_query.answer()
    
    user_data = await state.get_data()
    broadcast_text = user_data.get('broadcast_text', '')
    
    await state.update_data(broadcast_media=None, media_type=None)
    await state.set_state(BroadcastStates.waiting_for_media)
    
    text = f"""
🗑️ Медиа удалено из рассылки

Текст рассылки:
{broadcast_text}

Теперь вы можете:
1. 📷 Добавить фото к тексту
2. 🎬 Добавить GIF к тексту
3. 📋 Посмотреть предпросмотр
4. ✅ Отправить только текст
"""
    
    await callback_query.message.edit_text(text, reply_markup=get_broadcast_text_keyboard())

@dp.callback_query(lambda c: c.data == "edit_broadcast_text", BroadcastStates.confirmation)
async def edit_broadcast_text(callback_query: types.CallbackQuery, state: FSMContext):
    """Редактирование текста рассылки"""
    await callback_query.answer()
    
    await state.set_state(BroadcastStates.waiting_for_text)
    
    text = "📝 Редактирование текста рассылки\n\nВведите новый текст:"
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())

@dp.callback_query(lambda c: c.data == "edit_broadcast_media", BroadcastStates.confirmation)
async def edit_broadcast_media(callback_query: types.CallbackQuery, state: FSMContext):
    """Редактирование медиа рассылки"""
    await callback_query.answer()
    
    user_data = await state.get_data()
    broadcast_text = user_data.get('broadcast_text', '')
    
    await state.set_state(BroadcastStates.waiting_for_media)
    
    text = f"""
📝 Редактирование медиа рассылки

Текст рассылки:
{broadcast_text}

Теперь вы можете:
1. 📷 Добавить фото к тексту
2. 🎬 Добавить GIF к тексту
3. 📋 Посмотреть предпросмотр
4. ✅ Отправить только текст
"""
    
    await callback_query.message.edit_text(text, reply_markup=get_broadcast_text_keyboard())

@dp.callback_query(lambda c: c.data == "confirm_broadcast", BroadcastStates.confirmation)
async def confirm_broadcast(callback_query: types.CallbackQuery, state: FSMContext):
    """Подтверждение и отправка рассылки"""
    await callback_query.answer()
    
    if str(callback_query.from_user.id) != str(ADMIN_ID):
        await callback_query.answer("⛔ Нет доступа", show_alert=True)
        return
    
    user_data = await state.get_data()
    broadcast_text = user_data.get('broadcast_text', '')
    broadcast_media = user_data.get('broadcast_media')
    media_type = user_data.get('media_type')
    
    users = db.get_all_users()
    
    success_count = 0
    fail_count = 0
    
    await callback_query.message.edit_text("⏳ Начинаю рассылку...")
    
    for user_id in users:
        try:
            if broadcast_media:
                # Добавляем заголовок для медиа-рассылки
                caption_with_header = f"📢 Рассылка от разработчика:\n\n{broadcast_text}"
                
                if media_type == 'photo':
                    await bot.send_photo(
                        user_id,
                        photo=broadcast_media,
                        caption=caption_with_header
                    )
                elif media_type == 'animation':
                    await bot.send_animation(
                        user_id,
                        animation=broadcast_media,
                        caption=caption_with_header
                    )
                elif media_type == 'video':
                    await bot.send_video(
                        user_id,
                        video=broadcast_media,
                        caption=caption_with_header
                    )
            else:
                # Добавляем заголовок для текстовой рассылки
                text_with_header = f"📢 Рассылка от разработчика:\n\n{broadcast_text}"
                await bot.send_message(user_id, text_with_header)
            
            success_count += 1
            await asyncio.sleep(0.05)  # Чтобы не превысить лимиты Telegram
        except Exception as e:
            fail_count += 1
            logger.error(f"Error sending broadcast to {user_id}: {e}")
    
    text = f"""
✅ Рассылка завершена

📊 Результаты:
✅ Успешно отправлено: {success_count}
❌ Не удалось отправить: {fail_count}
👥 Всего пользователей: {len(users)}
"""
    
    await callback_query.message.edit_text(text, reply_markup=get_back_to_admin_menu())
    await state.clear()

# Запуск бота
async def main():
    logger.info("Бот запускается...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
