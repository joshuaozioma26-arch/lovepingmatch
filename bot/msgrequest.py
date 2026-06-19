import logging
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler

from .database import SessionLocal, User, MessageRequest
from .helpers import profile_text
from .states import MessageRequestState

logger = logging.getLogger(__name__)

MSG_REQ_WRITE = MessageRequestState.WRITE_MESSAGE


async def start_message_request(update: Update, context: ContextTypes.DEFAULT_TYPE, target_tg_id: int):
    """Called from a callback — prompts the user to write their opening message."""
    db = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        target = db.query(User).filter_by(telegram_id=target_tg_id).first()
        if not me or not target:
            await update.message.reply_text("Could not find that user.")
            return ConversationHandler.END

        # Check if already sent a pending request
        existing = db.query(MessageRequest).filter_by(
            from_user_id=me.id, to_user_id=target.id, status="pending"
        ).first()
        if existing:
            await update.message.reply_text(
                f"⏳ You already sent a message request to *{target.name}*. "
                "Wait for them to respond!",
                parse_mode="Markdown"
            )
            return ConversationHandler.END

        context.user_data["msg_req_target_tg_id"] = target_tg_id
        context.user_data["msg_req_target_name"] = target.name

        await update.message.reply_text(
            f"📩 *Message Request to {target.name}*\n\n"
            "Write a short, friendly opening message (text only, max 500 chars).\n"
            "They'll be able to Accept or Decline your request.\n\n"
            "Send /cancel to abort.",
            parse_mode="Markdown"
        )
    finally:
        db.close()

    return MSG_REQ_WRITE


async def receive_request_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receives the message text, saves the request, notifies the target."""
    msg_text = update.message.text.strip()
    if len(msg_text) > 500:
        await update.message.reply_text("Message too long (max 500 chars). Please shorten it.")
        return MSG_REQ_WRITE
    if len(msg_text) < 2:
        await update.message.reply_text("Message is too short. Write at least a few words!")
        return MSG_REQ_WRITE

    target_tg_id = context.user_data.pop("msg_req_target_tg_id", None)
    target_name = context.user_data.pop("msg_req_target_name", "them")

    if not target_tg_id:
        return ConversationHandler.END

    db = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        target = db.query(User).filter_by(telegram_id=target_tg_id).first()
        if not me or not target:
            await update.message.reply_text("Could not find that user.")
            return ConversationHandler.END

        req = MessageRequest(
            from_user_id=me.id,
            to_user_id=target.id,
            message=msg_text,
        )
        db.add(req)
        db.commit()
        req_id = req.id

        await update.message.reply_text(
            f"✅ Message request sent to *{target.name}*!\n"
            "You'll be notified when they respond. 💘",
            parse_mode="Markdown"
        )

        # Notify target
        sender_text = profile_text(me)
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Accept", callback_data=f"mreq_accept:{req_id}"),
                InlineKeyboardButton("❌ Decline", callback_data=f"mreq_decline:{req_id}"),
            ],
            [InlineKeyboardButton("👤 View Profile", callback_data=f"mreq_view:{me.telegram_id}")],
        ])
        notif = (
            f"📩 *New Message Request!*\n\n"
            f"*{me.name}* wants to chat with you:\n\n"
            f"💬 _{msg_text}_\n\n"
            f"━━━━━━━━━━━━━━\n{sender_text}"
        )
        if me.photo_file_id:
            try:
                await context.bot.send_photo(
                    chat_id=target_tg_id, photo=me.photo_file_id,
                    caption=notif, parse_mode="Markdown", reply_markup=kb
                )
            except Exception:
                await context.bot.send_message(
                    chat_id=target_tg_id, text=notif,
                    parse_mode="Markdown", reply_markup=kb
                )
        else:
            await context.bot.send_message(
                chat_id=target_tg_id, text=notif,
                parse_mode="Markdown", reply_markup=kb
            )
    finally:
        db.close()

    return ConversationHandler.END


async def cancel_message_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("msg_req_target_tg_id", None)
    context.user_data.pop("msg_req_target_name", None)
    await update.message.reply_text("Request cancelled.")
    return ConversationHandler.END


async def handle_request_response(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles Accept / Decline / View callbacks for message requests."""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("mreq_accept:"):
        req_id = int(data.split(":")[1])
        await _accept_request(query, context, req_id)
    elif data.startswith("mreq_decline:"):
        req_id = int(data.split(":")[1])
        await _decline_request(query, context, req_id)
    elif data.startswith("mreq_view:"):
        sender_tg_id = int(data.split(":")[1])
        await _view_request_profile(query, context, sender_tg_id)


