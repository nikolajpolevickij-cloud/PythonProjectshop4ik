"""
Telegram-бот для приёма заявок на выкуп iPhone.

Установка:
    pip install -U aiogram

Запуск:
    1. Вставь токен от @BotFather в BOT_TOKEN ниже
    2. Вставь свой Telegram ID в ADMIN_CHAT_ID (узнать: @userinfobot)
    3. python iphone_bot.py
"""

import asyncio
import html
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputMediaVideo,
    Message,
)

# ===========================================================================
#                              НАСТРОЙКИ
#
# Токен и ID берутся из переменных окружения — в коде их нет,
# поэтому проект можно спокойно выкладывать на GitHub.
#
# Локально: создать рядом файл .env (он в .gitignore) с содержимым
#     BOT_TOKEN=токен от @BotFather
#     ADMIN_CHAT_ID=твой id от @userinfobot
#
# На хостинге: задать эти же переменные в настройках проекта.
# ===========================================================================

def load_dotenv(path: str = ".env") -> None:
    """Простое чтение .env без сторонних библиотек.

    Переменные, уже заданные в окружении (например, на хостинге),
    имеют приоритет — файл их не перезаписывает.
    """
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


# Загружаем .env ДО чтения переменных, иначе они окажутся пустыми
load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

try:
    ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "0"))
except ValueError:
    ADMIN_CHAT_ID = 0

# Сколько файлов максимум принимать от клиента.
# Больше 10 нельзя: Telegram не отправит альбом крупнее.
MAX_MEDIA = 10

# ===========================================================================


# --- Справочники (правь под себя) ------------------------------------------

