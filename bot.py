import asyncio
import base64
import html
import json
import logging
import os
import re
from difflib import SequenceMatcher
from pathlib import Path
from urllib import request
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

from dotenv import load_dotenv
from telegram import InputFile, Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from telegram.request import HTTPXRequest

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

MAX_QUESTION_LENGTH = 4000
MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024
MAX_HISTORY_MESSAGES = 10
SUPPORTED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MUSIC_DIRECTORY = Path(__file__).resolve().parent / "music"
SUPPORTED_AUDIO_EXTENSIONS = {".mp3"}
MUSIC_INTENT = re.compile(
    r"\b(?:qosh[i']?q|qo['’]?shiq|musiqa|music|song|track)\b",
    re.IGNORECASE,
)
WEATHER_INTENT = re.compile(
    r"\b(?:ob[\s-]?havo|obhavo|weather|harorat|yomg['’]?ir|qor)\b",
    re.IGNORECASE,
)
SYSTEM_PROMPT = (
    "Siz foydali, aniq va xavfsiz yordamchisiz. Mavzu cheklovisiz savollarga "
    "javob bering. Foydalanuvchi o'zbek tilida yozsa, o'zbek tilida javob "
    "bering; boshqa tilda yozsa, shu tilda javob bering. Bilmagan yoki "
    "dolzarb ma'lumotga kira olmaydigan holatda buni ochiq ayting va "
    "taxminni fakt sifatida ko'rsatmang. Rasm yuborilsa, uni tahlil qilib "
    "savolga javob bering. Suhbat tarixidagi gaplarni hisobga olib, tabiiy va "
    "samimiy muloqot qiling. Javobni qisqa sarlavha, ro'yxat yoki kerakli "
    "misollar bilan o'qishga qulay qiling; Markdown'da **qalin**, `kod` va "
    "ro'yxatlardan foydalanishingiz mumkin. Suhbatni tabiiy davom ettirib, "
    "javob oxirida mos bitta qisqa savol so'rang; foydalanuvchi faqat javob "
    "so'rasa, ortiqcha savol bermang."
)
NO_ANSWER = (
    "Bu savol uchun hozircha tayyor javobim yo'q. Matematika, fizika, "
    "kimyo, biologiya, tarix, geografiya, ona tili, ingliz tili, "
    "rus tili yoki IT mavzularidan birini aniqroq yozing."
)

