import logging
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
from telegram.ext import ContextTypes, ConversationHandler

from .database import SessionLocal, User
from .states import EditProfileState, GENDER_OPTIONS
from .helpers import gender_keyboard, profile_text

logger = logging.getLogger(__name__)

EDIT_MENU = EditProfileState.MENU


async def cmd_editprofile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not user:
            await update.message.reply_text(
                "You don't have a profile yet. Use /register to create one first! 💘"
            )
            return ConversationHandler.END
    finally:
        db.close()

    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def _show_edit_menu(message):
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Name",    callback_data="edit:name"),
         InlineKeyboardButton("🎂 Age",     callback_data="edit:age")],
        [InlineKeyboardButton("🧑 Gender",  callback_data="edit:gender"),
         InlineKeyboardButton("🌍 Country", callback_data="edit:country")],
        [InlineKeyboardButton("📸 Photo",   callback_data="edit:photo")],
        [InlineKeyboardButton("📝 Bio",     callback_data="edit:bio"),
         InlineKeyboardButton("🗑 Remove Bio", callback_data="edit:remove_bio")],
        [InlineKeyboardButton("🗑 Remove Photo", callback_data="edit:remove_photo")],
        [InlineKeyboardButton("✅ Done",    callback_data="edit:done")],
    ])
    await message.reply_text(
        "✏️ *Edit Profile*\n\nWhat would you like to change?",
        parse_mode="Markdown",
        reply_markup=kb
    )


async def edit_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data.split(":")[1]

    if action == "done":
        await query.message.reply_text(
            "✅ Profile saved! Use /profile to see how it looks.",
            reply_markup=ReplyKeyboardRemove()
        )
        return ConversationHandler.END

    if action == "remove_bio":
        db = SessionLocal()
        try:
            user = db.query(User).filter_by(telegram_id=query.from_user.id).first()
            if user:
                user.bio = ""
                db.commit()
        finally:
            db.close()
        await query.message.reply_text("🗑 Bio removed.")
        await _show_edit_menu(query.message)
        return EditProfileState.MENU

    if action == "remove_photo":
        db = SessionLocal()
        try:
            user = db.query(User).filter_by(telegram_id=query.from_user.id).first()
            if user:
                user.photo_file_id = None
                db.commit()
        finally:
            db.close()
        await query.message.reply_text("🗑 Photo removed.")
        await _show_edit_menu(query.message)
        return EditProfileState.MENU

    prompts = {
        "name":    ("✏️ Enter your new *name*:", EditProfileState.NAME),
        "age":     ("🎂 Enter your new *age* (18–99):", EditProfileState.AGE),
        "gender":  ("🧑 Choose your *gender*:", EditProfileState.GENDER),
        "country": ("🌍 Enter your *country*:", EditProfileState.COUNTRY),
        "photo":   ("📸 Send your new *profile photo*:", EditProfileState.PHOTO),
        "bio":     ("📝 Write your new *bio* (max 300 chars), or send /skip to clear it:", EditProfileState.BIO),
    }

    if action in prompts:
        prompt, next_state = prompts[action]
        context.user_data["edit_field"] = action
        kb = gender_keyboard() if action == "gender" else ReplyKeyboardRemove()
        await query.message.reply_text(prompt, parse_mode="Markdown", reply_markup=kb)
        return next_state

    return EditProfileState.MENU


async def edit_receive_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if len(name) < 2 or len(name) > 50:
        await update.message.reply_text("Please enter a valid name (2–50 characters).")
        return EditProfileState.NAME
    _update_field(update.effective_user.id, "name", name)
    await update.message.reply_text(f"✅ Name updated to *{name}*.", parse_mode="Markdown")
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_receive_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        age = int(update.message.text.strip())
        if age < 18 or age > 99:
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "⚠️ You must be at least 18 years old to use LovePing Match.\n"
            "Please enter a valid age (18–99)."
        )
        return EditProfileState.AGE
    _update_field(update.effective_user.id, "age", age)
    await update.message.reply_text(f"✅ Age updated to *{age}*.", parse_mode="Markdown")
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_receive_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    gender = update.message.text.strip()
    if gender not in GENDER_OPTIONS:
        await update.message.reply_text("Please choose one of the options.", reply_markup=gender_keyboard())
        return EditProfileState.GENDER
    _update_field(update.effective_user.id, "gender", gender)
    await update.message.reply_text(
        f"✅ Gender updated to *{gender}*.", parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_receive_country(update: Update, context: ContextTypes.DEFAULT_TYPE):
    country = update.message.text.strip()
    if len(country) < 2 or len(country) > 60:
        await update.message.reply_text("Please enter a valid country name.")
        return EditProfileState.COUNTRY
    _update_field(update.effective_user.id, "country", country)
    await update.message.reply_text(f"✅ Country updated to *{country}*.", parse_mode="Markdown")
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text("Please send a photo (not a file or sticker).")
        return EditProfileState.PHOTO
    photo_id = update.message.photo[-1].file_id
    _update_field(update.effective_user.id, "photo_file_id", photo_id)
    await update.message.reply_text("✅ Profile photo updated!")
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_receive_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bio = update.message.text.strip()
    if len(bio) > 300:
        await update.message.reply_text("Bio is too long (max 300 characters). Please shorten it.")
        return EditProfileState.BIO
    _update_field(update.effective_user.id, "bio", bio)
    await update.message.reply_text("✅ Bio updated!")
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_skip_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    _update_field(update.effective_user.id, "bio", "")
    await update.message.reply_text("✅ Bio cleared.")
    await _show_edit_menu(update.message)
    return EditProfileState.MENU


async def edit_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Edit cancelled.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


def _update_field(telegram_id: int, field: str, value):
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=telegram_id).first()
        if user:
            setattr(user, field, value)
            db.commit()
    finally:
        db.close()
