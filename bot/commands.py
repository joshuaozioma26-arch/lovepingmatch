import logging
from telegram import Update, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler
from sqlalchemy.orm import Session

from .database import SessionLocal, User, Match, Message, Report, MessageRequest
from .states import RegistrationState, GENDER_OPTIONS
from .helpers import (
    gender_keyboard, match_action_keyboard,
    chat_keyboard, profile_text, report_reason_keyboard
)
from .premium import is_founder, is_premium_user, premium_features_text, local_price_str
from .states import PLANS
from .translate import try_translate_message, translations_remaining
from .msgrequest import handle_request_response, cmd_requests

logger = logging.getLogger(__name__)


# ─── /start ──────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
    finally:
        db.close()

    if user:
        founder = is_founder(user.telegram_id)
        badge = " 👑" if founder else ""
        await update.message.reply_text(
            f"💘 Welcome back to *LovePing Match*{badge}, {user.name}!\n\n"
            "• /find — discover new matches\n"
            "• /matches — see your mutual matches\n"
            "• /requests — view message requests\n"
            "• /profile — your profile\n"
            "• /help — all commands",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            "💘 *Welcome to LovePing Match!*\n\n"
            "Find your perfect match — anyone, anywhere in the world. 🌍\n\n"
            "Use /register to create your profile and start meeting people!\n"
            "Type /help to see all commands.",
            parse_mode="Markdown"
        )


# ─── /help ───────────────────────────────────────────────────────────────────

async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💘 *LovePing Match — Commands*\n\n"
        "/start — Welcome message\n"
        "/register — Create your dating profile\n"
        "/editprofile — Update your profile details\n"
        "/find — Browse potential matches\n"
        "/matches — View your mutual matches\n"
        "/requests — View incoming message requests\n"
        "/wholikedme — See who liked you _(founder/premium)_\n"
        "/profile — View your own profile\n"
        "/stopchat — End an active chat session\n"
        "/help — Show this help message\n\n"
        "💡 *Tips*\n"
        "• Like someone and if they like you back — it's a match! 🎉\n"
        "• Use 📩 *Request* on any profile to message them without matching.\n"
        "• Messages between different languages are translated automatically. 🌐\n"
        "• Be respectful and kind — love starts with kindness. 💚",
        parse_mode="Markdown"
    )


# ─── /profile ────────────────────────────────────────────────────────────────

