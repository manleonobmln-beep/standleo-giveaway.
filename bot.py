import asyncio, logging, os, random, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.getenv("ADMIN_ID", "8927411513"))
DB_PATH = os.getenv("DB_PATH", "/data/giveaway.sqlite3")
os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
DB = sqlite3.connect(DB_PATH)
DB.row_factory = sqlite3.Row
TZ = ZoneInfo("Asia/Yekaterinburg")
logging.basicConfig(level=logging.INFO)

DB.executescript("""
CREATE TABLE IF NOT EXISTS applicants(id INTEGER PRIMARY KEY, tiktok TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS giveaway(id INTEGER PRIMARY KEY CHECK(id=1), winner INTEGER, status TEXT NOT NULL);
INSERT OR IGNORE INTO giveaway(id,status) VALUES(1,'open');
""")
DB.commit()
bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
MENU = ReplyKeyboardMarkup(keyboard=[
 [KeyboardButton(text="🎟 Участвовать в розыгрыше")],
 [KeyboardButton(text="⏳ Сколько осталось до результатов")],
 [KeyboardButton(text="👥 Количество участников")]
], resize_keyboard=True)
waiting = set()

def admin(uid): return uid == ADMIN_ID
def state(): return DB.execute("SELECT * FROM giveaway WHERE id=1").fetchone()
def counts():
 return (DB.execute("SELECT COUNT(*) FROM applicants WHERE status='approved'").fetchone()[0],
         DB.execute("SELECT COUNT(*) FROM applicants WHERE status='pending'").fetchone()[0])

@dp.message(CommandStart())
async def start(m: Message):
 await m.answer("Привет! Это бот розыгрыша StandLeo. Нажми кнопку участия и отправь свой TikTok username или ссылку.", reply_markup=MENU)
 if admin(m.from_user.id):
  await m.answer("Команды администратора:\n/pending — заявки\n/setdraw ГГГГ-ММ-ДД ЧЧ:ММ — время результатов\n/draw — выбрать победителя\n/cancel_draw — сбросить выбор")

@dp.message(F.text == "🎟 Участвовать в розыгрыше")
async def join(m: Message):
 if state()["status"] != "open":
  await m.answer("Приём заявок закрыт."); return
 old = DB.execute("SELECT status FROM applicants WHERE id=?", (m.from_user.id,)).fetchone()
 if old:
  await m.answer("Повторная заявка запрещена. Статус: " + old["status"]); return
 waiting.add(m.from_user.id)
 await m.answer("Отправь TikTok username (например, @nickname) или ссылку на профиль.")

@dp.message(F.text == "👥 Количество участников")
async def count(m: Message):
 a,p = counts()
 await m.answer(f"Подтверждённых участников: {a}\nЗаявок на проверке: {p}")

@dp.message(F.text == "⏳ Сколько осталось до результатов")
async def countdown(m: Message):
 row = DB.execute("SELECT value FROM settings WHERE key='draw_at'").fetchone()
 if not row:
  await m.answer("Время результатов пока не установлено."); return
 try:
  target = datetime.fromisoformat(row["value"]).replace(tzinfo=TZ)
  sec = int((target-datetime.now(TZ)).total_seconds())
  if sec <= 0: await m.answer("Время результатов уже наступило!")
  else:
   d,sec=divmod(sec,86400); h,sec=divmod(sec,3600); mins=sec//60
   await m.answer(f"До результатов: {d} дн. {h} ч. {mins} мин.")
 except ValueError: await m.answer("Время результатов задано неверно.")

@dp.message(Command("pending"))
async def pending(m: Message):
 if not admin(m.from_user.id): return
 rows=DB.execute("SELECT id,tiktok FROM applicants WHERE status='pending' ORDER BY created").fetchall()
 if not rows: await m.answer("Заявок на проверке нет."); return
 for r in rows:
  kb=InlineKeyboardMarkup(inline_keyboard=[[
   InlineKeyboardButton(text="✅ Подтвердить",callback_data=f"ok:{r['id']}"),
   InlineKeyboardButton(text="❌ Отклонить",callback_data=f"no:{r['id']}")
  ]])
  await m.answer(f"Заявка Telegram ID: <code>{r['id']}</code>\nTikTok: {r['tiktok']}",reply_markup=kb)

