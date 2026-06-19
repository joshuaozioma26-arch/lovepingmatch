import logging
from telegram import Update, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler
from sqlalchemy.orm import Session

from .database import SessionLocal, User, Match, Message
from .states import RegistrationState, ChatState
from .helpers import (
    gender_keyboard, looking_for_keyboard, match_action_keyboard,
    chat_keyboard, profile_text
)

logger = logging.getLogger(__name__)

# ─── /start ──────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
    finally:
        db.close()

    if user:
        await update.message.reply_text(
            f"💘 Welcome back to *LovePing Match*, {user.name}!\n\n"
            "Use /find to discover new matches, /profile to view your profile, or /help for all commands.",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            "💘 *Welcome to LovePing Match!*\n\n"
            "Find your perfect match globally — with a special focus on Nigeria, Mexico, USA, Peru and Ecuador.\n\n"
            "To get started, use /register to create your profile.\n"
            "Type /help to see all available commands.",
            parse_mode="Markdown"
        )


# ─── /help ───────────────────────────────────────────────────────────────────

async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💘 *LovePing Match — Commands*\n\n"
        "/start — Welcome message\n"
        "/register — Create or update your dating profile\n"
        "/find — Browse potential matches\n"
        "/profile — View your own profile\n"
        "/help — Show this help message\n\n"
        "💡 *Tips*\n"
        "• Like someone and if they like you back, it's a match! 🎉\n"
        "• Matched users can chat and send photos directly in Telegram.\n"
        "• Be respectful and kind — love starts with kindness. 💚",
        parse_mode="Markdown"
    )


# ─── /profile ────────────────────────────────────────────────────────────────

async def cmd_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not user:
            await update.message.reply_text(
                "You don't have a profile yet. Use /register to create one! 💘"
            )
            return

        text = profile_text(user)
        mutual_matches = (
            db.query(Match)
            .filter(Match.is_mutual == True)
            .filter(
                ((Match.from_user_id == user.id) | (Match.to_user_id == user.id))
            )
            .count()
        )
        text += f"\n\n✨ *{mutual_matches} mutual match(es)*"

        if user.photo_file_id:
            await update.message.reply_photo(
                photo=user.photo_file_id,
                caption=text,
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(text, parse_mode="Markdown")
    finally:
        db.close()


# ─── /register ───────────────────────────────────────────────────────────────

async def cmd_register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "💘 Let's set up your *LovePing Match* profile!\n\n"
        "What's your *first name*? (This is what other users will see)",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )
    return RegistrationState.NAME


async def reg_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if len(name) < 2 or len(name) > 50:
        await update.message.reply_text("Please enter a valid name (2–50 characters).")
        return RegistrationState.NAME
    context.user_data["name"] = name
    await update.message.reply_text(
        f"Nice to meet you, *{name}*! 👋\n\nHow old are you?",
        parse_mode="Markdown"
    )
    return RegistrationState.AGE


async def reg_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        age = int(update.message.text.strip())
        if age < 18 or age > 99:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Please enter a valid age between 18 and 99.")
        return RegistrationState.AGE
    context.user_data["age"] = age
    await update.message.reply_text(
        "How do you identify?",
        reply_markup=gender_keyboard()
    )
    return RegistrationState.GENDER


async def reg_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from .states import GENDER_OPTIONS
    gender = update.message.text.strip()
    if gender not in GENDER_OPTIONS:
        await update.message.reply_text(
            "Please choose one of the options below.",
            reply_markup=gender_keyboard()
        )
        return RegistrationState.GENDER
    context.user_data["gender"] = gender
    await update.message.reply_text(
        "🌍 Which country are you from?\n\nJust type your country name (e.g. Nigeria, Mexico, USA, Peru, Ecuador…)",
        reply_markup=ReplyKeyboardRemove()
    )
    return RegistrationState.COUNTRY


async def reg_country(update: Update, context: ContextTypes.DEFAULT_TYPE):
    country = update.message.text.strip()
    if len(country) < 2 or len(country) > 60:
        await update.message.reply_text("Please enter a valid country name.")
        return RegistrationState.COUNTRY
    context.user_data["country"] = country
    await update.message.reply_text(
        "📸 Please send a clear *photo* of yourself — this will be shown on your profile.",
        parse_mode="Markdown"
    )
    return RegistrationState.PHOTO


async def reg_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text("Please send a photo (not a file or sticker).")
        return RegistrationState.PHOTO
    photo_file_id = update.message.photo[-1].file_id
    context.user_data["photo_file_id"] = photo_file_id
    await update.message.reply_text(
        "✨ Great photo! Now write a short *bio* about yourself — what are you passionate about? "
        "What makes you unique? (or send /skip to skip)",
        parse_mode="Markdown"
    )
    return RegistrationState.BIO


