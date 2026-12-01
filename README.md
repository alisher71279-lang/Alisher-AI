# Alisher AI Telegram Boti

Bot foydalanuvchining turli mavzulardagi savollariga OpenRouter orqali javob
beradi, rasmlarni tahlil qiladi va Open-Meteo orqali shaharlarning ob-havosini
ko'rsatadi. Javoblar o'qishga qulay formatlanadi; bot har bir chatdagi oxirgi
5 ta suhbat almashinuvini eslab, tabiiy davomiy savollar bera oladi.

## Ishga tushirish

1. Python 3.10 yoki undan yangisini o'rnating.
2. Virtual muhit yarating va kerakli paketlarni o'rnating:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. `.env` faylida quyidagi qiymatlarni kiriting:
   - `TELEGRAM_BOT_TOKEN` — Telegram'dagi `@BotFather` bergan bot tokeni.
   - `OPENROUTER_API_KEY` — OpenRouter hisobingizdagi API kaliti.
   - Ixtiyoriy: `OPENROUTER_MODEL` (standart: `openrouter/auto`).
4. Botni ishga tushiring:

   ```powershell
   .\.venv\Scripts\python.exe bot.py
   ```

Ob-havo uchun `/weather Toshkent` buyrug'ini yuboring yoki oddiy xabarda
shahar nomi bilan ob-havoni so'rang. Rasm yuboring; xohlasangiz, izohiga
savol qo'shing. Rasm 10 MB gacha bo'lishi kerak. Bot bilan Telegram'da
`/start` buyrug'i orqali suhbatni boshlang.

## Qo'shiq fayllari

Faqat MP3 qo'shiq fayllarini loyiha ichidagi `music/` papkasiga qo'ying.
Fayl nomi qo'shiq nomiga mos bo'lishi kerak, masalan:
`music/Yalla - Chinor.mp3`.

Botga quyidagicha murojaat qiling:

- `/song Chinor`
- Oddiy xabarda: `Chinor`
- Qo'shiq buyrug'i bilan: `Qo'shiq Chinor`