@dp.callback_query(F.data.startswith(("ok:","no:")))
async def review(c: CallbackQuery):
 if not admin(c.from_user.id): await c.answer("Нет доступа",show_alert=True); return
 action,raw=c.data.split(":"); uid=int(raw); status="approved" if action=="ok" else "rejected"
 cur=DB.execute("UPDATE applicants SET status=? WHERE id=? AND status='pending'",(status,uid)); DB.commit()
 if cur.rowcount:
  await c.message.edit_text(c.message.text+("\n\n✅ Подтверждено" if action=="ok" else "\n\n❌ Отклонено"))
  try: await bot.send_message(uid,"✅ Заявка подтверждена! Ты участвуешь." if action=="ok" else "Заявка отклонена.")
  except Exception: await bot.send_message(ADMIN_ID,f"Не удалось написать пользователю {uid}; возможно, он не нажал Start.")
  await c.answer("Готово")
 else: await c.answer("Заявка уже обработана",show_alert=True)

@dp.message(Command("setdraw"))
async def setdraw(m: Message):
 if not admin(m.from_user.id): return
 try:
  dt=datetime.strptime(m.text.split(maxsplit=1)[1],"%Y-%m-%d %H:%M")
  DB.execute("INSERT INTO settings VALUES('draw_at',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(dt.isoformat(timespec="minutes"),)); DB.commit()
  await m.answer(f"Результаты: {dt:%d.%m.%Y %H:%M} по Екатеринбургу.")
 except Exception: await m.answer("Формат: /setdraw 2026-12-20 18:00")

@dp.message(Command("draw"))
async def draw(m: Message):
 if not admin(m.from_user.id): return
 if state()["status"] != "open": await m.answer("Розыгрыш уже закрыт или победитель выбран."); return
 rows=DB.execute("SELECT id,tiktok FROM applicants WHERE status='approved'").fetchall()
 if not rows: await m.answer("Нет подтверждённых участников."); return
 w=random.SystemRandom().choice(rows)
 DB.execute("UPDATE giveaway SET winner=?,status='awaiting_code' WHERE id=1",(w["id"],)); DB.commit()
 await m.answer(f"🏆 Победитель выбран!\nTikTok: {w['tiktok']}\nTelegram ID: <code>{w['id']}</code>\n\nОтправь следующим сообщением промокод — я передам его победителю.")

@dp.message(Command("cancel_draw"))
async def cancel(m: Message):
 if not admin(m.from_user.id): return
 DB.execute("UPDATE giveaway SET winner=NULL,status='open' WHERE id=1"); DB.commit()
 await m.answer("Выбор победителя сброшен, розыгрыш открыт.")

@dp.message()
async def other(m: Message):
 uid=m.from_user.id; txt=(m.text or "").strip()
 if not txt: return
 if admin(uid) and state()["status"]=="awaiting_code":
  w=state()["winner"]
  try: await bot.send_message(w,f"🎉 Поздравляем! Ты победил в розыгрыше StandLeo!\nТвой промокод: <code>{txt}</code>")
  except Exception:
   await m.answer("Не удалось отправить код. Победитель должен сначала открыть бота и нажать Start."); return
  DB.execute("UPDATE giveaway SET status='finished' WHERE id=1"); DB.commit()
  await m.answer("✅ Промокод отправлен победителю. Розыгрыш завершён.")
  for r in DB.execute("SELECT id FROM applicants WHERE status='approved' AND id!=?",(w,)).fetchall():
   try: await bot.send_message(r["id"],"Розыгрыш завершён. Спасибо за участие!")
   except Exception: pass
  return
 if uid in waiting:
  waiting.remove(uid)
  if len(txt)>200: await m.answer("Слишком длинно. Отправь username или ссылку."); return
  DB.execute("INSERT INTO applicants(id,tiktok,status,created) VALUES(?,?,?,?)",(uid,txt,"pending",datetime.now(TZ).isoformat())); DB.commit()
  await m.answer("Заявка отправлена на проверку. Повторно участвовать нельзя.")
  await bot.send_message(ADMIN_ID,f"🆕 Заявка\nTelegram ID: <code>{uid}</code>\nTikTok: {txt}\nИспользуй /pending для проверки.")
 elif admin(uid): await m.answer("Команды: /pending, /setdraw, /draw, /cancel_draw")
 else: await m.answer("Используй кнопки меню.",reply_markup=MENU)

async def main(): await dp.start_polling(bot)
if __name__=="__main__": asyncio.run(main())