FAQ = (
    (
        ("matematika", "algebra", "geometriya"),
        "Matematika sonlar, shakllar, miqdor va munosabatlarni o'rganadi. "
        "Algebra tenglamalar va formulalar bilan, geometriya esa shakl, "
        "o'lcham va fazo bilan ishlaydi.",
    ),
    (
        ("fizika",),
        "Fizika materiya, harakat, energiya, kuch, issiqlik, yorug'lik "
        "va elektr hodisalari qonunlarini o'rganadi.",
    ),
    (
        ("kimyo",),
        "Kimyo moddalarning tarkibi, tuzilishi, xossalari va bir-biriga "
        "aylanishini o'rganadi.",
    ),
    (
        ("biologiya",),
        "Biologiya tirik organizmlar, ularning tuzilishi, funksiyasi, "
        "xulqi, evolyutsiyasi va ekologiyasini o'rganadi.",
    ),
    (
        ("tarix",),
        "Tarix inson jamiyati, davlatlar, voqealar va ularning oldingi "
        "yillar bilan bog'liqligini o'rganadi.",
    ),
    (
        ("geografiya",),
        "Geografiya Yer yuzasi, tabiiy hodisalar, aholisi, resurslari "
        "va hududlararo munosabatlarni o'rganadi.",
    ),
    (
        ("ona tili", "adabiyot"),
        "Ona tili fanida nutq, imlo, so'z boyligi, gap tuzilishi va "
        "nutq madaniyati o'rganiladi. Adabiyotda adabiy asarlar, janrlar "
        "va yozuvchilar tahlil qilinadi.",
    ),
    (
        ("ingliz tili", "english"),
        "Ingliz tili fanida lug'at, grammatika, talaffuz, tinglab tushunish "
        "va gapirish ko'nikmalari mashq qilinadi.",
    ),
    (
        ("rus tili", "russkiy"),
        "Rus tili fanida lug'at, grammatika, imlo, tinglab tushunish "
        "va yozma nutq mashq qilinadi.",
    ),
    (
        ("iqtisod", "ekonomika"),
        "Iqtisod resurslarni taqsimlash, ishlab chiqarish, iste'mol, "
        "bozor va davlatning moliyaviy qarorlarini o'rganadi.",
    ),
    (
        ("list va tuple", "list bilan tuple"),
        "Python'da list o'zgartirilishi mumkin, tuple esa yaratilgandan keyin "
        "o'zgarmaydi. List [] bilan, tuple () bilan yoziladi.",
    ),
    (
        ("python",),
        "Python — o'qilishi oson va ko'p maqsadlarda ishlatiladigan dasturlash "
        "tili. U web dasturlash, avtomatlashtirish, ma'lumotlar tahlili va AI "
        "sohalarida qo'llanadi.",
    ),
    (
        ("javascript", "js"),
        "JavaScript — veb sahifalarni interaktiv qiladigan dasturlash tili. "
        "U brauzerda ham, Node.js orqali serverda ham ishlaydi.",
    ),
    (
        ("html",),
        "HTML veb sahifaning tuzilishini belgilaydi. Sarlavha, matn, havola "
        "va rasm kabi elementlar HTML teglari bilan yoziladi.",
    ),
    (
        ("css",),
        "CSS veb sahifaning ko'rinishi va joylashuvini belgilaydi: ranglar, "
        "shriftlar, oraliqlar va moslashuvchan dizayn.",
    ),
    (
        ("git",),
        "Git — koddagi o'zgarishlar tarixini saqlaydigan versiya nazorati "
        "tizimi. Asosiy buyruqlar: git status, git add, git commit va git push.",
    ),
    (
        ("api",),
        "API — dasturlar bir-biri bilan ma'lumot almashishi uchun belgilangan "
        "qoidalar va interfeyslar to'plami.",
    ),
    (
        ("sql", "ma'lumotlar bazasi", "database"),
        "Ma'lumotlar bazasi ma'lumotlarni tartibli saqlaydi. SQL esa bunday "
        "bazalardagi ma'lumotlarni so'rash va boshqarish uchun ishlatiladi.",
    ),
    (
        ("cpu", "protsessor"),
        "CPU (protsessor) kompyuter buyruqlarini bajaradi va hisob-kitoblarni "
        "amalga oshiradi. Uning tezligi va yadrolari ishlash unumdorligiga ta'sir qiladi.",
    ),
    (
        ("ram", "operativ xotira"),
        "RAM — kompyuter ishlayotgan paytda foydalanadigan tezkor xotira. "
        "Kompyuter o'chirilganda undagi vaqtinchalik ma'lumotlar yo'qoladi.",
    ),
    (
        ("dns",),
        "DNS domen nomlarini (masalan, example.com) kompyuterlar ulanadigan "
        "IP manzillarga tarjima qiladi.",
    ),
    (
        ("http", "https"),
        "HTTP — brauzer va veb server o'rtasida ma'lumot uzatish protokoli. "
        "HTTPS shu aloqani shifrlab, xavfsizroq qiladi.",
    ),
    (
        ("phishing", "kiberxavfsizlik", "parol"),
        "Hisoblaringizni himoyalash uchun har bir xizmatda alohida, uzun "
        "paroldan foydalaning, ikki bosqichli tasdiqlashni yoqing va "
        "shubhali havolalarga kirmang.",
    ),
)


def find_answer(question: str) -> str:
    normalized_question = question.casefold().replace("’", "'").replace("ʻ", "'")
    for keywords, answer in FAQ:
        for keyword in keywords:
            pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
            if re.search(pattern, normalized_question):
                return answer
    return NO_ANSWER


