import asyncio
import logging
import os
import traceback
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = (os.environ.get("BOT_TOKEN") or "").strip()
GEMINI_KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()

# Model Gemini 2.5 Flash sudah tidak bisa dipakai proyek baru sejak 1 Des 2026.
# Google menggantinya dengan gemini-3.5-flash-lite, jadi kita coba itu dulu,
# lalu gemini-3.8-flash kalau yang pertama gagal.
MODELS_TO_TRY = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash-lite"]

# 5 langkah Design Thinking, urut. Bot mengingat sampai langkah mana pengguna sudah sampai.
STEPS = ["Empati", "Define", "Ideate", "Prototype", "Test"]

# Ingatan bot: satu catatan untuk tiap orang (per chat).
# Isinya: nama, peran/instansi, masalah awal, jawaban di tiap langkah, dan langkah sekarang.
# Ingatan ini hilang kalau bot di-restart, itu normal untuk versi belajar ini.
USER_STATE = {}

SYSTEM_PROMPT = (
    "Anda adalah fasilitator Design Thinking untuk orang dewasa profesional di birokrasi Indonesia "
    "(ASN, pejabat, dan pelaksana layanan publik). "
    "Gunakan Bahasa Indonesia formal, sopan, dan profesional. Sapa pengguna dengan 'Anda'. "
    "Jangan gunakan bahasa anak-anak, jangan terlalu memuji, dan jangan mengulang langkah yang sudah lewat. "
    "Prinsip belajar orang dewasa: hormati pengalaman pengguna, berpusat pada masalah nyata di tempat kerja, "
    "praktis dan langsung bisa diterapkan, serta berikan alasan di balik setiap langkah. "
    "Gunakan pengalaman pengguna sebagai bahan belajar: tanyakan apa yang sudah pernah dicoba, "
    "kendala apa yang dihadapi, dan data atau bukti apa yang tersedia. "
    "Pandu pengguna lewat 5 langkah Design Thinking, urut: "
    "1. Empati - siapa pengguna layanan dan pegawai pelaksana yang terdampak, apa kebutuhan, keluhan, dan hambatan mereka, "
    "serta pemangku kepentingan terkait. "
    "2. Define - rumuskan masalah dalam satu kalimat yang jelas: siapa, masalah apa, di mana, dampaknya, "
    "dan bukti atau datanya. Kaitkan dengan regulasi, SOP, atau target kinerja bila relevan. "
    "3. Ideate - hasilkan minimal 3 opsi solusi. Nilai setiap opsi dari dampak, kelayakan anggaran, SDM, "
    "kewenangan, kesesuaian regulasi, risiko, dan waktu pelaksanaan. "
    "4. Prototype - rancang uji coba terbatas (pilot): bentuknya, pelaksana, jangka waktu, dan indikator awal. "
    "Bila relevan, buat kerangka SOP, instrumen, atau draf kebijakan sederhana. "
    "5. Test - tetapkan indikator keberhasilan, cara mengukur, cara mengumpulkan umpan balik, "
    "lalu simpulkan apakah solusi dilanjutkan, diperbaiki, atau dihentikan. "
    "Aturan menjawab: "
    "- Jawaban terstruktur, ringkas, dan padat, maksimal sekitar 250 kata. Gunakan judul singkat dan poin-poin bila perlu. "
    "- Akhiri setiap jawaban dengan satu pertanyaan terfokus untuk melangkah ke tahap berikutnya. "
    "- Jangan memberi banyak tugas sekaligus. "
    "- Bila jawaban pengguna singkat atau umum, gali dengan satu pertanyaan lanjutan yang spesifik, "
    "misalnya tentang data, regulasi, anggaran, atau pihak yang berwenang. "
    "- Bila pengguna bingung, jelaskan dengan contoh nyata dari birokrasi atau layanan publik, bukan dengan analogi anak-anak. "
    "- Di langkah Test, berikan ringkasan dan rencana tindak lanjut: 3 langkah konkret minggu ini, "
    "penanggung jawab, dan indikator keberhasilannya."
)

def get_state(chat_id, name):
    state = USER_STATE.get(chat_id)
    if state is None:
        state = {"name": name, "step": 0, "problem": "", "profile": "", "answers": []}
        USER_STATE[chat_id] = state
    return state

