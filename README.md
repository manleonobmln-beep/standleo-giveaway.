# StandLeo Giveaway Bot

Telegram bot for StandLeo promo-code giveaways.

## Features
- Join using a Telegram account and submit a TikTok username/profile link.
- Admin manually checks TikTok subscription and approves/rejects applications.
- One application per Telegram ID.
- Participant count and countdown to results.
- Random selection from approved participants.
- Admin sends the promo code as the next message after /draw; the bot privately delivers it to the winner.
- SQLite storage for applications and draw state.

## Setup
1. Use Python 3.11 or newer.
2. Install dependencies: `pip install -r requirements.txt`.
3. Configure environment variables on the host:
   - `BOT_TOKEN` — token from BotFather (keep secret; never commit it).
   - `ADMIN_ID=8927411513`.
   - `DB_PATH=giveaway.sqlite3` (optional).
4. Start the worker with: `python bot.py`.
5. Make sure the host provides persistent storage for the SQLite database.

## Admin commands
- `/pending` — show applications awaiting review.
- `/setdraw YYYY-MM-DD HH:MM` — set results time in Yekaterinburg time (UTC+5).
- `/draw` — randomly select one approved participant.
- Send the promo code as the next message to deliver it to the winner.
- `/cancel_draw` — reset the draw before promo-code delivery.

## Important
- TikTok subscription is checked manually; the Telegram Bot API cannot verify a TikTok follow.
- A Telegram bot cannot start a private chat with a user. Each participant must open this bot and press Start before the bot can DM them.
- Do not commit `.env` or expose the bot token.
- Free hosting may sleep or erase local files; persistent disk is required to preserve SQLite data.
