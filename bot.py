import json
import os
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN", "9140366124:AAH9dnT8ZiR6ZY3DZ6avksEE3sl1VXFSONw")
QUESTIONS_FILE = "hfx_mcq_3_sections.json"
STATE_FILE = "user_state.json"

with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
    ALL_QUESTIONS = json.load(f)

Q_MAP = {q["id"]: q for q in ALL_QUESTIONS}

SECTIONS = {
    1: {
        "title": "1-bo'lim: Xavflar tasnifi, asosiy tushunchalar va xavfsizlik tamoyillari",
        "questions": [q for q in ALL_QUESTIONS if q["section_id"] == 1],
    },
    2: {
        "title": "2-bo'lim: FVDT, yong'in/elektr xavfsizligi, shovqin, chang va mikroiqlim",
        "questions": [q for q in ALL_QUESTIONS if q["section_id"] == 2],
    },
    3: {
        "title": "3-bo'lim: Birinchi tibbiy yordam, jarohatlar, radiatsiya va huquqiy asoslar",
        "questions": [q for q in ALL_QUESTIONS if q["section_id"] == 3],
    },
}

LETTERS = ["A", "B", "C", "D"]


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            ["1-bo'lim (1–38)", "2-bo'lim (39–76)"],
            ["3-bo'lim (77–113)", "Barcha bo'limlar (1–113)"],
            ["Statistika", "Testni to'xtatish"],
        ],
        resize_keyboard=True,
    )