async def _accept_request(query, context, req_id: int):
    db = SessionLocal()
    try:
        req = db.query(MessageRequest).filter_by(id=req_id).first()
        if not req or req.status != "pending":
            await query.message.reply_text("This request is no longer active.")
            return

        req.status = "accepted"
        db.commit()

        me = db.query(User).filter_by(id=req.to_user_id).first()
        sender = db.query(User).filter_by(id=req.from_user_id).first()
        if not me or not sender:
            return

        # Open relay chat in both directions
        context.user_data["chatting_with"] = sender.telegram_id
        context.user_data["chatting_with_name"] = sender.name

        await query.message.reply_text(
            f"✅ You accepted *{sender.name}*'s message request!\n"
            f"You are now chatting. Send any message or photo — it will be forwarded.\n"
            f"Send /stopchat to end the conversation.",
            parse_mode="Markdown"
        )

        # Notify sender
        try:
            await context.bot.send_message(
                chat_id=sender.telegram_id,
                text=(
                    f"🎉 *{me.name}* accepted your message request!\n"
                    f"You can now chat. Send them a message below!\n\n"
                    f"_(Reply here — your messages will be forwarded to {me.name})_"
                ),
                parse_mode="Markdown"
            )
            # Set sender's chat context via user_data is not easily done cross-chat,
            # so we notify them to use /matches or the chat button
            await context.bot.send_message(
                chat_id=sender.telegram_id,
                text=f"💬 Use /matches to open your chat with *{me.name}*.",
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.warning(f"Could not notify sender: {e}")
    finally:
        db.close()


async def _decline_request(query, context, req_id: int):
    db = SessionLocal()
    try:
        req = db.query(MessageRequest).filter_by(id=req_id).first()
        if not req or req.status != "pending":
            await query.message.reply_text("This request is no longer active.")
            return

        req.status = "declined"
        db.commit()
        sender = db.query(User).filter_by(id=req.from_user_id).first()
        sender_name = sender.name if sender else "them"
        sender_tg_id = sender.telegram_id if sender else None

        await query.message.reply_text(f"❌ You declined *{sender_name}*'s request.", parse_mode="Markdown")

        if sender_tg_id:
            try:
                me = db.query(User).filter_by(id=req.to_user_id).first()
                await context.bot.send_message(
                    chat_id=sender_tg_id,
                    text=f"😔 *{me.name if me else 'They'}* declined your message request.\nKeep exploring — use /find to meet someone new! 💘",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
    finally:
        db.close()


async def _view_request_profile(query, context, sender_tg_id: int):
    db = SessionLocal()
    try:
        sender = db.query(User).filter_by(telegram_id=sender_tg_id).first()
        if not sender:
            await query.message.reply_text("Profile not found.")
            return
        text = profile_text(sender)
        if sender.photo_file_id:
            await query.message.reply_photo(photo=sender.photo_file_id, caption=text, parse_mode="Markdown")
        else:
            await query.message.reply_text(text, parse_mode="Markdown")
    finally:
        db.close()


async def cmd_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show all pending message requests received by the user."""
    db = SessionLocal()
    try:
        me = db.query(User).filter_by(telegram_id=update.effective_user.id).first()
        if not me:
            await update.message.reply_text("You need a profile first. Use /register. 💘")
            return

        pending = db.query(MessageRequest).filter_by(to_user_id=me.id, status="pending").all()
        if not pending:
            await update.message.reply_text(
                "📭 No pending message requests right now.\n\nUse /find to discover people!"
            )
            return

        await update.message.reply_text(
            f"📩 *{len(pending)} Message Request(s)*\n\nReview and respond below:",
            parse_mode="Markdown"
        )

        for req in pending:
            sender = db.query(User).filter_by(id=req.from_user_id).first()
            if not sender:
                continue
            notif = (
                f"📩 *{sender.name}* wants to chat:\n\n"
                f"💬 _{req.message}_\n\n"
                f"{profile_text(sender)}"
            )
            kb = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✅ Accept", callback_data=f"mreq_accept:{req.id}"),
                    InlineKeyboardButton("❌ Decline", callback_data=f"mreq_decline:{req.id}"),
                ],
            ])
            if sender.photo_file_id:
                await update.message.reply_photo(
                    photo=sender.photo_file_id, caption=notif,
                    parse_mode="Markdown", reply_markup=kb
                )
            else:
                await update.message.reply_text(notif, parse_mode="Markdown", reply_markup=kb)
    finally:
        db.close()
