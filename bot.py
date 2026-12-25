import asyncio
import io
import os
import qrcode
import database as db
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
)

from aiogram.client.session.aiohttp import AiohttpSession

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")

if not BOT_TOKEN:
    raise ValueError("Не найден BOT_TOKEN в файле .env!")

session = AiohttpSession(proxy=PROXY_URL) if PROXY_URL else None
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()

EMPLOYEES = [
    "Лепков Д.Н. (Системный администратор)",
    "Лепков Д.Н. (Бухгалтер)",
    "Лепков Д.Н. (Инженер)",
    "Лепков Д.Н. (Менеджер)",
]


class AddItemFSM(StatesGroup):
    name = State()
    model = State()
    serial_number = State()
    location = State()
    responsible = State()


class EditItemFSM(StatesGroup):
    waiting_for_value = State()


def main_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить оборудование"), KeyboardButton(text="📋 Список оборудования")],
            [KeyboardButton(text="🔄 Старт / Перезапуск")],
        ],
        resize_keyboard=True,
    )


def generate_qr_image(deep_link: str) -> BufferedInputFile:
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(deep_link)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    bio = io.BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)
    return BufferedInputFile(bio.read(), filename="qr_code.png")


def format_item_card(item: tuple) -> str:
    item_id, name, model, serial_number, location, responsible = item
    return (
        f"📦 <b>Карточка оборудования #{item_id:04d}</b>\n\n"
        f"🔹 <b>Тип:</b> {name}\n"
        f"🔹 <b>Модель:</b> {model}\n"
        f"🔹 <b>Серийный номер:</b> <code>{serial_number}</code>\n"
        f"📍 <b>Местоположение:</b> {location}\n"
        f"👤 <b>Ответственный:</b> {responsible}"
    )


def item_actions_kb(item_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📍 Сменить кабинет", callback_data=f"edit:location:{item_id}"),
                InlineKeyboardButton(text="👤 Сменить ответственного", callback_data=f"edit:responsible:{item_id}"),
            ],
            [
                InlineKeyboardButton(text="🔲 Показать QR-код", callback_data=f"qr:{item_id}"),
            ],
        ]
    )


@dp.message(CommandStart())
@dp.message(F.text == "🔄 Старт / Перезапуск")
async def cmd_start(message: types.Message, state: FSMContext, command: CommandObject = None):
    await state.clear()
    args = command.args if command else None
    if args and args.startswith("item_"):
        try:
            item_id = int(args.split("_")[1])
            item = db.get_equipment_by_id(item_id)
            if item:
                await message.answer(
                    format_item_card(item),
                    parse_mode="HTML",
                    reply_markup=item_actions_kb(item_id),
                )
                return
            else:
                await message.answer("❌ Оборудование с таким инвентарным номером не найдено.")
                return
        except ValueError:
            pass

    await message.answer(
        "👋 <b>Система инвентаризации оборудования</b>\n\n"
        "Отсканируйте QR-код на технике камерой телефона или выберите действие в меню ниже:",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )


@dp.message(Command("add"))
@dp.message(F.text == "➕ Добавить оборудование")
async def start_add_item(message: types.Message, state: FSMContext):
    await state.set_state(AddItemFSM.name)
    await message.answer("1️⃣ Введите <b>название / тип оборудования</b> (например: Ноутбук, Монитор):", parse_mode="HTML")


@dp.message(AddItemFSM.name)
async def process_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AddItemFSM.model)
    await message.answer("2️⃣ Введите <b>модель</b> (например: Asus VivoBook 15):", parse_mode="HTML")


@dp.message(AddItemFSM.model)
async def process_model(message: types.Message, state: FSMContext):
    await state.update_data(model=message.text.strip())
    await state.set_state(AddItemFSM.serial_number)
    await message.answer("3️⃣ Введите <b>серийный номер</b>:", parse_mode="HTML")


@dp.message(AddItemFSM.serial_number)
async def process_serial(message: types.Message, state: FSMContext):
    await state.update_data(serial_number=message.text.strip())
    await state.set_state(AddItemFSM.location)
    await message.answer("4️⃣ Укажите <b>местоположение</b> (например: Кабинет 302):", parse_mode="HTML")


@dp.message(AddItemFSM.location)
async def process_location(message: types.Message, state: FSMContext):
    await state.update_data(location=message.text.strip())
    await state.set_state(AddItemFSM.responsible)

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=emp, callback_data=f"set_emp:{i}")]
            for i, emp in enumerate(EMPLOYEES)
        ]
    )
    await message.answer("5️⃣ Выберите <b>ответственного сотрудника</b>:", parse_mode="HTML", reply_markup=kb)