async def cmd_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not user:
            await update.message.reply_text("You don't have a profile yet. Use /register! 💘")
            return

        text = profile_text(user)
        mutual_count = (
            db.query(Match)
            .filter(Match.is_mutual == True)
            .filter((Match.from_user_id == user.id) | (Match.to_user_id == user.id))
            .count()
        )
        founder = is_founder(user.telegram_id)
        remaining = translations_remaining(user, is_founder=founder)
        text += (
            f"\n\n✨ *{mutual_count} mutual match(es)*"
            f"\n🌐 Translations today: *{remaining}* remaining"
        )
        if founder or is_premium_user(user):
            text += f"\n\n{premium_features_text(user)}"

        if user.photo_file_id:
            await update.message.reply_photo(
                photo=user.photo_file_id, caption=text, parse_mode="Markdown"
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
        if age < 18:
            await update.message.reply_text(
                "💙 We're sorry — LovePing Match is only for adults aged 18 and over.\n\n"
                "We hope to welcome you when you're older! 🙏"
            )
            return ConversationHandler.END
        if age > 99:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Please enter a valid age (18–99).")
        return RegistrationState.AGE
    context.user_data["age"] = age
    await update.message.reply_text("How do you identify?", reply_markup=gender_keyboard())
    return RegistrationState.GENDER


async def reg_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    gender = update.message.text.strip()
    if gender not in GENDER_OPTIONS:
        await update.message.reply_text("Please choose one of the options.", reply_markup=gender_keyboard())
        return RegistrationState.GENDER
    context.user_data["gender"] = gender
    await update.message.reply_text(
        "🌍 Which country are you from?\n\nJust type your country name:",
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
        "📸 Please send a clear *photo* of yourself.",
        parse_mode="Markdown"
    )
    return RegistrationState.PHOTO


async def reg_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text("Please send a photo (not a file or sticker).")
        return RegistrationState.PHOTO
    context.user_data["photo_file_id"] = update.message.photo[-1].file_id
    await update.message.reply_text(
        "✨ Great! Now write a short *bio* (or send /skip):",
        parse_mode="Markdown"
    )
    return RegistrationState.BIO


async def reg_bio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bio = update.message.text.strip()
    if bio.startswith("/skip"):
        bio = ""
    elif len(bio) > 300:
        await update.message.reply_text("Bio is too long (max 300 characters).")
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

    founder = is_founder(tg_user.id)
    extra = "\n\n👑 *Founder account activated* — all premium features are yours permanently!" if founder else ""
    await update.message.reply_text(
        f"🎉 *Your LovePing profile is live, {data['name']}!*{extra}\n\n"
        "Use /find to start discovering matches. Love is just a ping away! 💘",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )


async def reg_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Registration cancelled. Use /register to start again.",
                                    reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


# ─── /find — worldwide, no priority sorting ──────────────────────────────────

async def cmd_find(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text("You need a profile first! Use /register. 💘")
            return

        already_seen = {
            m.to_user_id for m in db.query(Match).filter_by(from_user_id=me.id).all()
        }
        already_seen.add(me.id)

        # Worldwide — no country filter or priority; founder appears first
        candidates = (
            db.query(User)
            .filter(User.id.notin_(already_seen))
            .filter(User.is_active == True)
            .order_by(User.created_at.desc())
            .all()
        )

        # Founder boost: put founders at the top (if any other founders exist)
        candidates.sort(key=lambda u: 0 if is_founder(u.telegram_id) else 1)

        if not candidates:
            await update.message.reply_text(
                "😢 No new profiles to show right now. Check back soon!\n\n"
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
            photo=candidate.photo_file_id, caption=text,
            parse_mode="Markdown", reply_markup=kb
        )
    else:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


# ─── /matches ────────────────────────────────────────────────────────────────

async def cmd_matches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text("You need a profile first! Use /register. 💘")
            return

        mutual = (
            db.query(Match)
            .filter(Match.is_mutual == True)
            .filter((Match.from_user_id == me.id) | (Match.to_user_id == me.id))
            .all()
        )

        if not mutual:
            await update.message.reply_text(
                "💔 No mutual matches yet.\n\nUse /find to browse and like someone! 💘"
            )
            return

        await update.message.reply_text(
            f"💘 *Your Matches ({len(mutual)})*\n\nTap to chat, unmatch, or report.",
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
                [InlineKeyboardButton("💬 Chat",    callback_data=f"chat:{partner.telegram_id}"),
                 InlineKeyboardButton("💔 Unmatch", callback_data=f"unmatch:{partner.telegram_id}")],
                [InlineKeyboardButton("🚩 Report",  callback_data=f"report:{partner.telegram_id}")],
            ])
            if partner.photo_file_id:
                await update.message.reply_photo(
                    photo=partner.photo_file_id, caption=text,
                    parse_mode="Markdown", reply_markup=kb
                )
            else:
                await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)
    finally:
        db.close()


# ─── /wholikedme (founder / premium) ─────────────────────────────────────────

async def cmd_wholikedme(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text("You need a profile first! Use /register. 💘")
            return

        founder = is_founder(me.telegram_id)
        if not founder and not is_premium_user(me):
            await update.message.reply_text(
                "👑 *Who Liked You* is a premium feature.\n\n"
                "Upgrade to see everyone who liked your profile!\n"
                "_(Paystack premium coming soon)_",
                parse_mode="Markdown"
            )
            return

        # One-way likes (not yet mutual)
        one_way = (
            db.query(Match)
            .filter_by(to_user_id=me.id, is_mutual=False)
            .order_by(Match.created_at.desc())
            .all()
        )
        if not one_way:
            await update.message.reply_text(
                "😊 Nobody has liked you yet — but your profile looks great!\n"
                "Use /find to browse and like people. 💘"
            )
            return

        await update.message.reply_text(
            f"💌 *{len(one_way)} person(s) liked your profile!*\n\n"
            "Like them back to create a mutual match 💘",
            parse_mode="Markdown"
        )
        for m in one_way[:10]:  # Cap at 10 cards at once
            liker = db.query(User).filter_by(id=m.from_user_id).first()
            if not liker or not liker.is_active:
                continue
            text = profile_text(liker)
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("💚 Like Back", callback_data=f"like:{liker.telegram_id}"),
                 InlineKeyboardButton("❌ Skip",       callback_data=f"skip:{liker.telegram_id}")],
            ])
            if liker.photo_file_id:
                await update.message.reply_photo(
                    photo=liker.photo_file_id, caption=text,
                    parse_mode="Markdown", reply_markup=kb
                )
            else:
                await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)
    finally:
        db.close()


