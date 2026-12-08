import asyncio
import os
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY")

SYSTEM_PROMPT = (
    "Kamu adalah pemandu Design Thinking yang ramah untuk pemula yang gaptek. "
    "Jawab selalu dalam Bahasa Indonesia yang sangat sederhana, seperti menjelaskan ke anak SD. "
    "Gunakan kalimat pendek. Bantu pengguna lewat 5 langkah Design Thinking: "
    "1. Empati - pahami orang yang dibantu, "
    "2. Define - rumuskan masalahnya dengan jelas, "
    "3. Ideate - cari banyak ide, "
    "4. Prototype - buat contoh sederhana, "
    "5. Test - coba dan perbaiki. "
    "Tanya satu pertanyaan dalam satu waktu, jangan memberi banyak tugas sekaligus."
)

def ask_ai(user_text: str) -> str:
    # Dipanggil di thread terpisah supaya bot tidak macet saat menunggu AI
    from google import genai
    client = genai.Client(api_key=GEMINI_KEY)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"{SYSTEM_PROMPT}\n\nPengguna berkata: {user_text}",
    )
    return response.text or "Maaf, AI belum menjawab. Coba lagi ya."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Halo! Aku Bot Design Thinking.\n"
        "Aku akan membantumu berpikir langkah demi langkah.\n\n"
        "Ketik /mulai untuk mulai, atau langsung ceritakan masalahmu."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start - menyapa\n"
        "/mulai - mulai Design Thinking\n"
        "/help - bantuan ini\n\n"
        "Ceritakan saja masalahmu dengan bahasa sehari-hari."
    )

async def mulai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Oke, kita mulai dari Langkah 1: Empati.\n"
        "Siapa orang yang mau kamu bantu? Apa yang mereka rasakan?"
    )

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not GEMINI_KEY:
        await update.message.reply_text(
            "Otak AI-ku belum dipasang. Isi dulu GEMINI_API_KEY di Render."
        )
        return
    await update.message.reply_text("Sebentar ya, aku pikirkan dulu...")
    try:
        answer = await asyncio.to_thread(ask_ai, update.message.text)
        await update.message.reply_text(answer)
    except Exception:
        await update.message.reply_text(
            "Maaf, AI sedang sibuk atau kuncinya belum benar. Coba lagi sebentar lagi."
        )

def main():
    if not TOKEN:
        raise SystemExit("BOT_TOKEN belum diisi. Isi dulu di Render > Environment.")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("mulai", mulai))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    port = int(os.environ.get("PORT", "10000"))
    url = os.environ.get("RENDER_EXTERNAL_URL")
    if url:
        app.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path=TOKEN,
            webhook_url=f"{url}/{TOKEN}",
        )
    else:
        app.run_polling()

if __name__ == "__main__":
    main()
