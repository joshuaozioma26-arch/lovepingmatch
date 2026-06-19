import os
import logging
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ContextTypes, ConversationHandler

from .database import SessionLocal, User, Match, Report

logger = logging.getLogger(__name__)

# ─── Admin auth state ─────────────────────────────────────────────────────────

ADMIN_LOGIN      = 1
ADMIN_MENU       = 2
ADMIN_BROADCAST  = 3

REPORTS_PER_PAGE = 5


def _check_password(entered: str) -> bool:
    correct = os.environ.get("ADMIN_PASSWORD", "")
    return entered.strip() == correct


def _is_authed(context) -> bool:
    return context.user_data.get("admin_authed", False)


# ─── /admin entry point ───────────────────────────────────────────────────────

async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if _is_authed(context):
        await _send_admin_menu(update.message, context)
        return ADMIN_MENU

    await update.message.reply_text(
        "🔐 *LovePing Admin Panel*\n\nPlease enter the admin password:",
        parse_mode="Markdown"
    )
    return ADMIN_LOGIN


async def admin_receive_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if _check_password(update.message.text):
        context.user_data["admin_authed"] = True
        # Delete password message for safety
        try:
            await update.message.delete()
        except Exception:
            pass
        await _send_admin_menu(update.message, context)
        return ADMIN_MENU
    else:
        await update.message.reply_text(
            "❌ Wrong password. Try again or send /cancel to exit."
        )
        return ADMIN_LOGIN


async def admin_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("admin_authed", None)
    await update.message.reply_text("Admin panel closed.")
    return ConversationHandler.END


# ─── Admin menu ───────────────────────────────────────────────────────────────

async def _send_admin_menu(message, context):
    db = SessionLocal()
    try:
        total_users    = db.query(User).count()
        active_users   = db.query(User).filter_by(is_active=True).count()
        banned_users   = db.query(User).filter_by(is_active=False).count()
        total_matches  = db.query(Match).filter_by(is_mutual=True).count()
        pending_reports = db.query(Report).filter_by(reviewed=False).count()
    finally:
        db.close()

    text = (
        "🛡️ *LovePing Admin Panel*\n\n"
        f"👥 Total users: *{total_users}*\n"
        f"✅ Active: *{active_users}*  •  🚫 Banned: *{banned_users}*\n"
        f"💘 Mutual matches: *{total_matches}*\n"
        f"🚩 Pending reports: *{pending_reports}*"
    )

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🚩 Review Reports ({pending_reports})", callback_data="adm:reports:0")],
        [InlineKeyboardButton("🔍 Look Up User",    callback_data="adm:lookup")],
        [InlineKeyboardButton("🚫 Ban User",         callback_data="adm:ban_prompt")],
        [InlineKeyboardButton("✅ Unban User",        callback_data="adm:unban_prompt")],
        [InlineKeyboardButton("📢 Broadcast Message", callback_data="adm:broadcast")],
        [InlineKeyboardButton("📊 Stats",            callback_data="adm:stats")],
        [InlineKeyboardButton("🔒 Logout",           callback_data="adm:logout")],
    ])
    await message.reply_text(text, parse_mode="Markdown", reply_markup=kb)


# ─── Admin callback router ────────────────────────────────────────────────────

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if not _is_authed(context):
        await query.message.reply_text("Session expired. Use /admin to log in again.")
        return

    data = query.data  # e.g. "adm:reports:0", "adm:ban:42", etc.
    parts = data.split(":")

    action = parts[1] if len(parts) > 1 else ""

    if action == "reports":
        page = int(parts[2]) if len(parts) > 2 else 0
        await _show_reports(query, context, page)

    elif action == "report_view":
        report_id = int(parts[2])
        await _show_report_detail(query, context, report_id)

    elif action == "report_dismiss":
        report_id = int(parts[2])
        await _dismiss_report(query, context, report_id)

    elif action == "report_ban":
        # ban the reported user from a report card
        report_id = int(parts[2])
        user_id   = int(parts[3])
        await _ban_from_report(query, context, report_id, user_id)

    elif action == "ban_prompt":
        context.user_data["admin_action"] = "ban"
        await query.message.reply_text(
            "🚫 Enter the *Telegram ID* of the user to ban:",
            parse_mode="Markdown"
        )

    elif action == "unban_prompt":
        context.user_data["admin_action"] = "unban"
        await query.message.reply_text(
            "✅ Enter the *Telegram ID* of the user to unban:",
            parse_mode="Markdown"
        )

    elif action == "lookup":
        context.user_data["admin_action"] = "lookup"
        await query.message.reply_text(
            "🔍 Enter the *Telegram ID* or *name* to look up:",
            parse_mode="Markdown"
        )

    elif action == "broadcast":
        await query.message.reply_text(
            "📢 *Broadcast Message*\n\n"
            "Send your message now — it can be text or a photo with caption.\n"
            "It will be delivered to all active users.\n\n"
            "Send /cancel to abort.",
            parse_mode="Markdown"
        )
        return ADMIN_BROADCAST

    elif action == "stats":
        await _show_stats(query, context)

    elif action == "logout":
        context.user_data.pop("admin_authed", None)
        await query.message.reply_text("🔒 Logged out of admin panel.")

    elif action == "menu":
        await _send_admin_menu(query.message, context)