# ─── /unmatch ────────────────────────────────────────────────────────────────

async def cmd_unmatch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text("You need a profile first! Use /register. 💘")
            return

        mutual = (
            db.query(Match)
            .filter(Match.is_mutual == True)
            .filter((Match.from_user_id == me.id) | (Match.to_user_id == me.id))
            .all()
        )
        if not mutual:
            await update.message.reply_text("💔 You have no mutual matches to unmatch from.")
            return

        await update.message.reply_text(
            "💔 *Who would you like to unmatch?*", parse_mode="Markdown"
        )
        for match in mutual:
            partner = (
                db.query(User).filter_by(id=match.to_user_id).first()
                if match.from_user_id == me.id
                else db.query(User).filter_by(id=match.from_user_id).first()
            )
            if not partner:
                continue
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    f"💔 Unmatch {partner.name}",
                    callback_data=f"unmatch:{partner.telegram_id}"
                )
            ]])
            await update.message.reply_text(
                f"*{partner.name}*, {partner.age} — {partner.country}",
                parse_mode="Markdown", reply_markup=kb
            )
    finally:
        db.close()


# ─── /report ─────────────────────────────────────────────────────────────────

async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text("You need a profile first! Use /register. 💘")
            return

        interacted_ids = set()
        for m in db.query(Match).filter(
            (Match.from_user_id == me.id) | (Match.to_user_id == me.id)
        ).all():
            interacted_ids.add(m.to_user_id if m.from_user_id == me.id else m.from_user_id)

        if not interacted_ids:
            await update.message.reply_text(
                "🚩 To report someone, first browse profiles with /find."
            )
            return

        rows = []
        for uid in interacted_ids:
            person = db.query(User).filter_by(id=uid).first()
            if person:
                rows.append([InlineKeyboardButton(
                    f"🚩 Report {person.name}",
                    callback_data=f"report:{person.telegram_id}"
                )])
        if not rows:
            await update.message.reply_text("No users to report at the moment.")
            return
        rows.append([InlineKeyboardButton("❌ Cancel", callback_data="report_cancel")])
        await update.message.reply_text(
            "🚩 *Report a User*\n\nWho would you like to report?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(rows)
        )
    finally:
        db.close()


# ─── /stopchat ───────────────────────────────────────────────────────────────

async def cmd_stopchat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    partner_name = context.user_data.pop("chatting_with_name", "your match")
    context.user_data.pop("chatting_with", None)
    await update.message.reply_text(
        f"Chat with *{partner_name}* ended. Use /find to discover more matches! 💘",
        parse_mode="Markdown"
    )


# ─── Callback query router ────────────────────────────────────────────────────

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
    elif data.startswith("unmatch:"):
        await _handle_unmatch(query, context, int(data.split(":")[1]))
    elif data.startswith("report:"):
        await _handle_report_select(query, context, int(data.split(":")[1]))
    elif data.startswith("report_reason:"):
        _, target_tg_id, *reason_parts = data.split(":")
        reason = ":".join(reason_parts).replace("_", " ").replace("-", "/")
        await _handle_report_submit(query, context, int(target_tg_id), reason)
    elif data == "report_cancel":
        await query.message.reply_text("Report cancelled.")
    elif data.startswith("msgreq:"):
        await _handle_msgreq_prompt(query, context, int(data.split(":")[1]))
    elif data.startswith("mreq_"):
        await handle_request_response(update, context)
    elif data.startswith("buy:"):
        await handle_buy_callback(update, context)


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
            reverse = db.query(Match).filter_by(from_user_id=target.id, to_user_id=me.id).first()
            if reverse:
                match.is_mutual = True
                reverse.is_mutual = True
                db.commit()
                await query.message.reply_text(
                    f"🎉 *It's a Match!*\n\nYou and *{target.name}* liked each other! 💬",
                    parse_mode="Markdown",
                    reply_markup=chat_keyboard(target.telegram_id)
                )
                try:
                    await context.bot.send_message(
                        chat_id=target.telegram_id,
                        text=f"🎉 *It's a Match!*\n\nYou and *{me.name}* liked each other! 💬",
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
            "😊 You've seen everyone for now! Come back later.\nUse /find again to refresh."
        )
        return

    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        candidate = db.query(User).filter_by(id=candidates[idx]).first()
        if candidate and candidate.is_active:
            await _show_candidate(query, context, db, me, candidate)
        else:
            await _handle_next(query, context)
    finally:
        db.close()


