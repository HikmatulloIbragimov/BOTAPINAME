import logging
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
import config
import handlers

# Убираем лишний спам от библиотеки httpx
logging.getLogger("httpx").setLevel(logging.WARNING)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

def main():
    if not config.BOT_TOKEN:
        print("ОШИБКА: BOT_TOKEN не найден в .env файле!")
        return

    app = Application.builder().token(config.BOT_TOKEN).build()

    # Регистрация обработчиков
    app.add_handler(CommandHandler("start", handlers.start))
    
    # Кнопки пользователя
    app.add_handler(CallbackQueryHandler(handlers.payment_handler, pattern=r"^pay:"))
    app.add_handler(CallbackQueryHandler(handlers.payment_done, pattern=r"^done:"))
    app.add_handler(CallbackQueryHandler(handlers.cancel, pattern=r"^cancel$"))
    
    # Кнопки админа
    app.add_handler(CallbackQueryHandler(handlers.admin_confirm, pattern=r"^confirm:"))
    app.add_handler(CallbackQueryHandler(handlers.admin_reject, pattern=r"^reject:"))
    
    # Фото и документы (чеки)
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND, 
        handlers.receive_message
    ))
    print("🚀 Бот запущен локально. Нажмите Ctrl+C для остановки.")
    app.run_polling()

if __name__ == "__main__":
    main()