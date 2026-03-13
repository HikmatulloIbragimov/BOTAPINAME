import logging
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import config

logger = logging.getLogger(__name__)

# Регулярное выражение для проверки корректности Email
def is_valid_email(email):
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email) is not None

# ===================== ЛОГИКА ПОЛЬЗОВАТЕЛЯ =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    # Пытаемся взять ID заказа из ссылки (например, t.me/bot?start=123)
    order_id = context.args[0] if context.args else f"id_{user.id}"
    
    text = (
        f"👋 Salom, <b>{user.first_name}</b>!\n\n"
        f"📦 Buyurtma: <code>{order_id}</code>\n"
        f"💰 To'lov summasi: <b>{config.AMOUNT}</b>\n\n"
        "To'lovni amalga oshirish uchun pastdagi tugmani bosing:"
    )
    
    kb = [[InlineKeyboardButton("💳 To'lov qilish", callback_data=f"pay:{order_id}")]]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML")


async def payment_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    order_id = query.data.split(":")[1]
    
    # Инициализируем данные в памяти и ставим шаг "ожидание почты"
    config.pending_payments[query.from_user.id] = {
        "order_id": order_id, 
        "step": "wait_email"
    }
    
    text = (
        f"🏦 Bank: <b>{config.CARD_BANK}</b>\n"
        f"💳 Karta: <code>{config.CARD_NUMBER}</code>\n"
        f"👤 Egasi: <b>{config.CARD_OWNER}</b>\n"
        f"💰 Summa: <b>{config.AMOUNT}</b>\n\n"
        "✅ To'lovni amalga oshirgan bo'lsangiz, tugmani bosing:"
    )
    
    kb = [
        [InlineKeyboardButton("✅ To'lov qildim", callback_data=f"done:{order_id}")],
        [InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(kb), parse_mode="HTML")


async def payment_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Просим ввести почту
    await query.edit_message_text(
        "📧 Iltimos, Premium yoqilishi kerak bo'lgan <b>Email</b> manzilingizni yuboring:"
    )


async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Универсальный обработчик текста, фото и документов"""
    user = update.effective_user
    user_data = config.pending_payments.get(user.id)

    # 1. ОБРАБОТКА ТЕКСТА (Почта)
    if update.message.text and not update.message.photo:
        if user_data and user_data.get("step") == "wait_email":
            email = update.message.text.strip()
            
            if is_valid_email(email):
                user_data["email"] = email
                user_data["step"] = "wait_screenshot"
                await update.message.reply_text(
                    f"✅ Email qabul qilindi: <code>{email}</code>\n\n"
                    f"📸 Endi to'lov chekini (rasm yoki fayl) yuboring:"
                )
            else:
                await update.message.reply_text(
                    "❌ Xato email format. Iltimos, to'g'ri elektron pochta manzilingizni yuboring:"
                )
            return

    # 2. ОБРАБОТКА ФОТО/ФАЙЛА (Чек)
    if update.message.photo or update.message.document:
        # Защита от зацикливания (админ не должен слать чеки сам себе)
        if user.id == config.ADMIN_ID:
            return

        if not user_data or "email" not in user_data:
            await update.message.reply_text("❌ Avval Email manzilingizni yuboring!")
            return

        order_id = user_data.get("order_id", "unknown")
        user_email = user_data.get("email", "yo'q")

        caption = (
            f"📸 <b>Yangi to'lov cheki!</b>\n\n"
            f"👤 User: {user.full_name}\n"
            f"🆔 ID: <code>{user.id}</code>\n"
            f"📧 Email: <code>{user_email}</code>\n"
            f"📦 Order: <code>{order_id}</code>"
        )

        kb = [[
            InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"confirm:{user.id}:{order_id}"),
            InlineKeyboardButton("❌ Rad etish", callback_data=f"reject:{user.id}:{order_id}")
        ]]

        # Отправляем админу
        try:
            if update.message.photo:
                await context.bot.send_photo(
                    config.ADMIN_ID, 
                    update.message.photo[-1].file_id, 
                    caption=caption, 
                    reply_markup=InlineKeyboardMarkup(kb), 
                    parse_mode="HTML"
                )
            elif update.message.document:
                await context.bot.send_document(
                    config.ADMIN_ID, 
                    update.message.document.file_id, 
                    caption=caption, 
                    reply_markup=InlineKeyboardMarkup(kb), 
                    parse_mode="HTML"
                )
            
            await update.message.reply_text("⏳ Ma'lumotlar qabul qilindi. Admin tasdiqlashini kuting.")
        except Exception as e:
            logger.error(f"Error sending to admin: {e}")
            await update.message.reply_text("❌ Xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    config.pending_payments.pop(query.from_user.id, None)
    await query.edit_message_text("❌ To'lov bekor qilindi.\nQayta boshlash uchun /start yuboring.")

# ===================== ЛОГИКА АДМИНА =====================

async def admin_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Формат callback: confirm:USER_ID:ORDER_ID
    data = query.data.split(":")
    target_user_id = int(data[1])
    order_id = data[2]

    try:
        # Уведомляем пользователя
        await context.bot.send_message(
            target_user_id, 
            "✅ <b>To'lovingiz tasdiqlandi!</b>\nPremium xizmat tez orada faollashtiriladi.", 
            parse_mode="HTML"
        )
        # Обновляем сообщение у админа
        new_caption = f"{query.message.caption}\n\n✅ <b>TASDIQLANDI</b>"
        await query.edit_message_caption(caption=new_caption, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Error in admin_confirm: {e}")

    config.pending_payments.pop(target_user_id, None)


async def admin_reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data.split(":")
    target_user_id = int(data[1])
    order_id = data[2]

    try:
        await context.bot.send_message(
            target_user_id, 
            "❌ <b>To'lovingiz rad etildi.</b>\nIltimos, chekni va emailni qayta tekshirib yuboring.", 
            parse_mode="HTML"
        )
        new_caption = f"{query.message.caption}\n\n❌ <b>RAD ETILDI</b>"
        await query.edit_message_caption(caption=new_caption, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Error in admin_reject: {e}")

    config.pending_payments.pop(target_user_id, None)