# ─── Reports list ─────────────────────────────────────────────────────────────

async def _show_reports(query, context, page: int):
    db = SessionLocal()
    try:
        reports = (
            db.query(Report)
            .filter_by(reviewed=False)
            .order_by(Report.created_at.desc())
            .offset(page * REPORTS_PER_PAGE)
            .limit(REPORTS_PER_PAGE + 1)
            .all()
        )

        has_next = len(reports) > REPORTS_PER_PAGE
        reports  = reports[:REPORTS_PER_PAGE]

        if not reports:
            await query.message.reply_text("✅ No pending reports!")
            return

        await query.message.reply_text(
            f"🚩 *Pending Reports — Page {page + 1}*",
            parse_mode="Markdown"
        )

        for r in reports:
            reporter = db.query(User).filter_by(id=r.reporter_id).first()
            reported = db.query(User).filter_by(id=r.reported_id).first()
            if not reporter or not reported:
                continue

            text = (
                f"🚩 *Report #{r.id}*\n"
                f"Reporter: *{reporter.name}* (ID: `{reporter.telegram_id}`)\n"
                f"Reported: *{reported.name}* (ID: `{reported.telegram_id}`)\n"
                f"Reason: _{r.reason}_\n"
                f"Date: {r.created_at.strftime('%Y-%m-%d %H:%M')} UTC"
            )
            kb = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("👁 View Profile", callback_data=f"adm:report_view:{r.id}"),
                    InlineKeyboardButton("✅ Dismiss",       callback_data=f"adm:report_dismiss:{r.id}"),
                ],
                [InlineKeyboardButton(
                    f"🚫 Ban {reported.name}",
                    callback_data=f"adm:report_ban:{r.id}:{reported.id}"
                )],
            ])

            if reported.photo_file_id:
                await query.message.reply_photo(
                    photo=reported.photo_file_id,
                    caption=text,
                    parse_mode="Markdown",
                    reply_markup=kb
                )
            else:
                await query.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)

        # Pagination row
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton("⬅ Prev", callback_data=f"adm:reports:{page - 1}"))
        if has_next:
            nav_buttons.append(InlineKeyboardButton("Next ➡", callback_data=f"adm:reports:{page + 1}"))
        nav_buttons.append(InlineKeyboardButton("🏠 Menu", callback_data="adm:menu"))

        await query.message.reply_text(
            "Navigate reports:",
            reply_markup=InlineKeyboardMarkup([nav_buttons])
        )
    finally:
        db.close()


async def _show_report_detail(query, context, report_id: int):
    db = SessionLocal()
    try:
        report   = db.query(Report).filter_by(id=report_id).first()
        if not report:
            await query.message.reply_text("Report not found.")
            return
        reported = db.query(User).filter_by(id=report.reported_id).first()
        if not reported:
            await query.message.reply_text("Reported user not found.")
            return

        total_reports = db.query(Report).filter_by(reported_id=reported.id).count()
        status = "🚫 BANNED" if not reported.is_active else "✅ Active"

        text = (
            f"👤 *{reported.name}*, {reported.age}\n"
            f"Gender: {reported.gender}  •  Country: {reported.country}\n"
            f"Telegram ID: `{reported.telegram_id}`\n"
            f"Status: {status}\n"
            f"Total reports against them: *{total_reports}*\n\n"
            f"Bio: _{reported.bio or 'None'}_"
        )
        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Dismiss Report", callback_data=f"adm:report_dismiss:{report_id}"),
                InlineKeyboardButton("🚫 Ban User",       callback_data=f"adm:report_ban:{report_id}:{reported.id}"),
            ],
            [InlineKeyboardButton("🏠 Menu", callback_data="adm:menu")],
        ])

        if reported.photo_file_id:
            await query.message.reply_photo(
                photo=reported.photo_file_id,
                caption=text,
                parse_mode="Markdown",
                reply_markup=kb
            )
        else:
            await query.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)
    finally:
        db.close()


async def _dismiss_report(query, context, report_id: int):
    db = SessionLocal()
    try:
        report = db.query(Report).filter_by(id=report_id).first()
        if report:
            report.reviewed = True
            db.commit()
        await query.message.reply_text(
            f"✅ Report #{report_id} dismissed.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🚩 Back to Reports", callback_data="adm:reports:0"),
                InlineKeyboardButton("🏠 Menu",            callback_data="adm:menu"),
            ]])
        )
    finally:
        db.close()