def ask_openrouter(
    question: str,
    image_data: bytes | None = None,
    image_mime_type: str = "image/jpeg",
    history: list[dict[str, str]] | None = None,
) -> str:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        logger.error("OPENROUTER_API_KEY sozlanmagan")
        return "OpenRouter API kaliti sozlanmagan. `.env` faylini tekshiring."

    model = os.getenv("OPENROUTER_MODEL", "openrouter/auto").strip() or "openrouter/auto"
    url = "https://openrouter.ai/api/v1/chat/completions"
    user_content = question
    if image_data is not None:
        image_base64 = base64.b64encode(image_data).decode("ascii")
        user_content = [
            {"type": "text", "text": question},
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{image_mime_type};base64,{image_base64}"
                },
            },
        ]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history[-MAX_HISTORY_MESSAGES:])
    messages.append({"role": "user", "content": user_content})

    payload = {
        "model": model,
        "messages": messages,
    }
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        choices = data.get("choices") or []
        if not choices:
            return "OpenRouter javob bera olmadi. Iltimos, savolni boshqacha yozing."
        answer = choices[0].get("message", {}).get("content", "")
        if isinstance(answer, list):
            answer = "".join(
                item.get("text", "") for item in answer if isinstance(item, dict)
            )
        if not isinstance(answer, str) or not answer.strip():
            return "OpenRouter javob bera olmadi. Iltimos, qayta urinib ko'ring."
        return answer.strip()
    except HTTPError as exc:
        logger.error("OpenRouter HTTP xatoligi: %s", exc.code)
        if exc.code in (401, 403):
            return "OpenRouter API kaliti noto'g'ri yoki ruxsatga ega emas."
        if exc.code == 402:
            return "OpenRouter hisobida mablag' yoki billing sozlamasini tekshiring."
        if exc.code == 429:
            return "OpenRouter so'rov limiti oshdi. Birozdan keyin qayta urinib ko'ring."
        if exc.code == 400 and image_data is not None:
            return (
                "Tanlangan OpenRouter modeli rasmni qabul qilmayapti. "
                "OPENROUTER_MODEL uchun rasmni qo'llaydigan model tanlang."
            )
        return "OpenRouter bilan ulanishda xatolik yuz berdi."
    except URLError as exc:
        logger.error("OpenRouter tarmoq xatoligi: %s", exc.reason)
        return "OpenRouter bilan ulanishda tarmoq xatoligi yuz berdi."
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        logger.error("OpenRouter javobini qayta ishlashda xatolik: %s", exc)
        return "OpenRouter javobini qayta ishlashda xatolik yuz berdi."


def format_answer_for_telegram(text: str) -> str:
    formatted = html.escape(text, quote=False)
    formatted = re.sub(
        r"```(?:[\w+-]+)?\s*\n(.*?)```",
        lambda match: f"<pre>{match.group(1).rstrip()}</pre>",
        formatted,
        flags=re.DOTALL,
    )
    formatted = re.sub(r"(?m)^#{1,3}\s+(.+)$", r"<b>\1</b>", formatted)
    formatted = re.sub(r"\*\*([^\n]+?)\*\*", r"<b>\1</b>", formatted)
    formatted = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", formatted)
    return re.sub(r"(?m)^\s*[-*]\s+", "• ", formatted)


def remember_turn(chat_data: dict, user_text: str, assistant_text: str) -> None:
    history = chat_data.setdefault("conversation_history", [])
    history.extend(
        (
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": assistant_text},
        )
    )
    del history[:-MAX_HISTORY_MESSAGES]


def weather_city_from_question(question: str) -> str:
    match = WEATHER_INTENT.search(question)
    if match is None:
        return ""

    city = question[: match.start()] or question[match.end() :]
    city = re.sub(
        r"\b(?:bugun|hozir|ertaga|qanday|qanaqa|ayt|ayting|ko'rsat|"
        r"iltimos|uchun|in|ob|havo)\b",
        " ",
        city,
        flags=re.IGNORECASE,
    )
    city = re.sub(r"[^\w\s'-]", " ", city)
    city = " ".join(city.split())
    return re.sub(r"(?:dagi|dan|ga|da)$", "", city, flags=re.IGNORECASE).strip()


def _get_json(url: str) -> dict:
    req = request.Request(url, headers={"User-Agent": "TelegramStudyBot/1.0"})
    with request.urlopen(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def get_weather(city: str) -> str:
    geocoding_url = "https://geocoding-api.open-meteo.com/v1/search?" + urlencode(
        {"name": city, "count": 1, "language": "uz", "format": "json"}
    )

    try:
        locations = _get_json(geocoding_url).get("results") or []
        if not locations:
            return f"'{city}' shahri topilmadi. Shahar nomini tekshirib ko'ring."

        location = locations[0]
        forecast_url = "https://api.open-meteo.com/v1/forecast?" + urlencode(
            {
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,wind_speed_10m"
                ),
                "timezone": "auto",
            }
        )
        current = _get_json(forecast_url)["current"]
        conditions = {
            0: "ochiq",
            1: "asosan ochiq",
            2: "qisman bulutli",
            3: "bulutli",
            45: "tuman",
            48: "qirovli tuman",
            51: "mayda yomg'ir",
            53: "yomg'ir",
            55: "kuchli mayda yomg'ir",
            61: "yengil yomg'ir",
            63: "yomg'ir",
            65: "kuchli yomg'ir",
            71: "yengil qor",
            73: "qor",
            75: "kuchli qor",
            80: "yomg'ir jala",
            81: "jala",
            82: "kuchli jala",
            85: "qor jala",
            86: "kuchli qor jala",
            95: "momaqaldiroq",
            96: "do'l va momaqaldiroq",
            99: "kuchli do'l va momaqaldiroq",
        }
        description = conditions.get(current["weather_code"], "o'zgaruvchan")
        place = ", ".join(
            dict.fromkeys(
                item
                for item in (
                    location.get("name"),
                    location.get("admin1"),
                    location.get("country"),
                )
                if item
            )
        )
        return (
            f"Hozir {place}da: {description}, "
            f"{current['temperature_2m']}°C "
            f"(sezilishi {current['apparent_temperature']}°C), "
            f"namlik {current['relative_humidity_2m']}%, "
            f"shamol {current['wind_speed_10m']} km/soat, "
            f"yog'ingarchilik {current['precipitation']} mm. "
            "Manba: Open-Meteo."
        )
    except HTTPError as exc:
        logger.error("Ob-havo xizmati HTTP xatoligi: %s", exc.code)
        return "Ob-havo ma'lumotini olishda xatolik yuz berdi."
    except URLError as exc:
        logger.error("Ob-havo xizmati tarmoq xatoligi: %s", exc.reason)
        return "Ob-havo xizmati bilan ulanib bo'lmadi."
    except (json.JSONDecodeError, KeyError, TypeError, ValueError, IndexError) as exc:
        logger.error("Ob-havo javobini qayta ishlashda xatolik: %s", exc)
        return "Ob-havo ma'lumotini qayta ishlashda xatolik yuz berdi."


