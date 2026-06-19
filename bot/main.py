import os
import logging
import time
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, filters
)
from telegram.error import NetworkError, TimedOut, RetryAfter

from .database import init_db
from .states import RegistrationState
from .commands import (
    cmd_start, cmd_help, cmd_profile, cmd_find, cmd_matches,
    cmd_register, cmd_stopchat,
    reg_name, reg_age, reg_gender, reg_country, reg_photo, reg_bio, reg_skip_bio, reg_cancel,
    handle_callback, relay_message
)

logging.basicConfig(
    format="%(asctime)s — %(name)s — %(levelname)s — %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


def build_app() -> Application:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is not set.")

    app = (
        Application.builder()
        .token(token)
        .read_timeout(20)
        .write_timeout(20)
        .connect_timeout(20)
        .pool_timeout(20)
        .build()
    )

    # Registration conversation
    reg_conv = ConversationHandler(
        entry_points=[CommandHandler("register", cmd_register)],
        states={
            RegistrationState.NAME:    [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_name)],
            RegistrationState.AGE:     [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_age)],
            RegistrationState.GENDER:  [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_gender)],
            RegistrationState.COUNTRY: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_country)],
            RegistrationState.PHOTO:   [MessageHandler(filters.PHOTO, reg_photo)],
            RegistrationState.BIO:     [
                MessageHandler(filters.TEXT & ~filters.COMMAND, reg_bio),
                CommandHandler("skip", reg_skip_bio),
            ],
        },
        fallbacks=[CommandHandler("cancel", reg_cancel)],
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start",   cmd_start))
    app.add_handler(CommandHandler("help",    cmd_help))
    app.add_handler(CommandHandler("profile", cmd_profile))
    app.add_handler(CommandHandler("find",    cmd_find))
    app.add_handler(CommandHandler("matches", cmd_matches))
    app.add_handler(CommandHandler("stopchat", cmd_stopchat))
    app.add_handler(reg_conv)
    app.add_handler(CallbackQueryHandler(handle_callback))

    # Global error handler
    app.add_error_handler(error_handler)

    # Message relay — catches all text/photo not handled by conversation
    app.add_handler(MessageHandler(
        (filters.TEXT | filters.PHOTO) & ~filters.COMMAND,
        relay_message
    ))

    return app


async def error_handler(update, context):
    err = context.error
    if isinstance(err, (NetworkError, TimedOut)):
        logger.warning(f"Network issue (will auto-recover): {err}")
    elif isinstance(err, RetryAfter):
        logger.warning(f"Rate-limited by Telegram — retry after {err.retry_after}s")
    else:
        logger.error(f"Unhandled error: {err}", exc_info=err)


def main():
    init_db()

    retry_delay = 5
    max_delay = 120

    while True:
        try:
            logger.info("💘 LovePing Match bot starting…")
            app = build_app()
            app.run_polling(
                drop_pending_updates=True,
                allowed_updates=["message", "callback_query"],
            )
            # run_polling only exits when told to stop (SIGTERM)
            logger.info("Bot stopped gracefully.")
            break
        except NetworkError as e:
            logger.warning(f"Network error: {e} — restarting in {retry_delay}s…")
        except TimedOut as e:
            logger.warning(f"Timed out: {e} — restarting in {retry_delay}s…")
        except Exception as e:
            logger.error(f"Unexpected crash: {e} — restarting in {retry_delay}s…", exc_info=True)

        time.sleep(retry_delay)
        retry_delay = min(retry_delay * 2, max_delay)


if __name__ == "__main__":
    main()