async def _ban_from_report(query, context, report_id: int, user_db_id: int):
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(id=user_db_id).first()
        if not user:
            await query.message.reply_text("User not found.")
            return

        user.is_active = False
        # Mark this report (and all other pending reports on this user) reviewed
        db.query(Report).filter_by(reported_id=user_db_id, reviewed=False).update({"reviewed": True})
        db.commit()

        await query.message.reply_text(
            f"🚫 *{user.name}* (ID: `{user.telegram_id}`) has been *banned*.\n"
            f"All pending reports against them have been marked reviewed.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🚩 Back to Reports", callback_data="adm:reports:0"),
                InlineKeyboardButton("🏠 Menu",            callback_data="adm:menu"),
            ]])
        )

        # Notify the banned user
        try:
            await context.bot.send_message(
                chat_id=user.telegram_id,
                text=(
                    "🚫 Your LovePing Match account has been suspended following "
                    "a review of reports against your profile. "
                    "If you believe this is a mistake, please contact support."
                )
            )
        except Exception:
            pass
    finally:
        db.close()


# ─── Text input handler (ban/unban/lookup by Telegram ID) ────────────────────

async def admin_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authed(context):
        return ADMIN_MENU

    action = context.user_data.pop("admin_action", None)
    text   = update.message.text.strip()

    if action == "ban":
        await _ban_by_id(update, context, text)
    elif action == "unban":
        await _unban_by_id(update, context, text)
    elif action == "lookup":
        await _lookup_user(update, context, text)
    else:
        # No pending action — show menu
        await _send_admin_menu(update.message, context)

    return ADMIN_MENU


async def _ban_by_id(update, context, raw: str):
    db = SessionLocal()
    try:
        try:
            tg_id = int(raw)
        except ValueError:
            await update.message.reply_text("❌ Invalid Telegram ID. Must be a number.")
            return

        user = db.query(User).filter_by(telegram_id=tg_id).first()
        if not user:
            await update.message.reply_text(f"❌ No user found with Telegram ID `{tg_id}`.", parse_mode="Markdown")
            return
        if not user.is_active:
            await update.message.reply_text(f"ℹ️ *{user.name}* is already banned.", parse_mode="Markdown")
            return

        user.is_active = False
        db.commit()
        await update.message.reply_text(
            f"🚫 *{user.name}* (ID: `{tg_id}`) has been banned.",
            parse_mode="Markdown"
        )
        try:
            await context.bot.send_message(
                chat_id=tg_id,
                text="🚫 Your LovePing Match account has been suspended."
            )
        except Exception:
            pass
    finally:
        db.close()


async def _unban_by_id(update, context, raw: str):
    db = SessionLocal()
    try:
        try:
            tg_id = int(raw)
        except ValueError:
            await update.message.reply_text("❌ Invalid Telegram ID. Must be a number.")
            return

        user = db.query(User).filter_by(telegram_id=tg_id).first()
        if not user:
            await update.message.reply_text(f"❌ No user found with Telegram ID `{tg_id}`.", parse_mode="Markdown")
            return
        if user.is_active:
            await update.message.reply_text(f"ℹ️ *{user.name}* is not banned.", parse_mode="Markdown")
            return

        user.is_active = True
        db.commit()
        await update.message.reply_text(
            f"✅ *{user.name}* (ID: `{tg_id}`) has been unbanned.",
            parse_mode="Markdown"
        )
        try:
            await context.bot.send_message(
                chat_id=tg_id,
                text="✅ Your LovePing Match account has been reinstated. Welcome back! 💘"
            )
        except Exception:
            pass
    finally:
        db.close()