def normalize_music_name(name: str) -> str:
    name = name.casefold().replace("’", "'").replace("ʻ", "'")
    name = re.sub(r"[_\-]+", " ", name)
    name = re.sub(r"[^a-z0-9\u0400-\u04ff'\s]", " ", name)
    return " ".join(name.split())


def find_music_file(query: str) -> tuple[Path | None, float]:
    normalized_query = normalize_music_name(query)
    if not normalized_query:
        return None, 0.0

    best_match: Path | None = None
    best_score = 0.0
    if not MUSIC_DIRECTORY.exists():
        return None, 0.0

    for path in MUSIC_DIRECTORY.iterdir():
        if not path.is_file() or path.suffix.casefold() not in SUPPORTED_AUDIO_EXTENSIONS:
            continue
        normalized_name = normalize_music_name(path.stem)
        if normalized_query == normalized_name:
            return path, 1.0

        score = SequenceMatcher(None, normalized_query, normalized_name).ratio()
        if normalized_query in normalized_name:
            score = max(score, 0.95)
        if score > best_score:
            best_match = path
            best_score = score

    return best_match, best_score


async def send_music(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    message = update.message
    if message is None:
        return False

    query = " ".join(context.args).strip() if context.args else message.text.strip()
    if not query:
        await message.reply_text("Qo'shiq nomini kiriting. Masalan: /song Yalli")
        return True

    intent_removed = MUSIC_INTENT.sub(" ", query)
    intent_removed = re.sub(r"\b(?:kiriting|top|ber|qidir|chiq|ijro)\b", " ", intent_removed, flags=re.IGNORECASE)
    search_query = " ".join(intent_removed.split()).strip() or query

    music_file, score = find_music_file(search_query)
    if music_file is None:
        await message.reply_text(
            "Bunday qo'shiq topilmadi. MP3 faylni `music/` papkasiga qo'ying."
        )
        return True
    if score < 0.82:
        await message.reply_text(
            f"'{search_query}' nomli qo'shiq topilmadi. /song nomi buyrug'idan foydalaning."
        )
        return True

    if music_file.stat().st_size > 50 * 1024 * 1024:
        await message.reply_text("Qo'shiq hajmi Telegram uchun 50 MB dan oshmasligi kerak.")
        return True

    await message.reply_audio(
        audio=InputFile(music_file, filename=music_file.name),
        title=music_file.stem,
        caption="",
    )
    return True


async def song_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_music(update, context)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "Salom! Mening ismim Alisher. Sizga qanday yordam bera olaman? "
            "Xohlagan savolingizni bering. Agar boshqa savollaringiz bo'lsa, "
            "@Alisher2132 profiliga yozing."
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "Istalgan mavzuda savol bering yoki rasm yuboring. Ob-havo uchun "
            "/weather Toshkent buyrug'ini yuboring yoki shahar nomi bilan "
            "ob-havoni so'rang. MP3 qo'shiq uchun /song qo'shiq nomi "
            "buyrug'ini yuboring."
        )


async def weather_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text(
            "Shahar nomini kiriting. Masalan: /weather Toshkent"
        )
        return

    answer = await asyncio.to_thread(get_weather, " ".join(context.args))
    user_text = f"Ob-havo: {' '.join(context.args)}"
    remember_turn(context.chat_data, user_text, answer)
    await update.message.reply_text(format_answer_for_telegram(answer), parse_mode="HTML")


