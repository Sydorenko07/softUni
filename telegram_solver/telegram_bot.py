"""Telegram commands and image intake."""
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

log = logging.getLogger(__name__)
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def authorized(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    cfg = context.application.bot_data["config"]
    uid = update.effective_user.id if update.effective_user else None
    cid = update.effective_chat.id if update.effective_chat else None
    allowed = (not cfg.allowed_user_ids or uid in cfg.allowed_user_ids) and (not cfg.allowed_chat_ids or cid in cfg.allowed_chat_ids)
    if not allowed and update.effective_message:
        update.effective_message.reply_text("Доступ заборонено.")
    return allowed


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if authorized(update, context):
        await update.effective_message.reply_text("Надішліть фото задачі. Команди: /on, /off, /status, /dir <шлях>.")


async def on(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if authorized(update, context):
        context.application.bot_data["state"]["on"] = True
        log.info("Стан змінено на ON через Telegram")
        await update.effective_message.reply_text("Роботу увімкнено (ON).")


async def off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if authorized(update, context):
        context.application.bot_data["state"]["on"] = False
        log.info("Стан змінено на OFF через Telegram")
        await update.effective_message.reply_text("Роботу вимкнено (OFF). Нові зображення не обробляються.")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update, context):
        return
    app = context.application.bot_data
    await update.effective_message.reply_text(
        f"Стан: {'ON' if app['state']['on'] else 'OFF'}\nAI-провайдер: {app['config'].ai_provider}\nПапка результату: {app['output_dir']}\n"
        f"Скриншоти: {'стеження увімкнено' if app['state']['watching'] else 'вимкнено'}"
    )


async def directory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update, context):
        return
    raw = " ".join(context.args).strip().strip('"')
    if not raw:
        await update.effective_message.reply_text("Використання: /dir <шлях до папки>")
        return
    from storage import prepare_directory
    try:
        path = prepare_directory(raw)
        context.application.bot_data["output_dir"] = path
        log.info("Папку результату змінено через Telegram: %s", path)
        await update.effective_message.reply_text(f"Папку результату змінено: {path}")
    except (OSError, ValueError) as exc:
        await update.effective_message.reply_text(f"Не вдалося використати папку: {exc}")


async def image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update, context):
        return
    app = context.application.bot_data
    if not app["state"]["on"]:
        await update.effective_message.reply_text("Режим OFF. Увімкніть його командою /on.")
        return
    photo = update.effective_message.photo
    document = update.effective_message.document
    if photo:
        tg_file = await photo[-1].get_file()
        mime = "image/jpeg"
    elif document and document.mime_type and document.mime_type.startswith("image/") and document.file_name:
        import pathlib
        if pathlib.Path(document.file_name).suffix.lower() not in EXTENSIONS:
            await update.effective_message.reply_text("Підтримуються PNG, JPG, JPEG і WEBP.")
            return
        tg_file = await document.get_file()
        mime = document.mime_type
    else:
        return
    data = bytes(await tg_file.download_as_bytearray())
    await app["queue"].put((data, mime, "Telegram", update.effective_chat.id))
    await update.effective_message.reply_text("Зображення додано в чергу на розбір.")


def build_application(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("on", on))
    app.add_handler(CommandHandler("off", off))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("dir", directory))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, image))
    return app