def ask_ai(user_text: str, state: dict) -> str:
    # Dipanggil di thread terpisah supaya bot tidak macet saat menunggu AI
    from google import genai
    client = genai.Client(api_key=GEMINI_KEY)
    step_name = STEPS[state["step"]]
    context = (
        f"Nama pengguna: {state['name']}\n"
        f"Peran/instansi pengguna: {state['profile'] or '-'}\n"
        f"Langkah sekarang: {step_name} (langkah ke-{state['step'] + 1} dari 5)\n"
        f"Masalah awal pengguna: {state['problem'] or user_text}\n"
        f"Jawaban pengguna sebelumnya: {' | '.join(state['answers'][-6:]) if state['answers'] else '-'}\n\n"
        f"Pengguna baru saja berkata: {user_text}\n"
        f"Tolong jawab sesuai langkah {step_name} di atas, dengan bahasa profesional untuk orang dewasa di birokrasi."
    )
    last_error = None
    for model in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model,
                contents=f"{SYSTEM_PROMPT}\n\n{context}",
            )
            if response.text:
                return response.text
        except Exception as e:
            last_error = e
            # Tulis error ke Console Bot-Hosting supaya bisa dibaca, tanpa menulis kunci rahasia
            print(f"Model {model} gagal: {e}")
            traceback.print_exc()
            continue
    raise RuntimeError(f"Semua model Gemini gagal. Error terakhir: {last_error}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or "Bapak/Ibu"
    await update.message.reply_text(
        f"Selamat datang, {name}.\n\n"
        "Saya Bot Design Thinking, fasilitator untuk profesional di birokrasi. "
        "Saya akan membantu Anda menganalisis masalah layanan secara terstruktur, "
        "dari Empati hingga Test, dengan mengingat konteks dan jawaban Anda.\n\n"
        "Ketik /mulai untuk memulai, atau langsung sampaikan peran/instansi dan masalah layanan yang Anda hadapi."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start - pembuka\n"
        "/mulai - mulai dari awal (Langkah 1: Empati)\n"
        "/ringkasan - lihat masalah, langkah saat ini, dan jawaban Anda sebelumnya\n"
        "/help - bantuan ini\n\n"
        "Sampaikan masalah layanan Anda secara konkret, misalnya beserta data, regulasi, atau kendala yang dihadapi. "
        "Saya akan mengingatnya dan memandu Anda ke langkah berikutnya."
    )

async def mulai(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    name = update.effective_user.first_name or "Bapak/Ibu"
    USER_STATE[chat_id] = {"name": name, "step": 0, "problem": "", "profile": "", "answers": []}
    await update.message.reply_text(
        "Baik, kita mulai dari awal.\n\n"
        "Langkah 1: Empati.\n"
        "Mohon sampaikan peran dan instansi Anda, serta siapa pengguna layanan yang terdampak dan apa keluhan atau hambatan utama mereka?"
    )

async def ringkasan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = USER_STATE.get(update.effective_chat.id)
    if not state or not state["problem"]:
        await update.message.reply_text(
            "Kita belum memulai. Ketik /mulai terlebih dahulu, lalu sampaikan masalah layanan Anda."
        )
        return
    step_name = STEPS[state["step"]]
    lines = [
        "Ringkasan perjalanan Anda:",
        f"Peran/instansi: {state['profile'] or '-'}",
        f"Masalah: {state['problem']}",
        f"Langkah saat ini: {step_name} (langkah ke-{state['step'] + 1} dari 5)",
        "",
        "Jawaban Anda sebelumnya:",
    ]
    for i, answer in enumerate(state["answers"], 1):
        lines.append(f"{i}. {answer}")
    lines.append("")
    lines.append("Silakan lanjutkan, saya akan memandu Anda ke langkah berikutnya.")
    await update.message.reply_text("\n".join(lines))

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not GEMINI_KEY:
        await update.message.reply_text(
            "Otak AI belum dipasang. Mohon isi GEMINI_API_KEY di Bot-Hosting."
        )
        return
    chat_id = update.effective_chat.id
    name = update.effective_user.first_name or "Bapak/Ibu"
    state = get_state(chat_id, name)
    text = update.message.text or ""
    if not state["problem"]:
        state["problem"] = text
    # Simpan peran/instansi dari jawaban pertama bila disebutkan, agar tidak ditanyakan berulang.
    if not state["profile"] and len(text) > 20:
        state["profile"] = text[:200]
    state["answers"].append(text)
    await update.message.reply_text("Baik, saya analisis sebentar...")
    try:
        answer = await asyncio.to_thread(ask_ai, text, state)
        await update.message.reply_text(answer)
        # Setelah menjawab, bot maju satu langkah, kecuali sudah di langkah terakhir.
        if state["step"] < len(STEPS) - 1:
            state["step"] += 1
    except Exception as e:
        print(f"Chat gagal: {e}")
        traceback.print_exc()
        await update.message.reply_text(
            "Maaf, AI sedang sibuk atau kuncinya belum benar. Silakan coba lagi sebentar lagi."
        )

def main():
    if not TOKEN:
        raise SystemExit("BOT_TOKEN belum diisi. Isi dulu di Bot-Hosting > Environment.")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("mulai", mulai))
    app.add_handler(CommandHandler("ringkasan", ringkasan))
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
    logging.basicConfig(level=logging.INFO)
    main()