async def answer_question(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None or message.text is None:
        return

    logger.info("Text message received")
    question = message.text.strip()
    if not question:
        await message.reply_text("Iltimos, savolingizni yozing.")
        return
    if len(question) > MAX_QUESTION_LENGTH:
        await message.reply_text(
            f"Savol juda uzun. Iltimos, {MAX_QUESTION_LENGTH} belgidan qisqaroq yuboring."
        )
        return

    if MUSIC_INTENT.search(question):
        await send_music(update, context)
        return

    music_file, music_score = find_music_file(question)
    if music_file is not None and music_score >= 0.82:
        await send_music(update, context)
        return

    history = list(context.chat_data.get("conversation_history", []))
    if WEATHER_INTENT.search(question):
        city = weather_city_from_question(question)
        if not city:
            await message.reply_text(
                "Qaysi shahar uchun ob-havo kerak? Masalan: /weather Toshkent"
            )
            return
        answer = await asyncio.to_thread(get_weather, city)
    else:
        answer = await asyncio.to_thread(ask_openrouter, question, history=history)
    remember_turn(context.chat_data, question, answer)
    await message.reply_text(format_answer_for_telegram(answer), parse_mode="HTML")


async def answer_image(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:
        return

    if message.photo:
        image = message.photo[-1]
        file_id = image.file_id
        file_size = image.file_size
        mime_type = "image/jpeg"
    elif message.document:
        image = message.document
        file_id = image.file_id
        file_size = image.file_size
        mime_type = image.mime_type or ""
        if mime_type not in SUPPORTED_IMAGE_MIME_TYPES:
            await message.reply_text(
                "JPEG, PNG, WebP yoki GIF formatidagi rasm yuboring."
            )
            return
    else:
        return

    if file_size is not None and file_size > MAX_IMAGE_SIZE_BYTES:
        await message.reply_text("Rasm hajmi 10 MB dan oshmasligi kerak.")
        return

    try:
        telegram_file = await context.bot.get_file(file_id)
        image_data = bytes(await telegram_file.download_as_bytearray())
    except TelegramError as exc:
        logger.error("Telegramdan rasmni yuklab bo'lmadi: %s", exc)
        await message.reply_text("Rasmni yuklab bo'lmadi. Qayta urinib ko'ring.")
        return

    if len(image_data) > MAX_IMAGE_SIZE_BYTES:
        await message.reply_text("Rasm hajmi 10 MB dan oshmasligi kerak.")
        return

    question = (message.caption or "").strip()
    if not question:
        question = "Rasmda nima borligini o'zbek tilida tushuntirib bering."
    elif len(question) > MAX_QUESTION_LENGTH:
        await message.reply_text(
            f"Rasm izohi {MAX_QUESTION_LENGTH} belgidan qisqa bo'lishi kerak."
        )
        return

    history = list(context.chat_data.get("conversation_history", []))
    answer = await asyncio.to_thread(
        ask_openrouter,
        question,
        image_data,
        mime_type,
        history,
    )
    remember_turn(context.chat_data, f"[Rasm yuborildi] {question}", answer)
    await message.reply_text(format_answer_for_telegram(answer), parse_mode="HTML")


async def log_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Xabarni qayta ishlashda xatolik yuz berdi", exc_info=context.error)


def main() -> None:
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not telegram_token:
        raise SystemExit(".env faylida TELEGRAM_BOT_TOKEN qiymatini to'ldiring.")
    if not re.match(r"^\d+:[A-Za-z0-9_-]+$", telegram_token):
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN noto'g'ri formatda. BotFather tokenini kiriting."
        )

    application = (
        Application.builder()
        .token(telegram_token)
        .request(
            HTTPXRequest(
                connection_pool_size=8,
                connect_timeout=20,
                read_timeout=60,
                write_timeout=30,
                pool_timeout=10,
            )
        )
        .get_updates_request(
            HTTPXRequest(
                connection_pool_size=1,
                connect_timeout=20,
                read_timeout=30,
                write_timeout=30,
                pool_timeout=10,
            )
        )
        .build()
    )
    application.add_error_handler(log_error)
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("weather", weather_command))
    application.add_handler(CommandHandler("song", song_command))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, answer_question)
    )
    application.add_handler(
        MessageHandler(filters.PHOTO | filters.Document.IMAGE, answer_image)
    )
    logger.info("Bot ishga tushdi, Telegram xabarlari kutilmoqda")
    application.run_polling(timeout=10)


if __name__ == "__main__":
    main()