async def _handle_start_chat(query, context, partner_tg_id: int):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        partner = db.query(User).filter_by(telegram_id=partner_tg_id).first()
        if not me or not partner:
            await query.message.reply_text("Could not find that user.")
            return
        is_match = (
            db.query(Match).filter_by(from_user_id=me.id, to_user_id=partner.id, is_mutual=True).first()
        ) or (
            db.query(Match).filter_by(from_user_id=partner.id, to_user_id=me.id, is_mutual=True).first()
        )
        # Also allow if a message request was accepted
        accepted_req = (
            db.query(MessageRequest)
            .filter_by(status="accepted")
            .filter(
                ((MessageRequest.from_user_id == me.id) & (MessageRequest.to_user_id == partner.id)) |
                ((MessageRequest.from_user_id == partner.id) & (MessageRequest.to_user_id == me.id))
            ).first()
        )
        if not is_match and not accepted_req:
            await query.message.reply_text("You can only chat with mutual matches or accepted requests.")
            return
        context.user_data["chatting_with"] = partner_tg_id
        context.user_data["chatting_with_name"] = partner.name
        await query.message.reply_text(
            f"💬 You are now chatting with *{partner.name}*.\n"
            "Send any message or photo — it'll be forwarded.\n"
            "Messages in different languages are translated automatically 🌐\n"
            "Send /stopchat to end.",
            parse_mode="Markdown"
        )
    finally:
        db.close()


async def _handle_stop_chat(query, context):
    partner_name = context.user_data.pop("chatting_with_name", "your match")
    context.user_data.pop("chatting_with", None)
    await query.message.reply_text(
        f"Chat with *{partner_name}* ended. Use /find for more matches! 💘",
        parse_mode="Markdown"
    )


async def _handle_unmatch(query, context, partner_tg_id: int):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        partner = db.query(User).filter_by(telegram_id=partner_tg_id).first()
        if not me or not partner:
            await query.message.reply_text("Could not find that user.")
            return
        for m in db.query(Match).filter(
            ((Match.from_user_id == me.id) & (Match.to_user_id == partner.id)) |
            ((Match.from_user_id == partner.id) & (Match.to_user_id == me.id))
        ).all():
            db.delete(m)
        db.commit()
        if context.user_data.get("chatting_with") == partner_tg_id:
            context.user_data.pop("chatting_with", None)
            context.user_data.pop("chatting_with_name", None)
        await query.message.reply_text(
            f"💔 You've unmatched *{partner.name}*.\nUse /find to discover new people! 💘",
            parse_mode="Markdown"
        )
        try:
            await context.bot.send_message(
                chat_id=partner.telegram_id,
                text="💔 A connection has ended. Use /find to discover new matches! 💘"
            )
        except Exception:
            pass
    finally:
        db.close()


async def _handle_report_select(query, context, target_tg_id: int):
    db: Session = SessionLocal()
    try:
        target = db.query(User).filter_by(telegram_id=target_tg_id).first()
        if not target:
            await query.message.reply_text("Could not find that user.")
            return
        await query.message.reply_text(
            f"🚩 *Reporting {target.name}*\n\nWhat is the reason?",
            parse_mode="Markdown",
            reply_markup=report_reason_keyboard(target_tg_id)
        )
    finally:
        db.close()


async def _handle_report_submit(query, context, target_tg_id: int, reason: str):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        target = db.query(User).filter_by(telegram_id=target_tg_id).first()
        if not me or not target:
            await query.message.reply_text("Could not complete the report.")
            return
        report = Report(reporter_id=me.id, reported_id=target.id, reason=reason)
        db.add(report)
        db.commit()
        await query.message.reply_text(
            f"✅ *Report submitted.*\n\nThank you for helping keep LovePing safe. "
            f"We will review *{target.name}*'s profile.\n\n"
            "You can also /unmatch to remove them from your matches.",
            parse_mode="Markdown"
        )
    finally:
        db.close()