async def reg_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bio = update.message.text.strip()
    if bio.startswith("/skip"):
        bio = ""
    elif len(bio) > 300:
        await update.message.reply_text("Bio is too long. Please keep it under 300 characters.")
        return RegistrationState.BIO
    context.user_data["bio"] = bio
    await _save_profile(update, context)
    return ConversationHandler.END


async def reg_skip_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["bio"] = ""
    await _save_profile(update, context)
    return ConversationHandler.END


async def _save_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = context.user_data
    tg_user = update.effective_user
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=tg_user.id).first()
        if user:
            user.name = data["name"]
            user.age = data["age"]
            user.gender = data["gender"]
            user.country = data["country"]
            user.photo_file_id = data.get("photo_file_id")
            user.bio = data.get("bio", "")
            user.username = tg_user.username
        else:
            user = User(
                telegram_id=tg_user.id,
                username=tg_user.username,
                name=data["name"],
                age=data["age"],
                gender=data["gender"],
                country=data["country"],
                photo_file_id=data.get("photo_file_id"),
                bio=data.get("bio", ""),
            )
            db.add(user)
        db.commit()
    finally:
        db.close()

    await update.message.reply_text(
        f"🎉 *Your LovePing profile is live, {data['name']}!*\n\n"
        "Use /find to start discovering matches. Love is just a ping away! 💘",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )


async def reg_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Registration cancelled. Use /register to start again.",
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END


# ─── /find ───────────────────────────────────────────────────────────────────

async def cmd_find(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text(
                "You need a profile first! Use /register to create one. 💘"
            )
            return

        # IDs already liked or already mutual
        already_liked = {
            m.to_user_id for m in db.query(Match).filter_by(from_user_id=me.id).all()
        }
        already_liked.add(me.id)

        # Priority: same priority countries first, then everyone else
        PRIORITY = ["nigeria", "mexico", "united states", "usa", "peru", "ecuador"]

        def country_priority(u):
            return 0 if u.country.lower() in PRIORITY else 1

        candidates = (
            db.query(User)
            .filter(User.id.notin_(already_liked))
            .filter(User.is_active == True)
            .all()
        )
        candidates.sort(key=country_priority)

        if not candidates:
            await update.message.reply_text(
                "😢 No new profiles to show right now. Check back later or share LovePing with friends!\n\n"
                "Use /profile to view your own profile."
            )
            return

        context.user_data["candidates"] = [c.id for c in candidates]
        context.user_data["candidate_index"] = 0
        await _show_candidate(update, context, db, me, candidates[0])
    finally:
        db.close()


async def _show_candidate(update, context, db, me, candidate):
    text = profile_text(candidate)
    kb = match_action_keyboard(candidate.telegram_id)
    if candidate.photo_file_id:
        await update.message.reply_photo(
            photo=candidate.photo_file_id,
            caption=text,
            parse_mode="Markdown",
            reply_markup=kb
        )
    else:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


# ─── Callback query handler (like / skip / next / chat / stopchat) ───────────

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("like:"):
        await _handle_like(query, context, int(data.split(":")[1]))
    elif data.startswith("skip:") or data.startswith("next:"):
        await _handle_next(query, context)
    elif data.startswith("chat:"):
        await _handle_start_chat(query, context, int(data.split(":")[1]))
    elif data == "stopchat":
        await _handle_stop_chat(query, context)


async def _handle_like(query, context, target_tg_id: int):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        target = db.query(User).filter_by(telegram_id=target_tg_id).first()
        if not me or not target:
            return

        existing = db.query(Match).filter_by(from_user_id=me.id, to_user_id=target.id).first()
        if not existing:
            match = Match(from_user_id=me.id, to_user_id=target.id)
            db.add(match)

            # Check reverse like → mutual match
            reverse = db.query(Match).filter_by(from_user_id=target.id, to_user_id=me.id).first()
            if reverse:
                match.is_mutual = True
                reverse.is_mutual = True
                db.commit()

                # Notify both users
                mutual_text = (
                    f"🎉 *It's a Match!*\n\n"
                    f"You and *{target.name}* liked each other!\n"
                    f"You can now chat. Use the button below to send a message. 💬"
                )
                await query.message.reply_text(
                    mutual_text,
                    parse_mode="Markdown",
                    reply_markup=chat_keyboard(target.telegram_id)
                )
                # Notify the other user
                try:
                    await context.bot.send_message(
                        chat_id=target.telegram_id,
                        text=(
                            f"🎉 *It's a Match!*\n\n"
                            f"You and *{me.name}* liked each other!\n"
                            f"You can now chat. 💬"
                        ),
                        parse_mode="Markdown",
                        reply_markup=chat_keyboard(me.telegram_id)
                    )
                except Exception:
                    pass
            else:
                db.commit()
                await query.message.reply_text(
                    f"💚 You liked *{target.name}*! If they like you back, it's a match! 💘",
                    parse_mode="Markdown"
                )
    finally:
        db.close()

    await _handle_next(query, context)


async def _handle_next(query, context):
    candidates = context.user_data.get("candidates", [])
    idx = context.user_data.get("candidate_index", 0) + 1
    context.user_data["candidate_index"] = idx

    if idx >= len(candidates):
        await query.message.reply_text(
            "😊 You've seen everyone for now! Come back later for new profiles.\n"
            "Use /find again to refresh."
        )
        return

    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        candidate = db.query(User).filter_by(id=candidates[idx]).first()
        if candidate:
            await _show_candidate(query, context, db, me, candidate)
        else:
            await _handle_next(query, context)
    finally:
        db.close()


# ─── In-bot chat relay ────────────────────────────────────────────────────────

async def _handle_start_chat(query, context, partner_tg_id: int):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        partner = db.query(User).filter_by(telegram_id=partner_tg_id).first()
        if not me or not partner:
            await query.message.reply_text("Could not find that user.")
            return

        # Verify mutual match
        is_match = (
            db.query(Match)
            .filter_by(from_user_id=me.id, to_user_id=partner.id, is_mutual=True)
            .first()
        ) or (
            db.query(Match)
            .filter_by(from_user_id=partner.id, to_user_id=me.id, is_mutual=True)
            .first()
        )
        if not is_match:
            await query.message.reply_text("You can only chat with mutual matches.")
            return

        context.user_data["chatting_with"] = partner_tg_id
        context.user_data["chatting_with_name"] = partner.name
        await query.message.reply_text(
            f"💬 You are now chatting with *{partner.name}*.\n"
            "Send any message or photo — it will be forwarded to them.\n"
            "Send /stopchat to end the conversation.",
            parse_mode="Markdown"
        )
    finally:
        db.close()


async def _handle_stop_chat(query, context):
    partner_name = context.user_data.pop("chatting_with_name", "your match")
    context.user_data.pop("chatting_with", None)
    await query.message.reply_text(
        f"Chat with *{partner_name}* ended. Use /find to discover more matches! 💘",
        parse_mode="Markdown"
    )


async def cmd_matches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text(
                "You need a profile first! Use /register to create one. 💘"
            )
            return

        mutual = (
            db.query(Match)
            .filter(Match.is_mutual == True)
            .filter(
                (Match.from_user_id == me.id) | (Match.to_user_id == me.id)
            )
            .all()
        )

        if not mutual:
            await update.message.reply_text(
                "💔 No mutual matches yet.\n\nUse /find to browse profiles and like someone — "
                "when they like you back, it's a match! 💘"
            )
            return

        await update.message.reply_text(
            f"💘 *Your Matches ({len(mutual)})*\n\nTap a name to start chatting!",
            parse_mode="Markdown"
        )

        for match in mutual:
            partner = (
                db.query(User).filter_by(id=match.to_user_id).first()
                if match.from_user_id == me.id
                else db.query(User).filter_by(id=match.from_user_id).first()
            )
            if not partner:
                continue

            text = profile_text(partner)
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    "💬 Chat with " + partner.name,
                    callback_data=f"chat:{partner.telegram_id}"
                )]
            ])

            if partner.photo_file_id:
                await update.message.reply_photo(
                    photo=partner.photo_file_id,
                    caption=text,
                    parse_mode="Markdown",
                    reply_markup=kb
                )
            else:
                await update.message.reply_text(
                    text,
                    parse_mode="Markdown",
                    reply_markup=kb
                )
    finally:
        db.close()


