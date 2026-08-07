import asyncio
import time
import aiohttp
import os
from aiohttp import web

# --- TELEGRAM BİLGİLERİNİ ÇEVRESEL DEĞİŞKENLERDEN AL ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

THRESHOLD_PERCENT = 3.0
CHECK_INTERVAL = 60
COOLDOWN_SECONDS = 600

sent_alerts = {}

# --- RENDER İÇİN SAHTE WEB SUNUCUSU (YENİ EKLENEN KISIM) ---
async def handle(request):
    return web.Response(text="Bot aktif sekilde calisiyor!")

async def start_dummy_server():
    app = web.Application()
    app.add_routes([web.get('/', handle)])
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    print(f"Sahte web sunucusu {port} portunda baslatildi.")

# --- TELEGRAM VE BINANCE İŞLEMLERİ ---
async def send_telegram_alert(session, symbol, change_pct, price):
  message = (
      f"⚡ **Binance Futures 5dk Yükseliş Alarmı!**\n\n"
      f"Coin: **{symbol}**\n"
      f"5dk Artış: **+{change_pct:.2f}%**\n"
      f"Güncel Fiyat: `{price}`"
  )
  url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
  payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}
  try:
    async with session.post(url, json=payload) as resp:
      await resp.json()
  except Exception as e:
    print(f"Telegram gönderim hatası: {e}")

async def check_symbol(session, symbol):
  url = f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval=5m&limit=1"
  try:
    async with session.get(url) as resp:
      if resp.status == 200:
        data = await resp.json()
        if data:
          kline = data[0]
          open_price = float(kline[1])
          close_price = float(kline[4])

          change_pct = ((close_price - open_price) / open_price) * 100
          current_time = time.time()

          if change_pct >= THRESHOLD_PERCENT:
            last_sent = sent_alerts.get(symbol, 0)
            if (current_time - last_sent) > COOLDOWN_SECONDS:
              await send_telegram_alert(session, symbol, change_pct, close_price)
              sent_alerts[symbol] = current_time
  except Exception:
    pass

async def main():
  await start_dummy_server() # Web sunucusunu burada başlatıyoruz
  
  async with aiohttp.ClientSession() as session:
    exchange_info_url = "https://fapi.binance.com/fapi/v1/exchangeInfo"
    async with session.get(exchange_info_url) as resp:
      data = await resp.json()
      symbols = [
          s["symbol"]
          for s in data["symbols"]
          if s["quoteAsset"] == "USDT" and s["status"] == "TRADING"
      ]

    print(f"{len(symbols)} adet Binance Futures çifti izleniyor...")

    while True:
      tasks = [check_symbol(session, sym) for sym in symbols]
      await asyncio.gather(*tasks)
      await asyncio.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
  if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
      print("HATA: TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlanmamış!")
  else:
      asyncio.run(main())