async def _lookup_user(update, context, raw: str):
    db = SessionLocal()
    try:
        # Try numeric Telegram ID first, then name search
        user = None
        try:
            tg_id = int(raw)
            user  = db.query(User).filter_by(telegram_id=tg_id).first()
        except ValueError:
            user = db.query(User).filter(
                User.name.ilike(f"%{raw}%")
            ).first()

        if not user:
            await update.message.reply_text(f"❌ No user found for `{raw}`.", parse_mode="Markdown")
            return

        total_reports  = db.query(Report).filter_by(reported_id=user.id).count()
        pending_reports = db.query(Report).filter_by(reported_id=user.id, reviewed=False).count()
        match_count    = db.query(Match).filter_by(is_mutual=True).filter(
            (Match.from_user_id == user.id) | (Match.to_user_id == user.id)
        ).count()
        status = "🚫 BANNED" if not user.is_active else "✅ Active"

        text = (
            f"👤 *{user.name}*, {user.age}\n"
            f"Gender: {user.gender}  •  Country: {user.country}\n"
            f"Telegram ID: `{user.telegram_id}`\n"
            f"Username: @{user.username or 'none'}\n"
            f"Status: {status}\n"
            f"Mutual matches: *{match_count}*\n"
            f"Reports: *{total_reports}* total, *{pending_reports}* pending\n"
            f"Joined: {user.created_at.strftime('%Y-%m-%d')}\n\n"
            f"Bio: _{user.bio or 'None'}_"
        )

        ban_or_unban = (
            InlineKeyboardButton("✅ Unban", callback_data=f"adm:unban_prompt")
            if not user.is_active
            else InlineKeyboardButton("🚫 Ban",  callback_data=f"adm:ban_prompt")
        )
        kb = InlineKeyboardMarkup([
            [ban_or_unban, InlineKeyboardButton("🏠 Menu", callback_data="adm:menu")],
        ])

        if user.photo_file_id:
            await update.message.reply_photo(
                photo=user.photo_file_id,
                caption=text,
                parse_mode="Markdown",
                reply_markup=kb
            )
        else:
            await update.message.reply_text(text, parse_mode="Markdown", reply_markup=kb)
    finally:
        db.close()


# ─── Broadcast ───────────────────────────────────────────────────────────────

async def admin_broadcast_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authed(context):
        return ConversationHandler.END

    db = SessionLocal()
    try:
        active_users = db.query(User).filter_by(is_active=True).all()
    finally:
        db.close()

    total   = len(active_users)
    sent    = 0
    failed  = 0

    progress_msg = await update.message.reply_text(
        f"📢 Sending broadcast to *{total}* users…",
        parse_mode="Markdown"
    )

    for user in active_users:
        try:
            if update.message.photo:
                photo_id = update.message.photo[-1].file_id
                caption  = update.message.caption or ""
                await context.bot.send_photo(
                    chat_id=user.telegram_id,
                    photo=photo_id,
                    caption=f"📢 *LovePing Match Announcement*\n\n{caption}",
                    parse_mode="Markdown"
                )
            else:
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text=f"📢 *LovePing Match Announcement*\n\n{update.message.text}",
                    parse_mode="Markdown"
                )
            sent += 1
        except Exception as e:
            logger.warning(f"Broadcast failed for {user.telegram_id}: {e}")
            failed += 1

    try:
        await progress_msg.delete()
    except Exception:
        pass

    await update.message.reply_text(
        f"✅ *Broadcast complete!*\n\n"
        f"📨 Delivered: *{sent}*\n"
        f"❌ Failed: *{failed}* (users who blocked the bot)\n"
        f"👥 Total: *{total}*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🏠 Back to Menu", callback_data="adm:menu")
        ]])
    )
    return ADMIN_MENU


# ─── Stats ───────────────────────────────────────────────────────────────────

async def _show_stats(query, context):
    from datetime import datetime, timedelta
    db = SessionLocal()
    try:
        now        = datetime.utcnow()
        today      = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago   = today - timedelta(days=7)

        total_users    = db.query(User).count()
        new_today      = db.query(User).filter(User.created_at >= today).count()
        new_this_week  = db.query(User).filter(User.created_at >= week_ago).count()
        banned         = db.query(User).filter_by(is_active=False).count()
        total_matches  = db.query(Match).filter_by(is_mutual=True).count()
        matches_today  = db.query(Match).filter(
            Match.is_mutual == True, Match.created_at >= today
        ).count()
        total_reports  = db.query(Report).count()
        pending        = db.query(Report).filter_by(reviewed=False).count()

        # Top countries
        from sqlalchemy import func
        top_countries = (
            db.query(User.country, func.count(User.id).label("cnt"))
            .group_by(User.country)
            .order_by(func.count(User.id).desc())
            .limit(5)
            .all()
        )
        countries_text = "\n".join(
            f"  {i+1}. {c.country} — {c.cnt}" for i, c in enumerate(top_countries)
        )

        text = (
            "📊 *LovePing Match — Stats*\n\n"
            f"👥 *Users*\n"
            f"  Total: {total_users}  •  Banned: {banned}\n"
            f"  New today: {new_today}  •  This week: {new_this_week}\n\n"
            f"💘 *Matches*\n"
            f"  Total mutual: {total_matches}\n"
            f"  Made today: {matches_today}\n\n"
            f"🚩 *Reports*\n"
            f"  Total: {total_reports}  •  Pending: {pending}\n\n"
            f"🌍 *Top Countries*\n{countries_text}"
        )
        await query.message.reply_text(
            text,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🏠 Menu", callback_data="adm:menu")
            ]])
        )
    finally:
        db.close()