# Модель -> доступные объёмы памяти
MODELS: dict[str, list[str]] = {
    "iPhone 11": ["64 ГБ", "128 ГБ", "256 ГБ"],
    "iPhone 11 Pro": ["64 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 11 Pro Max": ["64 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 12 mini": ["64 ГБ", "128 ГБ", "256 ГБ"],
    "iPhone 12": ["64 ГБ", "128 ГБ", "256 ГБ"],
    "iPhone 12 Pro": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 12 Pro Max": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 13 mini": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 13": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 13 Pro": ["128 ГБ", "256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 13 Pro Max": ["128 ГБ", "256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 14": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 14 Plus": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 14 Pro": ["128 ГБ", "256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 14 Pro Max": ["128 ГБ", "256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 15": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 15 Plus": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 15 Pro": ["128 ГБ", "256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 15 Pro Max": ["256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 16e": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 16": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 16 Plus": ["128 ГБ", "256 ГБ", "512 ГБ"],
    "iPhone 16 Pro": ["128 ГБ", "256 ГБ", "512 ГБ", "1 ТБ"],
    "iPhone 16 Pro Max": ["256 ГБ", "512 ГБ", "1 ТБ"],
}

MODEL_NAMES = list(MODELS.keys())

COLORS = [
    "Чёрный", "Белый", "Серый / Графит", "Серебристый",
    "Синий", "Зелёный", "Красный", "Жёлтый",
    "Розовый", "Фиолетовый", "Золотой", "Титановый",
]

SCREEN_STATES = [
    "Идеальный, без царапин",
    "Мелкие царапины (не видно при работе)",
    "Заметные царапины",
    "Скол или трещина",
    "Битые пиксели / полосы / выгорание",
    "Дисплей меняли",
]

BODY_STATES = [
    "Идеальный",
    "Мелкие потёртости",
    "Заметные потёртости, сколы краски",
    "Вмятины",
    "Треснута задняя крышка",
    "Корпус меняли",
]

DEFECTS = [
    "Пятна / запотевание под камерой",
    "Не работает Face ID",
    "Ёмкость аккумулятора ниже 85%",
    "Батарею меняли",
    "Проблемы с динамиком или микрофоном",
    "Не работает какая-то камера",
    "Был контакт с водой",
    "Неоригинальные запчасти",
    "Привязка к чужому Apple ID / iCloud",
    "Проблемы с зарядкой",
]


# --- Состояния диалога ------------------------------------------------------

class Form(StatesGroup):
    model = State()
    storage = State()
    color = State()
    custom_color = State()
    screen = State()
    body = State()
    defects = State()
    comment = State()
    media = State()
    confirm = State()


dp = Dispatcher()

WELCOME = (
    "👋 Здравствуйте!\n\n"
    "Я помогу вам продать ваш iPhone.\n"
    "Задам несколько вопросов о состоянии устройства — это займёт минуту, "
    "после чего мы свяжемся с вами и назовём цену.\n\n"
    "<b>Выберите модель:</b>"
)

MEDIA_PROMPT = (
    "📸 <b>Пришлите фото или видео устройства</b>\n\n"
    "Это обязательный шаг — без снимков менеджер не сможет назвать цену.\n\n"
    "Что нужно показать:\n"
    "• экран включённым, целиком\n"
    "• заднюю крышку и рамки\n"
    "• крупным планом все дефекты, если они есть\n\n"
    f"Можно отправить до {MAX_MEDIA} файлов, фото и видео вперемешку.\n"
    "Когда закончите — нажмите «Готово»."
)


# --- Клавиатуры -------------------------------------------------------------

def kb_models() -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(MODEL_NAMES), 2):
        rows.append([
            InlineKeyboardButton(text=name, callback_data=f"model:{idx}")
            for idx, name in enumerate(MODEL_NAMES[i:i + 2], start=i)
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_options(prefix: str, options: list[str], columns: int = 2,
               back: str | None = None) -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(options), columns):
        rows.append([
            InlineKeyboardButton(text=opt, callback_data=f"{prefix}:{idx}")
            for idx, opt in enumerate(options[i:i + columns], start=i)
        ])
    if back:
        rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=back)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_colors() -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(COLORS), 3):
        rows.append([
            InlineKeyboardButton(text=c, callback_data=f"color:{idx}")
            for idx, c in enumerate(COLORS[i:i + 3], start=i)
        ])
    rows.append([InlineKeyboardButton(text="✏️ Другой цвет", callback_data="color:other")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back:storage")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_defects(selected: list[int]) -> InlineKeyboardMarkup:
    rows = []
    for idx, name in enumerate(DEFECTS):
        mark = "☑️" if idx in selected else "▫️"
        rows.append([InlineKeyboardButton(text=f"{mark} {name}", callback_data=f"defect:{idx}")])
    rows.append([InlineKeyboardButton(text="✅ Дефектов нет", callback_data="defect:none")])
    rows.append([InlineKeyboardButton(text="➡️ Далее", callback_data="defect:done")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back:body")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_skip(callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пропустить", callback_data=callback)]
    ])


def kb_media_done() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Готово", callback_data="media:done")]
    ])


def kb_confirm() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📨 Отправить заявку", callback_data="send")],
        [InlineKeyboardButton(text="🔄 Заполнить заново", callback_data="restart")],
    ])


# --- Шаги диалога -----------------------------------------------------------

@dp.message(CommandStart())
@dp.message(Command("restart"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Form.model)
    await message.answer(WELCOME, reply_markup=kb_models(), parse_mode="HTML")


@dp.callback_query(F.data == "restart")
async def cb_restart(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Form.model)
    await call.message.answer(WELCOME, reply_markup=kb_models(), parse_mode="HTML")
    await call.answer()


@dp.callback_query(Form.model, F.data.startswith("model:"))
@dp.callback_query(F.data == "back:model")
async def step_storage(call: CallbackQuery, state: FSMContext):
    if call.data.startswith("model:"):
        model = MODEL_NAMES[int(call.data.split(":")[1])]
        await state.update_data(model=model)
    else:
        model = (await state.get_data())["model"]

    await state.set_state(Form.storage)
    await call.message.edit_text(
        f"Модель: <b>{model}</b>\n\nСколько памяти?",
        reply_markup=kb_options("storage", MODELS[model], columns=2, back="back:start"),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data == "back:start")
async def back_to_models(call: CallbackQuery, state: FSMContext):
    await state.set_state(Form.model)
    await call.message.edit_text(WELCOME, reply_markup=kb_models(), parse_mode="HTML")
    await call.answer()


@dp.callback_query(Form.storage, F.data.startswith("storage:"))
@dp.callback_query(F.data == "back:storage")
async def step_color(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if call.data.startswith("storage:"):
        storage = MODELS[data["model"]][int(call.data.split(":")[1])]
        await state.update_data(storage=storage)

    await state.set_state(Form.color)
    await call.message.edit_text("Какого цвета устройство?", reply_markup=kb_colors())
    await call.answer()


@dp.callback_query(Form.color, F.data.startswith("color:"))
async def step_after_color(call: CallbackQuery, state: FSMContext):
    value = call.data.split(":")[1]
    if value == "other":
        await state.set_state(Form.custom_color)
        await call.message.edit_text("Напишите цвет сообщением:")
        await call.answer()
        return

    await state.update_data(color=COLORS[int(value)])
    await ask_screen(call.message, state, edit=True)
    await call.answer()


@dp.message(Form.custom_color, F.text)
async def custom_color(message: Message, state: FSMContext):
    await state.update_data(color=message.text.strip()[:50])
    await ask_screen(message, state, edit=False)


async def ask_screen(message: Message, state: FSMContext, edit: bool):
    await state.set_state(Form.screen)
    text = "🖥 <b>Состояние экрана</b>\n\nВыберите наиболее подходящий вариант:"
    kb = kb_options("screen", SCREEN_STATES, columns=1, back="back:color")
    if edit:
        await message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    else:
        await message.answer(text, reply_markup=kb, parse_mode="HTML")


@dp.callback_query(F.data == "back:color")
async def back_to_color(call: CallbackQuery, state: FSMContext):
    await state.set_state(Form.color)
    await call.message.edit_text("Какого цвета устройство?", reply_markup=kb_colors())
    await call.answer()


@dp.callback_query(Form.screen, F.data.startswith("screen:"))
@dp.callback_query(F.data == "back:screen")
async def step_body(call: CallbackQuery, state: FSMContext):
    if call.data.startswith("screen:"):
        await state.update_data(screen=SCREEN_STATES[int(call.data.split(":")[1])])

    await state.set_state(Form.body)
    await call.message.edit_text(
        "📱 <b>Состояние корпуса</b>\n\nВыберите наиболее подходящий вариант:",
        reply_markup=kb_options("body", BODY_STATES, columns=1, back="back:screen"),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(Form.body, F.data.startswith("body:"))
@dp.callback_query(F.data == "back:body")
async def step_defects(call: CallbackQuery, state: FSMContext):
    if call.data.startswith("body:"):
        await state.update_data(body=BODY_STATES[int(call.data.split(":")[1])], defects=[])

    data = await state.get_data()
    await state.set_state(Form.defects)
    await call.message.edit_text(
        "🔧 <b>Другие дефекты</b>\n\n"
        "Отметьте всё, что есть. Можно выбрать несколько пунктов, "
        "затем нажмите «Далее».",
        reply_markup=kb_defects(data.get("defects", [])),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(Form.defects, F.data.startswith("defect:"))
async def toggle_defect(call: CallbackQuery, state: FSMContext):
    value = call.data.split(":")[1]
    data = await state.get_data()
    selected: list[int] = list(data.get("defects", []))

    if value == "none":
        await state.update_data(defects=[])
        await ask_comment(call.message, state)
        await call.answer("Отмечено: дефектов нет")
        return

    if value == "done":
        await ask_comment(call.message, state)
        await call.answer()
        return

    idx = int(value)
    if idx in selected:
        selected.remove(idx)
    else:
        selected.append(idx)
    await state.update_data(defects=selected)
    await call.message.edit_reply_markup(reply_markup=kb_defects(selected))
    await call.answer()


async def ask_comment(message: Message, state: FSMContext):
    await state.set_state(Form.comment)
    await message.edit_text(
        "💬 Хотите что-то добавить? Напишите сообщением "
        "(комплект, коробка, чек, срочность продажи и т.д.)",
        reply_markup=kb_skip("skip:comment"),
    )


@dp.message(Form.comment, F.text)
async def got_comment(message: Message, state: FSMContext):
    await state.update_data(comment=message.text.strip()[:500])
    await ask_media(message, state)


@dp.callback_query(Form.comment, F.data == "skip:comment")
async def skip_comment(call: CallbackQuery, state: FSMContext):
    await state.update_data(comment="")
    await call.message.edit_text("💬 Комментарий пропущен.")
    await ask_media(call.message, state)
    await call.answer()


# --- Шаг с фото и видео (обязательный) --------------------------------------

async def ask_media(message: Message, state: FSMContext):
    await state.set_state(Form.media)
    await state.update_data(media=[])
    sent = await message.answer(MEDIA_PROMPT, parse_mode="HTML")
    # Запоминаем id сообщения-подсказки: будем обновлять в нём счётчик
    await state.update_data(prompt_id=sent.message_id)


async def refresh_media_prompt(bot: Bot, chat_id: int, state: FSMContext) -> None:
    """Обновляет счётчик принятых файлов и показывает кнопку «Готово»."""
    data = await state.get_data()
    media = data.get("media", [])
    prompt_id = data.get("prompt_id")
    if not prompt_id:
        return

    photos = sum(1 for kind, _ in media if kind == "photo")
    videos = len(media) - photos
    parts = []
    if photos:
        parts.append(f"фото: {photos}")
    if videos:
        parts.append(f"видео: {videos}")

    text = (
        "📸 <b>Файлы получены</b>\n\n"
        + ("Принято — " + ", ".join(parts) if parts else "Пока ничего не получено")
        + f"\nМожно добавить ещё (максимум {MAX_MEDIA}).\n\n"
        "Когда закончите — нажмите «Готово»."
    )

    try:
        await bot.edit_message_text(
            text, chat_id=chat_id, message_id=prompt_id,
            reply_markup=kb_media_done(), parse_mode="HTML",
        )
    except Exception:
        # Сообщение могло устареть или не измениться — не критично
        logging.debug("Не удалось обновить подсказку по медиа", exc_info=True)


@dp.message(Form.media, F.photo | F.video)
async def got_media(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    media: list = list(data.get("media", []))

    if len(media) >= MAX_MEDIA:
        await message.answer(
            f"Принято максимум — {MAX_MEDIA} файлов. Нажмите «Готово»."
        )
        return

    if message.photo:
        # photo — список размеров, последний самый крупный
        media.append(["photo", message.photo[-1].file_id])
    else:
        media.append(["video", message.video.file_id])

    await state.update_data(media=media)
    await refresh_media_prompt(bot, message.chat.id, state)


@dp.message(Form.media)
async def wrong_media(message: Message):
    """Ловит всё, что не фото и не видео: текст, голосовые, документы."""
    if message.document:
        hint = (
            "Файл пришёл как документ. Отправьте снимок через «Фото или видео», "
            "а не через «Файл»."
        )
    else:
        hint = "На этом шаге нужны именно фото или видео устройства."

    await message.answer(f"❌ {hint}\n\nОписание словами не подойдёт — "
                         "менеджеру нужно увидеть устройство.")


@dp.callback_query(Form.media, F.data == "media:done")
async def media_done(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    media = data.get("media", [])

    if not media:
        await call.answer(
            "Сначала пришлите хотя бы одно фото или видео — это обязательно.",
            show_alert=True,
        )
        return

    await state.set_state(Form.confirm)
    await call.message.edit_text(
        "Проверьте, всё ли верно:\n\n" + build_summary(data, call.from_user),
        reply_markup=kb_confirm(),
        parse_mode="HTML",
    )
    await call.answer()


# --- Итоговая карточка ------------------------------------------------------

def contact_line(user) -> str:
    """Контакт берётся из профиля Telegram, вручную ничего вводить не нужно."""
    name = html.escape(user.full_name or "без имени")
    if user.username:
        who = f"@{user.username}"
    else:
        # Без username менеджер всё равно напишет по прямой ссылке
        who = f'<a href="tg://user?id={user.id}">написать в Telegram</a>'
    return f"👤 {name} — {who}\n🆔 id: <code>{user.id}</code>"


def build_summary(data: dict, user=None) -> str:
    defects = [DEFECTS[i] for i in data.get("defects", [])]
    media = data.get("media", [])
    photos = sum(1 for kind, _ in media if kind == "photo")
    videos = len(media) - photos

    media_parts = []
    if photos:
        media_parts.append(f"фото — {photos}")
    if videos:
        media_parts.append(f"видео — {videos}")

    lines = [
        f"📱 <b>{html.escape(data.get('model', '—'))}</b>, "
        f"{html.escape(data.get('storage', '—'))}",
        f"🎨 Цвет: {html.escape(data.get('color', '—'))}",
        f"🖥 Экран: {html.escape(data.get('screen', '—'))}",
        f"📦 Корпус: {html.escape(data.get('body', '—'))}",
        "🔧 Дефекты: " + (", ".join(defects) if defects else "не отмечены"),
        "📸 Материалы: " + (", ".join(media_parts) if media_parts else "нет"),
    ]
    if data.get("comment"):
        lines.append(f"💬 Комментарий: {html.escape(data['comment'])}")
    if user is not None:
        lines.append("")
        lines.append(contact_line(user))
    return "\n".join(lines)


@dp.callback_query(Form.confirm, F.data == "send")
async def send_lead(call: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    user = call.from_user
    media = data.get("media", [])

    lead = "🆕 <b>Новая заявка на выкуп</b>\n\n" + build_summary(data, user)

    try:
        await bot.send_message(ADMIN_CHAT_ID, lead, parse_mode="HTML")

        if media:
            album = []
            for kind, file_id in media:
                if kind == "photo":
                    album.append(InputMediaPhoto(media=file_id))
                else:
                    album.append(InputMediaVideo(media=file_id))
            # Альбом отправляется отдельно от текста: подпись в media_group
            # ограничена 1024 символами, а анкета бывает длиннее
            await bot.send_media_group(ADMIN_CHAT_ID, album)
    except Exception:
        logging.exception("Не удалось отправить заявку админу")
        await call.answer("Ошибка отправки, попробуйте ещё раз", show_alert=True)
        return

    await call.message.edit_text(
        "✅ Заявка отправлена!\n\n"
        "Мы свяжемся с вами в ближайшее время и назовём цену.\n"
        "Чтобы оценить ещё одно устройство — /start",
    )
    await state.clear()
    await call.answer("Отправлено")


@dp.callback_query()
async def stale_callback(call: CallbackQuery):
    await call.answer("Эта кнопка уже неактуальна. Нажмите /start", show_alert=True)


async def main():
    logging.basicConfig(level=logging.INFO)

    if not BOT_TOKEN:
        raise SystemExit(
            "Не задан BOT_TOKEN.\n"
            "Создай рядом с этим файлом .env со строками:\n"
            "  BOT_TOKEN=токен от @BotFather\n"
            "  ADMIN_CHAT_ID=твой id от @userinfobot\n"
            "Либо задай эти переменные окружения в настройках хостинга."
        )
    if not ADMIN_CHAT_ID:
        raise SystemExit(
            "Не задан ADMIN_CHAT_ID — укажи его в .env или в переменных окружения."
        )

    bot = Bot(BOT_TOKEN)
    me = await bot.get_me()
    logging.info("Бот @%s запущен, заявки идут в чат %s", me.username, ADMIN_CHAT_ID)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
