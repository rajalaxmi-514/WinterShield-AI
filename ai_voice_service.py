
import io
import json
import boto3

from botocore.exceptions import BotoCoreError, ClientError
from gtts import gTTS


AWS_REGION = "ap-south-1"

SUPPORTED_LANGUAGES = {
    "telugu": "Telugu",
    "english": "English",
    "hindi": "Hindi",
    "tamil": "Tamil",
    "kannada": "Kannada",
    "bengali": "Bengali"
}


def generate_bedrock_advisory(
    temp_c,
    aqi,
    conditions,
    language,
    city="Hyderabad"
):
    """
    Generates an elderly-friendly environmental safety advisory
    strictly in the language selected by the user.
    """

    lang = (language or "").strip().lower()

    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(
            "Please select a supported language."
        )

    selected_language = SUPPORTED_LANGUAGES[lang]

    prompt = f"""
You are WinterShield AI, an elderly environmental wellness assistant.

Generate a short, clear and caring safety advisory.

IMPORTANT LANGUAGE RULE:
- Write the COMPLETE advisory ONLY in {selected_language}.
- Do not use English sentences or mix languages.
- Use natural, simple language that elderly people can understand.
- Do not translate the language name.
- Use the appropriate native script.

ENVIRONMENT DETAILS:
Location: {city}
Temperature: {temp_c}°C
Air Quality Index: {aqi}
Existing Health Conditions: {conditions}

INSTRUCTIONS:
1. Write a maximum of 3 to 4 short sentences.
2. Give practical cold-weather and air-quality precautions.
3. Consider the provided health conditions where relevant.
4. Do not invent medical conditions or prescribe medicines.
5. Do not claim to diagnose or treat any disease.
6. Do not use Markdown bullets or emojis.
7. Return only the advisory text in {selected_language}.
"""

    try:
        bedrock = boto3.client(
            "bedrock-runtime",
            region_name=AWS_REGION
        )

        body = {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"text": prompt}
                    ]
                }
            ],
            "inferenceConfig": {
                "maxTokens": 250,
                "temperature": 0.2
            }
        }

        response = bedrock.invoke_model(
            modelId="apac.amazon.nova-micro-v1:0",
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json"
        )

        result = json.loads(
            response["body"].read()
        )

        advisory = (
            result["output"]["message"]["content"][0]["text"]
            .strip()
        )

        if not advisory:
            raise ValueError("Empty Bedrock advisory")

        return advisory

    except (
        BotoCoreError,
        ClientError,
        KeyError,
        IndexError,
        TypeError,
        ValueError
    ) as exc:

        print("Bedrock advisory error:", str(exc))

        return generate_fallback_advisory(
            temp_c,
            aqi,
            conditions,
            lang,
            city
        )