@dp.callback_query(AddItemFSM.responsible, F.data.startswith("set_emp:"))
async def process_responsible(callback: types.CallbackQuery, state: FSMContext):
    emp_index = int(callback.data.split(":")[1])
    responsible = EMPLOYEES[emp_index]
    data = await state.get_data()

    item_id = db.add_equipment(
        name=data["name"],
        model=data["model"],
        serial_number=data["serial_number"],
        location=data["location"],
        responsible=responsible,
    )
    await state.clear()

    bot_info = await bot.get_me()
    deep_link = f"tg://resolve?domain={bot_info.username}&start=item_{item_id}"
    qr_file = generate_qr_image(deep_link)

    item = db.get_equipment_by_id(item_id)
    await callback.message.delete()
    await callback.message.answer_photo(
        photo=qr_file,
        caption=f"✅ <b>Оборудование зарегистрировано!</b>\n\n{format_item_card(item)}\n\n🔗 Ссылка в QR: {deep_link}",
        parse_mode="HTML",
        reply_markup=item_actions_kb(item_id),
    )
    await callback.answer()


@dp.message(Command("list"))
@dp.message(F.text == "📋 Список оборудования")
async def show_list(message: types.Message):
    items = db.get_all_equipment()
    if not items:
        await message.answer("База оборудования пока пуста.")
        return

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"#{item[0]:04d} | {item[1]} ({item[2]}) — {item[3]}",
                    callback_data=f"view:{item[0]}",
                )
            ]
            for item in items
        ]
    )
    await message.answer("📋 <b>Список зарегистрированной техники:</b>\nНажмите на позицию, чтобы открыть карточку:", parse_mode="HTML", reply_markup=kb)


@dp.callback_query(F.data.startswith("view:"))
async def view_item_callback(callback: types.CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    item = db.get_equipment_by_id(item_id)
    if item:
        await callback.message.answer(
            format_item_card(item),
            parse_mode="HTML",
            reply_markup=item_actions_kb(item_id),
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("qr:"))
async def send_qr_callback(callback: types.CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    bot_info = await bot.get_me()
    deep_link = f"https://t.me/{bot_info.username}?start=item_{item_id}"
    qr_file = generate_qr_image(deep_link)

    await callback.message.answer_photo(
        photo=qr_file,
        caption=f"🔲 QR-код для оборудования <b>#{item_id:04d}</b>\nНаведите камеру телефона для быстрого перехода.",
        parse_mode="HTML",
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("edit:"))
async def start_edit_callback(callback: types.CallbackQuery, state: FSMContext):
    _, field, item_id_str = callback.data.split(":")
    item_id = int(item_id_str)
    await state.update_data(edit_item_id=item_id, edit_field=field)

    if field == "location":
        await state.set_state(EditItemFSM.waiting_for_value)
        await callback.message.answer("📍 Введите новое <b>местоположение</b> (например: Кабинет 410):", parse_mode="HTML")
    elif field == "responsible":
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=emp, callback_data=f"upd_emp:{item_id}:{i}")]
                for i, emp in enumerate(EMPLOYEES)
            ]
        )
        await callback.message.answer("👤 Выберите нового <b>ответственного сотрудника</b>:", parse_mode="HTML", reply_markup=kb)

    await callback.answer()


@dp.message(EditItemFSM.waiting_for_value)
async def save_edited_location(message: types.Message, state: FSMContext):
    data = await state.get_data()
    item_id = data["edit_item_id"]
    field = data["edit_field"]

    db.update_equipment_field(item_id, field, message.text.strip())
    await state.clear()

    item = db.get_equipment_by_id(item_id)
    await message.answer(
        f"✅ <b>Данные обновлены!</b>\n\n{format_item_card(item)}",
        parse_mode="HTML",
        reply_markup=item_actions_kb(item_id),
    )


@dp.callback_query(F.data.startswith("upd_emp:"))
async def save_edited_responsible(callback: types.CallbackQuery, state: FSMContext):
    _, item_id_str, emp_idx_str = callback.data.split(":")
    item_id = int(item_id_str)
    responsible = EMPLOYEES[int(emp_idx_str)]

    db.update_equipment_field(item_id, "responsible", responsible)
    await state.clear()

    item = db.get_equipment_by_id(item_id)
    await callback.message.delete()
    await callback.message.answer(
        f"✅ <b>Ответственный изменён!</b>\n\n{format_item_card(item)}",
        parse_mode="HTML",
        reply_markup=item_actions_kb(item_id),
    )
    await callback.answer()

async def main():
    db.init_db()
    print("Бот успешно запущен! Нажмите Ctrl+C для остановки.")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
