import io
import json
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from gtts import gTTS

AWS_REGION = "ap-south-1"  # Mumbai region


def generate_bedrock_advisory(temp_c, aqi, conditions, language="Telugu", city="Hyderabad"):
    """
    Amazon Bedrock (Nova Micro) use chesi user profile batti
    short & caring winter health advisory text generate chestundi.
    Bedrock access lekapothe fallback text return chestundi.
    """
    prompt = f"""You are WinterShield-AI, a caring health assistant for elderly people in India.
Location: {city}
Temperature: {temp_c}°C
AQI: {aqi}
Health Conditions: {conditions}

Write a short, clear, caring safety advisory (3-4 sentences max) in {language}.
Do not use markdown bullet symbols or emojis."""

    try:
        bedrock = boto3.client("bedrock-runtime", region_name=AWS_REGION)

        body = {
            "messages": [
                {
                    "role": "user",
                    "content": [{"text": prompt}]
                }
            ],
            "inferenceConfig": {
                "maxTokens": 250,
                "temperature": 0.4
            }
        }

        response = bedrock.invoke_model(
            modelId="apac.amazon.nova-micro-v1:0",
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json"
        )

        result = json.loads(response["body"].read())
        return result["output"]["message"]["content"][0]["text"].strip()

    except (BotoCoreError, ClientError, KeyError, IndexError):
        lang = language.lower().strip()
        if lang == "telugu":
            return (
                f"హెచ్చరిక: {city} లో ఉష్ణోగ్రత {temp_c}°C మరియు AQI {aqi} గా ఉంది. "
                f"{conditions} ఉన్నవారు బయటకు వెళ్లకుండా ఇంట్లోనే వెచ్చగా ఉండండి. "
                f"వేడి నీళ్లు తాగండి మరియు మందులు సమయానికి తీసుకోండి."
            )
        elif lang == "hindi":
            return (
                f"चेतावनी: {city} में तापमान {temp_c}°C और AQI {aqi} है। "
                f"{conditions} वाले बुजुर्ग बाहर न जाएं और घर में गर्म रहें। "
                f"गर्म पानी पिएं और दवाइयां समय पर लें।"
            )
        elif lang == "tamil":
            return (
                f"எச்சரிக்கை: {city} நகரில் வெப்பநிலை {temp_c}°C மற்றும் AQI {aqi} ஆக உள்ளது. "
                f"{conditions} உள்ளவர்கள் வெளியே செல்லாமல் வீட்டிலேயே கதகதப்பாக இருங்கள்."
            )
        elif lang == "kannada":
            return (
                f"ಎಚ್ಚರಿಕೆ: {city} ನಲ್ಲಿ ತಾಪಮಾನ {temp_c}°C ಮತ್ತು AQI {aqi} ಆಗಿದೆ. "
                f"{conditions} ಇರುವವರು ಹೊರಗೆ ಹೋಗದೆ ಮನೆಯಲ್ಲೇ ಬೆಚ್ಚಗೆ ಇರಿ."
            )
        elif lang == "marathi":
            return (
                f"इशारा: {city} मध्ये तापमान {temp_c}°C आणि AQI {aqi} आहे. "
                f"{conditions} असलेल्या ज्येष्ठ नागरिकांनी बाहेर जाऊ नये आणि घरीच उबदार राहावे."
            )
        return (
            f"Alert: Temperature in {city} is {temp_c}°C with AQI {aqi}. "
            f"Elderly residents with {conditions} should stay indoors, keep warm, and drink warm water."
        )


def generate_voice_alert(text, language="Telugu"):
    """
    English/Hindi -> Amazon Polly (Neural/Standard voice)
    Telugu & regional languages (or fallback) -> gTTS
    Returns: (audio_bytes, engine_used)
    """
    lang = language.lower().strip()

    # Use Amazon Polly for English and Hindi
    if lang in ("english", "en", "hindi", "hi"):
        try:
            polly = boto3.client("polly", region_name=AWS_REGION)
            voice_id = "Kajal" if lang in ("hindi", "hi") else "Aditi"
            polly_lang = "hi-IN" if lang in ("hindi", "hi") else "en-IN"

            response = polly.synthesize_speech(
                Text=text,
                OutputFormat="mp3",
                VoiceId=voice_id,
                LanguageCode=polly_lang,
                Engine="neural" if voice_id == "Kajal" else "standard"
            )
            audio_bytes = response["AudioStream"].read()
            return audio_bytes, "Amazon Polly"
        except (BotoCoreError, ClientError):
            pass  # Automatically fall back to gTTS

    # Use gTTS for Telugu and other regional languages (or Polly fallback)
    lang_map = {
        "telugu": "te",
        "te": "te",
        "hindi": "hi",
        "hi": "hi",
        "english": "en",
        "en": "en",
        "tamil": "ta",
        "kannada": "kn",
        "malayalam": "ml",
        "bengali": "bn",
        "marathi": "mr",
    }
    gtts_code = lang_map.get(lang, "en")

    mp3_buffer = io.BytesIO()
    tts = gTTS(text=text, lang=gtts_code, slow=False)
    tts.write_to_fp(mp3_buffer)
    mp3_buffer.seek(0)
    return mp3_buffer.read(), "gTTS"