def generate_fallback_advisory(
    temp_c,
    aqi,
    conditions,
    language,
    city
):

    if language == "telugu":
        return (
            f"{city} లో ఉష్ణోగ్రత {temp_c}°C మరియు AQI {aqi} గా ఉంది. "
            f"{conditions} ఉన్నవారు చలికి మరియు గాలి కాలుష్యానికి దూరంగా ఉండండి. "
            "వెచ్చని దుస్తులు ధరించి, అవసరం లేకపోతే బయటకు వెళ్లకండి. "
            "ఏవైనా ఆరోగ్య సమస్యలు ఉంటే కుటుంబ సభ్యులకు తెలియజేయండి."
        )

    elif language == "english":
        return (
            f"The temperature in {city} is {temp_c}°C and the AQI is {aqi}. "
            f"People with {conditions} should take extra precautions against cold "
            "weather and air pollution. Wear warm clothing and avoid unnecessary "
            "outdoor activities. Inform a family member if you feel unwell."
        )

    elif language == "hindi":
        return (
            f"{city} में तापमान {temp_c}°C और AQI {aqi} है। "
            f"{conditions} से प्रभावित बुजुर्ग ठंड और वायु प्रदूषण से बचने के लिए "
            "अतिरिक्त सावधानी बरतें। गर्म कपड़े पहनें और अनावश्यक रूप से बाहर न जाएं। "
            "अस्वस्थ महसूस होने पर परिवार के सदस्य को सूचित करें।"
        )

    elif language == "tamil":
        return (
            f"{city} நகரில் வெப்பநிலை {temp_c}°C மற்றும் AQI {aqi} ஆக உள்ளது. "
            f"{conditions} உள்ளவர்கள் குளிர் மற்றும் காற்று மாசுபாட்டிலிருந்து "
            "தங்களைப் பாதுகாத்துக் கொள்ளுங்கள். வெதுவெதுப்பான ஆடைகளை அணிந்து, "
            "தேவையற்ற வெளிப்புறச் செயல்களைத் தவிர்க்கவும். உடல்நிலை சரியில்லையெனில் "
            "குடும்பத்தினரிடம் தெரிவிக்கவும்."
        )

    elif language == "kannada":
        return (
            f"{city} ನಲ್ಲಿ ತಾಪಮಾನ {temp_c}°C ಮತ್ತು AQI {aqi} ಇದೆ. "
            f"{conditions} ಇರುವವರು ಚಳಿ ಮತ್ತು ವಾಯುಮಾಲಿನ್ಯದಿಂದ ಹೆಚ್ಚುವರಿ ಮುನ್ನೆಚ್ಚರಿಕೆ "
            "ವಹಿಸಿ. ಬೆಚ್ಚಗಿನ ಬಟ್ಟೆಗಳನ್ನು ಧರಿಸಿ ಮತ್ತು ಅನಗತ್ಯವಾಗಿ ಹೊರಗೆ ಹೋಗಬೇಡಿ. "
            "ಅಸ್ವಸ್ಥತೆ ಕಂಡುಬಂದರೆ ಕುಟುಂಬದವರಿಗೆ ತಿಳಿಸಿ."
        )

    elif language == "bengali":
        return (
            f"{city}-এ তাপমাত্রা {temp_c}°C এবং AQI {aqi}। "
            f"{conditions} থাকা বয়স্ক ব্যক্তিরা ঠান্ডা ও বায়ুদূষণ থেকে "
            "নিজেদের রক্ষা করতে অতিরিক্ত সতর্কতা অবলম্বন করুন। গরম পোশাক পরুন "
            "এবং অপ্রয়োজনীয়ভাবে বাইরে যাবেন না। অসুস্থ বোধ করলে পরিবারের সদস্যকে জানান।"
        )

    raise ValueError("Unsupported language")


def generate_voice_alert(text, language="Telugu"):
    """
    English/Hindi -> Amazon Polly
    Regional languages -> gTTS
    Returns: (audio_bytes, engine_used)
    """

    lang = (language or "").strip().lower()

    lang_map = {
        "telugu": "te",
        "english": "en",
        "hindi": "hi",
        "tamil": "ta",
        "kannada": "kn",
        "bengali": "bn"
    }

    if lang not in lang_map:
        raise ValueError("Unsupported voice language")

    if lang in ("english", "hindi"):
        try:
            polly = boto3.client(
                "polly",
                region_name=AWS_REGION
            )

            voice_id = (
                "Kajal" if lang == "hindi" else "Aditi"
            )

            polly_lang = (
                "hi-IN" if lang == "hindi" else "en-IN"
            )

            response = polly.synthesize_speech(
                Text=text,
                OutputFormat="mp3",
                VoiceId=voice_id,
                LanguageCode=polly_lang,
                Engine="standard"
            )

            audio_bytes = response["AudioStream"].read()

            return audio_bytes, "Amazon Polly"

        except (BotoCoreError, ClientError) as exc:
            print("Polly error, using gTTS:", str(exc))

    mp3_buffer = io.BytesIO()

    tts = gTTS(
        text=text,
        lang=lang_map[lang],
        slow=False
    )

    tts.write_to_fp(mp3_buffer)
    mp3_buffer.seek(0)

    return mp3_buffer.read(), "gTTS"