# ─── Message Request — prompt from /find ─────────────────────────────────────

async def _handle_msgreq_prompt(query, context, target_tg_id: int):
    """Stores target and prompts user to write their opening message."""
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=query.from_user.id).first()
        target = db.query(User).filter_by(telegram_id=target_tg_id).first()
        if not me or not target:
            await query.message.reply_text("Could not find that user.")
            return

        # Already sent a pending request?
        existing = db.query(MessageRequest).filter_by(
            from_user_id=me.id, to_user_id=target.id, status="pending"
        ).first()
        if existing:
            await query.message.reply_text(
                f"⏳ You already sent a request to *{target.name}*. Wait for their response!",
                parse_mode="Markdown"
            )
            return

        context.user_data["msg_req_pending"] = target_tg_id
        context.user_data["msg_req_target_name"] = target.name
        await query.message.reply_text(
            f"📩 *Message Request to {target.name}*\n\n"
            "Write your opening message (max 500 chars).\n"
            "They'll receive a notification with Accept / Decline.\n\n"
            "Send /cancel_req to abort.",
            parse_mode="Markdown"
        )
    finally:
        db.close()


async def cmd_cancel_req(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("msg_req_pending", None)
    context.user_data.pop("msg_req_target_name", None)
    await update.message.reply_text("Message request cancelled.")


# ─── Message relay with auto-translation ─────────────────────────────────────

async def relay_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # ── Pending message request ───────────────────────────────────────────────
    pending_target_tg_id = context.user_data.get("msg_req_pending")
    if pending_target_tg_id and update.message.text:
        await _send_message_request_inline(update, context, pending_target_tg_id)
        return

    # ── Active chat relay ─────────────────────────────────────────────────────
    partner_tg_id = context.user_data.get("chatting_with")
    if not partner_tg_id:
        return

    db: Session = SessionLocal()
    try:
        sender = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        recipient = db.query(User).filter_by(telegram_id=partner_tg_id).first()
        if not sender or not recipient:
            return
        sender_name = sender.name
        sender_is_founder = is_founder(sender.telegram_id)
    finally:
        db.close()

    header = f"💌 *{sender_name}:*\n"

    try:
        if update.message.photo:
            photo_id = update.message.photo[-1].file_id
            caption = update.message.caption or ""
            await context.bot.send_photo(
                chat_id=partner_tg_id, photo=photo_id,
                caption=f"{header}{caption}", parse_mode="Markdown"
            )
            await update.message.reply_text("✅ Photo sent!")

        elif update.message.text:
            text = update.message.text

            # Auto-translate
            db2: Session = SessionLocal()
            try:
                sender2 = db2.query(User).filter_by(telegram_id=update.effective_user.id).first()
                recipient2 = db2.query(User).filter_by(telegram_id=partner_tg_id).first()
                translated, note = try_translate_message(
                    text, sender2, recipient2, db2,
                    is_founder_sender=sender_is_founder
                )
            finally:
                db2.close()

            # Send original to recipient
            msg_to_send = f"{header}{text}"
            if translated:
                msg_to_send += f"\n\n{note}\n_{translated}_"

            await context.bot.send_message(
                chat_id=partner_tg_id, text=msg_to_send, parse_mode="Markdown"
            )
            await update.message.reply_text("✅ Sent!")
    except Exception as e:
        logger.warning(f"Could not relay message: {e}")
        await update.message.reply_text(
            "⚠️ Could not deliver your message. The other user may have blocked the bot."
        )


async def _send_message_request_inline(update: Update, context: ContextTypes.DEFAULT_TYPE, target_tg_id: int):
    """Called from relay when msg_req_pending is set."""
    from .msgrequest import receive_request_message as _recv
    # Temporarily mimic the ConversationHandler state by calling directly
    msg_text = update.message.text.strip()
    if len(msg_text) > 500:
        await update.message.reply_text("Message too long (max 500 chars). Please shorten it.")
        return
    if len(msg_text) < 2:
        await update.message.reply_text("Message too short. Write at least a few words!")
        return

    context.user_data["msg_req_target_tg_id"] = target_tg_id
    # Clear pending flag before dispatching
    context.user_data.pop("msg_req_pending", None)
    context.user_data.pop("msg_req_target_name", None)
    # Call the shared handler
    await _recv(update, context)


# ─── /premium ─────────────────────────────────────────────────────────────────

async def cmd_premium(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db: Session = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        country = me.country if me else ""
        founder = is_founder(update.effective_user.id)
        already_premium = me and is_premium_user(me) if me else False
    finally:
        db.close()

    # ── Founder: special message ──────────────────────────────────────────────
    if founder:
        await update.message.reply_text(
            "👑 *You're the LovePing Founder!*\n\n"
            "All premium features are yours permanently — no payment needed:\n\n"
            "✅ Unlimited likes\n"
            "✅ See who liked you (/wholikedme)\n"
            "✅ Profile boost (shown first in /find)\n"
            "✅ Unlimited auto-translation in chat\n\n"
            "Thank you for building LovePing. 💘",
            parse_mode="Markdown"
        )
        return

    # ── Already premium ───────────────────────────────────────────────────────
    if already_premium:
        exp = me.premium_expires_at.strftime("%d %b %Y") if me.premium_expires_at else "?"
        await update.message.reply_text(
            f"⭐ *You're already Premium!*\n\n"
            f"Your plan is active until *{exp}*.\n\n"
            "Enjoy your benefits:\n"
            "✅ Unlimited likes\n"
            "✅ See who liked you (/wholikedme)\n"
            "✅ Profile boost\n"
            "✅ Unlimited chat translation 🌐\n\n"
            "Your premium will be renewed automatically when it expires.",
            parse_mode="Markdown"
        )
        return

    # ── Plan cards ────────────────────────────────────────────────────────────
    weekly  = local_price_str("weekly",  country)
    monthly = local_price_str("monthly", country)
    yearly  = local_price_str("yearly",  country)

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💳 Weekly  — {weekly}",  callback_data="buy:weekly")],
        [InlineKeyboardButton(f"💳 Monthly — {monthly}", callback_data="buy:monthly")],
        [InlineKeyboardButton(f"💎 Yearly  — {yearly}",  callback_data="buy:yearly")],
    ])

    await update.message.reply_text(
        "💎 *LovePing Match Premium*\n\n"
        "Unlock everything with a Premium plan:\n\n"
        "✅ *Unlimited likes* — like as many people as you want\n"
        "✅ *See who liked you* — never miss a connection\n"
        "✅ *Profile boost* — appear first in /find results\n"
        "✅ *Unlimited translation* — chat in any language 🌐\n\n"
        "━━━━━━━━━━━━━━\n"
        f"📅 *Weekly*  — {weekly}\n"
        f"🗓 *Monthly* — {monthly}\n"
        f"🏆 *Yearly*  — {yearly} _(best value)_\n"
        "━━━━━━━━━━━━━━\n\n"
        "💳 Payments powered by *Paystack* — secure, fast, and supports cards, bank transfer & USSD.\n\n"
        "Tap a plan to subscribe 👇",
        parse_mode="Markdown",
        reply_markup=kb
    )


async def handle_buy_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles buy:weekly / buy:monthly / buy:yearly callbacks."""
    query = update.callback_query
    await query.answer()
    plan_key = query.data.split(":")[1]
    plan = PLANS.get(plan_key)
    if not plan:
        return

    import os
    has_paystack = bool(os.environ.get("PAYSTACK_SECRET_KEY"))
    if not has_paystack:
        await query.message.reply_text(
            f"⏳ *Payment coming soon!*\n\n"
            f"The *{plan['label']}* plan (₦{plan['price_ngn']:,}) will be available once Paystack is connected.\n\n"
            "We'll notify all users when payments go live! 💘",
            parse_mode="Markdown"
        )
        return

    # Paystack live — generate payment link (placeholder for full integration)
    await query.message.reply_text(
        f"💳 Redirecting you to pay for the *{plan['label']}* plan (₦{plan['price_ngn']:,})…\n\n"
        "_(Paystack checkout link will appear here once fully integrated)_",
        parse_mode="Markdown"
    )