def build_question_message(session: dict) -> tuple[str, InlineKeyboardMarkup]:
    q_id = session["queue"][session["index"]]
    q = Q_MAP[q_id]

    # Har safar savol chiqqanda 4 ta variantning joyini tasodifiy aralashtiramiz
    options = [
        {"text": q["correct_answer"], "is_correct": True},
        *[{"text": d, "is_correct": False} for d in q["distractors"]],
    ]
    random.shuffle(options)

    # Joriy savol uchun aralashtirilgan variantlarni saqlaymiz
    session["current_options"] = options

    lines = [
        f"📌 *{session['section_title']}*",
        f"Savol *{session['index'] + 1} / {len(session['queue'])}* (№{q['id']}):",
        "",
        f"*{q['question']}*",
        "",
    ]

    buttons = []
    row = []
    for idx, opt in enumerate(options):
        letter = LETTERS[idx]
        lines.append(f"*{letter}.* {opt['text']}")
        row.append(InlineKeyboardButton(letter, callback_data=f"ans:{idx}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    return "\n".join(lines), InlineKeyboardMarkup(buttons)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "Assalomu alaykum! **Hayot faoliyati xavfsizligi** fanidan tugmali quiz botga xush kelibsiz.\n\n"
        "Savollar 3 ta bo'limga ajratilgan (jami 113 ta savol). Har bir savolda *A, B, C, D* variantlarning joyi "
        "har safar tasodifiy o'zgarib turadi:\n"
        "• **1-bo'lim (1–38):** Xavflar tasnifi, asosiy tushunchalar va xavfsizlik tamoyillari\n"
        "• **2-bo'lim (39–76):** FVDT, yong'in/elektr xavfsizligi, shovqin, chang va mikroiqlim\n"
        "• **3-bo'lim (77–113):** Birinchi tibbiy yordam, jarohatlar, radiatsiya va huquqiy asoslar\n\n"
        "Quyidagi menyudan bo'limni tanlang."
    )
    await update.message.reply_text(text, reply_markup=main_menu_keyboard(), parse_mode="Markdown")


async def start_section(update: Update, context: ContextTypes.DEFAULT_TYPE, sec_id: int | None) -> None:
    user_id = str(update.effective_user.id)
    state = load_state()

    if sec_id is None:
        pool = list(ALL_QUESTIONS)
        sec_title = "Barcha bo'limlar (1–113)"
    else:
        pool = list(SECTIONS[sec_id]["questions"])
        sec_title = SECTIONS[sec_id]["title"]

    random.shuffle(pool)
    state[user_id] = {
        "section_title": sec_title,
        "queue": [q["id"] for q in pool],
        "index": 0,
        "correct": 0,
        "wrong": 0,
        "current_options": [],
    }

    msg_text, markup = build_question_message(state[user_id])
    save_state(state)

    await update.message.reply_text(
        msg_text,
        reply_markup=markup,
        parse_mode="Markdown",
    )


async def section_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.args and context.args[0] in {"1", "2", "3"}:
        await start_section(update, context, int(context.args[0]))
    else:
        await update.message.reply_text("Foydalanish: `/section 1`, `/section 2`, `/section 3` yoki `/all`", parse_mode="Markdown")


async def all_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start_section(update, context, None)


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = str(update.effective_user.id)
    state = load_state().get(user_id)
    if not state:
        await update.message.reply_text("Sizda hali faol yoki yakunlangan test statistikasi yo'q.")
        return

    total_answered = state["correct"] + state["wrong"]
    pct = round((state["correct"] / total_answered) * 100, 1) if total_answered else 0
    await update.message.reply_text(
        f"📊 *Natijalar:*\n"
        f"• Bo'lim: {state['section_title']}\n"
        f"• To'g'ri javoblar: *{state['correct']}*\n"
        f"• Xato javoblar: *{state['wrong']}*\n"
        f"• Aniqlik: *{pct}%* ({total_answered}/{len(state['queue'])})",
        parse_mode="Markdown",
    )


async def handle_answer_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = str(update.effective_user.id)
    state = load_state()
    session = state.get(user_id)

    if not session or session["index"] >= len(session["queue"]):
        await query.edit_message_text("Test sessiyasi topilmadi yoki yakunlangan. Yangi test boshlash uchun menyudan bo'lim tanlang.")
        return

    try:
        chosen_idx = int(query.data.split(":", 1)[1])
    except (IndexError, ValueError):
        return

    options = session.get("current_options", [])
    if chosen_idx < 0 or chosen_idx >= len(options):
        return

    chosen_opt = options[chosen_idx]
    q = Q_MAP[session["queue"][session["index"]]]

    if chosen_opt["is_correct"]:
        session["correct"] += 1
        feedback = f"✅ *To'g'ri!* ({LETTERS[chosen_idx]} — _{chosen_opt['text']}_)"
    else:
        session["wrong"] += 1
        feedback = (
            f"❌ *Noto'g'ri.* Siz *{LETTERS[chosen_idx]}* ni tanladingiz.\n"
            f"To'g'ri javob: _{q['correct_answer']}_"
        )

    session["index"] += 1
    if session["index"] >= len(session["queue"]):
        save_state(state)
        total = len(session["queue"])
        pct = round((session["correct"] / total) * 100, 1)
        await query.edit_message_text(
            f"{feedback}\n\n🏁 *Test yakunlandi!*\n"
            f"• To'g'ri: *{session['correct']} / {total}*\n"
            f"• Xato: *{session['wrong']}*\n"
            f"• Natija: *{pct}%*",
            parse_mode="Markdown",
        )
        return

    next_text, next_markup = build_question_message(session)
    save_state(state)

    await query.edit_message_text(
        f"{feedback}\n\n━━━━━━━━━━━━━━━━━━━━\n\n{next_text}",
        reply_markup=next_markup,
        parse_mode="Markdown",
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (update.message.text or "").strip()
    user_id = str(update.effective_user.id)

    if text == "1-bo'lim (1–38)":
        await start_section(update, context, 1)
        return
    if text == "2-bo'lim (39–76)":
        await start_section(update, context, 2)
        return
    if text == "3-bo'lim (77–113)":
        await start_section(update, context, 3)
        return
    if text == "Barcha bo'limlar (1–113)":
        await start_section(update, context, None)
        return
    if text == "Statistika":
        await stats_cmd(update, context)
        return
    if text == "Testni to'xtatish":
        state = load_state()
        if user_id in state:
            del state[user_id]
            save_state(state)
        await update.message.reply_text(
            "Test to'xtatildi. Yangi bo'limni menyudan tanlashingiz mumkin.",
            reply_markup=main_menu_keyboard(),
        )
        return

    await update.message.reply_text(
        "Javob berish uchun savol ostidagi *A, B, C, D* tugmalardan birini bosing.",
        reply_markup=main_menu_keyboard(),
        parse_mode="Markdown",
    )


def main() -> None:
    if TOKEN == "9140366124:AAH9dnT8ZiR6ZY3DZ6avksEE3sl1VXFSONw":
        raise RuntimeError("9140366124:AAH9dnT8ZiR6ZY3DZ6avksEE3sl1VXFSONw")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("section", section_cmd))
    app.add_handler(CommandHandler("all", all_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CallbackQueryHandler(handle_answer_callback, pattern=r"^ans:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Tugmali quiz bot ishga tushdi...")
    app.run_polling()


if __name__ == "__main__":
    main()