async def cmd_stopchat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    partner_name = context.user_data.pop("chatting_with_name", "your match")
    context.user_data.pop("chatting_with", None)
    await update.message.reply_text(
        f"Chat with *{partner_name}* ended. Use /find to discover more matches! 💘",
        parse_mode="Markdown"
    )


# ─── Message relay (active chat) ─────────────────────────────────────────────

async def relay_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    partner_tg_id = context.user_data.get("chatting_with")
    if not partner_tg_id:
        return  # Not in a chat session, ignore

    db: Session = SessionLocal()
    try:
        sender = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not sender:
            return
        sender_name = sender.name
    finally:
        db.close()

    header = f"💌 *Message from {sender_name}:*\n"

    try:
        if update.message.photo:
            photo_id = update.message.photo[-1].file_id
            caption = update.message.caption or ""
            await context.bot.send_photo(
                chat_id=partner_tg_id,
                photo=photo_id,
                caption=f"{header}{caption}",
                parse_mode="Markdown"
            )
        elif update.message.text:
            await context.bot.send_message(
                chat_id=partner_tg_id,
                text=f"{header}{update.message.text}",
                parse_mode="Markdown"
            )
        await update.message.reply_text("✅ Message sent!")
    except Exception as e:
        logger.warning(f"Could not relay message: {e}")
        await update.message.reply_text(
            "⚠️ Could not deliver your message. The other user may have blocked the bot."
        )
