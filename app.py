
import asyncio
import uuid
from pathlib import Path

import edge_tts
from flask import Flask, jsonify, request, send_from_directory


# ---------------------------------
# APPLICATION CONFIGURATION
# ---------------------------------

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DIR = BASE_DIR / "audio"

AUDIO_DIR.mkdir(exist_ok=True)

MAX_TEXT_LENGTH = 5000


# ---------------------------------
# AVAILABLE VOICES
# ---------------------------------

LANGUAGES = {
    "English (US)": {
        "Aria": "en-US-AriaNeural",
        "Jenny": "en-US-JennyNeural",
        "Guy": "en-US-GuyNeural",
        "Davis": "en-US-DavisNeural",
    },
    "English (UK)": {
        "Sonia": "en-GB-SoniaNeural",
        "Ryan": "en-GB-RyanNeural",
    },
    "English (India)": {
        "Neerja": "en-IN-NeerjaNeural",
        "Prabhat": "en-IN-PrabhatNeural",
    },
    "Hindi": {
        "Swara": "hi-IN-SwaraNeural",
        "Madhur": "hi-IN-MadhurNeural",
    },
    "Tamil": {
        "Pallavi": "ta-IN-PallaviNeural",
        "Valluvar": "ta-IN-ValluvarNeural",
    },
    "Telugu": {
        "Shruti": "te-IN-ShrutiNeural",
        "Mohan": "te-IN-MohanNeural",
    },
}


# ---------------------------------
# HOME PAGE
# ---------------------------------

@app.route("/")
def home():
    return app.send_static_file("index.html")


# ---------------------------------
# GET AVAILABLE VOICES
# ---------------------------------

@app.route("/voices", methods=["GET"])
def get_voices():
    return jsonify(LANGUAGES)


# ---------------------------------
# GENERATE SPEECH
# ---------------------------------

@app.route("/generate", methods=["POST"])
def generate_speech():

    data = request.get_json(silent=True) or {}

    text = data.get("text", "").strip()
    voice = data.get("voice", "")
    rate = data.get("rate", "+0%")

    if not text:
        return jsonify({
            "error": "Please enter some text."
        }), 400

    if len(text) > MAX_TEXT_LENGTH:
        return jsonify({
            "error": f"Text cannot exceed {MAX_TEXT_LENGTH} characters."
        }), 400

    available_voices = {
        voice_id
        for language in LANGUAGES.values()
        for voice_id in language.values()
    }

    if voice not in available_voices:
        return jsonify({
            "error": "Please select a valid voice."
        }), 400

    try:
        rate_value = int(rate.replace("%", ""))

        if not -50 <= rate_value <= 50:
            raise ValueError

        rate = f"{rate_value:+d}%"

    except (ValueError, AttributeError):
        return jsonify({
            "error": "Invalid speech rate."
        }), 400

    filename = f"speech_{uuid.uuid4().hex}.mp3"
    output_path = AUDIO_DIR / filename

    try:
        async def create_audio():
            communicator = edge_tts.Communicate(
                text,
                voice,
                rate=rate
            )

            await communicator.save(str(output_path))

        asyncio.run(create_audio())

        return jsonify({
            "message": "Audio generated successfully!",
            "filename": filename,
            "audio_url": f"/audio/{filename}"
        })

    except Exception as error:
        if output_path.exists():
            output_path.unlink()

        app.logger.exception("Speech generation failed")

        return jsonify({
            "error": "Unable to generate speech. Please try again."
        }), 500


# ---------------------------------
# PLAY / ACCESS AUDIO
# ---------------------------------

@app.route("/audio/<filename>")
def play_audio(filename):

    if not filename.startswith("speech_") or not filename.endswith(".mp3"):
        return jsonify({"error": "Invalid audio file."}), 400

    return send_from_directory(
        AUDIO_DIR,
        filename,
        mimetype="audio/mpeg"
    )


# ---------------------------------
# AUDIO HISTORY
# ---------------------------------

@app.route("/history")
def audio_history():

    files = sorted(
        AUDIO_DIR.glob("speech_*.mp3"),
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    history = [
        {
            "filename": file.name,
            "audio_url": f"/audio/{file.name}"
        }
        for file in files
    ]

    return jsonify(history)


# ---------------------------------
# RUN APPLICATION
# ---------------------------------

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
