
import base64
import json
import os
import boto3
from dotenv import load_dotenv
import streamlit as st

from db_service import get_all_wellness_logs, save_wellness_log
from weather_service import get_weather, search_indian_cities
from ai_voice_service import generate_bedrock_advisory, generate_voice_alert

load_dotenv()


# =====================================
# AWS LAMBDA CAREGIVER ALERT
# =====================================

def trigger_lambda_alert(payload: dict) -> tuple[bool, str, str]:

    fn_name = os.getenv(
        "LAMBDA_ALERT_FUNCTION",
        "WinterShieldAlertHandler"
    ).strip()

    region = os.getenv(
        "AWS_REGION",
        "ap-south-1"
    ).strip()

    client = boto3.client("lambda", region_name=region)

    response = client.invoke(
        FunctionName=fn_name,
        InvocationType="RequestResponse",
        Payload=json.dumps(payload).encode("utf-8"),
    )

    raw_body = response["Payload"].read().decode("utf-8")
    outer = json.loads(raw_body) if raw_body else {}

    if "FunctionError" in response:
        return False, outer.get("errorMessage", "Lambda execution failed"), ""

    inner = (
        json.loads(outer["body"])
        if isinstance(outer.get("body"), str)
        else outer
    )

    if inner.get("ok"):
        return (
            True,
            f"Lambda + SNS sent ({inner.get('message_id', 'ok')})",
            inner.get("alert_text", "")
        )

    return False, inner.get("error", "Alert failed"), ""


# =====================================
# AUDIO PLAYER
# =====================================

def play_autoplay_audio(audio_bytes: bytes, play_id: str) -> None:

    b64 = base64.b64encode(audio_bytes).decode("utf-8")

    html = f"""
    <audio id="{play_id}" controls autoplay style="width:100%;">
        <source src="data:audio/mp3;base64,{b64}" type="audio/mpeg">
    </audio>
    <script>
        const el = document.getElementById("{play_id}");
        if (el) {{
            el.play().catch(() => {{}});
        }}
    </script>
    """

    st.components.v1.html(html, height=75)


# =====================================
# FORECAST VOICE GENERATOR - 6 LANGUAGES
# =====================================

def generate_forecast_voice(weather, elder_name, language):

    forecast_temp = weather.get("forecast_min_temp")

    if forecast_temp is None:
        return None, None

    messages = {

        "Telugu": (
            f"ముందస్తు వాతావరణ హెచ్చరిక. {elder_name} గారు, "
            f"రాబోయే 24 గంటల్లో చలి పెరిగే అవకాశం ఉంది. "
            f"కనిష్ట ఉష్ణోగ్రత {forecast_temp} డిగ్రీల సెల్సియస్ "
            "వరకు తగ్గవచ్చు. దయచేసి వెచ్చని దుస్తులు సిద్ధంగా "
            "ఉంచుకోండి. ఇంట్లో వెచ్చగా ఉండండి."
        ),

        "English": (
            f"Early weather warning. {elder_name}, colder weather "
            f"may arrive within the next 24 hours. The forecast "
            f"minimum temperature is {forecast_temp} degrees Celsius. "
            "Please keep warm clothes ready and stay warm."
        ),

        "Hindi": (
            f"मौसम की अग्रिम चेतावनी। {elder_name} जी, "
            f"अगले 24 घंटों में ठंड बढ़ सकती है। "
            f"न्यूनतम तापमान {forecast_temp} डिग्री सेल्सियस "
            "तक गिर सकता है। कृपया गर्म कपड़े तैयार रखें "
            "और घर के अंदर गर्म रहें।"
        ),

        "Tamil": (
            f"முன்கூட்டிய வானிலை எச்சரிக்கை. {elder_name}, "
            f"அடுத்த 24 மணி நேரத்தில் குளிர் அதிகரிக்கலாம். "
            f"குறைந்தபட்ச வெப்பநிலை {forecast_temp} டிகிரி "
            "செல்சியஸாக இருக்கலாம். தயவுசெய்து வெதுவெதுப்பான "
            "ஆடைகளை தயாராக வைத்துக்கொண்டு வீட்டில் பாதுகாப்பாக இருங்கள்."
        ),

        "Kannada": (
            f"ಮುಂಚಿತ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆ. {elder_name} ಅವರೇ, "
            f"ಮುಂದಿನ 24 ಗಂಟೆಗಳಲ್ಲಿ ಚಳಿ ಹೆಚ್ಚಾಗಬಹುದು. "
            f"ಕನಿಷ್ಠ ತಾಪಮಾನ {forecast_temp} ಡಿಗ್ರಿ ಸೆಲ್ಸಿಯಸ್ "
            "ಆಗಿರಬಹುದು. ದಯವಿಟ್ಟು ಬೆಚ್ಚಗಿನ ಬಟ್ಟೆಗಳನ್ನು ಸಿದ್ಧವಾಗಿಟ್ಟುಕೊಂಡು "
            "ಮನೆಯೊಳಗೆ ಬೆಚ್ಚಗಿರಿ."
        ),

        "Bengali": (
            f"আগাম আবহাওয়ার সতর্কবার্তা। {elder_name}, "
            f"আগামী ২৪ ঘণ্টায় ঠান্ডা বাড়তে পারে। "
            f"সর্বনিম্ন তাপমাত্রা {forecast_temp} ডিগ্রি "
            "সেলসিয়াস হতে পারে। দয়া করে গরম পোশাক প্রস্তুত "
            "রাখুন এবং ঘরের ভিতরে উষ্ণ থাকুন।"
        )
    }

    message = messages.get(language, messages["English"])

    audio_bytes, engine_used = generate_voice_alert(
        text=message,
        language=language
    )

    return audio_bytes, engine_used


# =====================================
# INITIALIZE SESSION STATE
# =====================================

session_defaults = {
    "ai_advisory_text": None,
    "ai_audio_bytes": None,
    "ai_voice_engine": None,
    "ai_context_key": None,
    "last_auto_voice_key": None,
    "last_alert_key": None,
    "last_alert_sent": False,
    "last_alert_error": None,
    "last_alert_body": None,
    "forecast_audio_bytes": None,
    "forecast_voice_engine": None,
    "last_forecast_voice_key": None,
}

for key, default_value in session_defaults.items():
    if key not in st.session_state:
        st.session_state[key] = default_value


# =====================================
# CUSTOM UI DESIGN
# =====================================

st.markdown("""
<style>

.stApp {
    background: #F4F7FC;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1450px;
}

h1, h2, h3 {
    color: #142D4E;
    font-weight: 700;
}

[data-testid="stMetric"] {
    background: white;
    padding: 22px;
    border-radius: 16px;
    border: 1px solid #E1E8F0;
    box-shadow: 0 4px 14px rgba(20,45,78,0.06);
}

[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px;
    border-color: #DCE5EF;
}

.stButton > button {
    border-radius: 10px;
    min-height: 43px;
    font-weight: 600;
    border: none;
    transition: 0.2s ease;
}

.stButton > button[kind="primary"] {
    background: #2457A7;
    color: white;
}

[data-testid="stSidebar"] {
    background: #EAF0F8;
}

[data-testid="stAlert"] {
    border-radius: 12px;
}

.stTextInput input,
.stSelectbox div[data-baseweb="select"] {
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)


# =====================================
# SIDEBAR - ELDER PROFILE
# =====================================


# =====================================
# SIDEBAR - ELDER PROFILE
# =====================================

with st.sidebar:

    st.title("🛡️ WINTERSHIELD")
    st.caption("AI COLD-WAVE & ELDERLY WELLNESS")
    st.divider()

    st.subheader("Add Family Member")

    elder_name = st.text_input(
        "Elder Name",
        placeholder="Enter elder name"
    )

    age = st.number_input(
        "Age",
        min_value=50,
        max_value=110,
        value=None,
        placeholder="Enter age"
    )

    city_results = search_indian_cities("")

    city_labels = [
        item["label"] for item in city_results
    ]

    selected_city_label = st.selectbox(
        "Search Indian City",
        options=city_labels,
        index=None,
        placeholder="Type or search your city",
        key="selected_indian_city"
    )

    city = ""

    if selected_city_label:
        selected_city = next(
            item for item in city_results
            if item["label"] == selected_city_label
        )
        city = f'{selected_city["name"]},IN'

    health_conditions = st.multiselect(
        "Health Conditions",
        [
            "Asthma",
            "Joint Pain",
            "Hypertension",
            "Diabetes",
            "Heart Condition"
        ]
    )

    language = st.selectbox(
        "Language",
        [
            "Telugu (తెలుగు)",
            "English",
            "Hindi (हिंदी)",
            "Tamil (தமிழ்)",
            "Kannada (ಕನ್ನಡ)",
            "Bengali (বাংলা)",
        ],
    )

    caregiver_email = st.text_input(
        "Caregiver Email",
        placeholder="Enter caregiver email"
    )

    save_clicked = st.button(
        "💾 Save to AWS DynamoDB",
        use_container_width=True,
        type="primary"
    )

    st.divider()

    st.subheader("Demo & Simulation")

    simulate_cold = st.toggle(
        "Simulate Extreme Cold Wave (7°C)",
        value=False
    )

    simulate_forecast = st.toggle(
        "Simulate Upcoming Cold-Wave Forecast",
        value=False
    )

    st.caption("AWS region configured: ap-south-1")



# =====================================
# PROFILE VALIDATION
# =====================================

if (
    not elder_name.strip()
    or age is None
    or not city.strip()
    or not caregiver_email.strip()
):

    st.title("🛡️ WinterShield")

    st.info(
        "Please enter Elder Name, Age, City and Caregiver Email "
        "in the sidebar to start WinterShield monitoring."
    )

    st.caption(
        "AI Cold-Wave & Elderly Wellness Guardian"
    )

    st.stop()


if "@" not in caregiver_email or "." not in caregiver_email.split("@")[-1]:

    st.warning("Please enter a valid caregiver email address.")
    st.stop()


# =====================================
# LANGUAGE CLEANUP
# =====================================

lang_clean = language.split(" (")[0].strip()

conditions_str = (
    ", ".join(health_conditions)
    if health_conditions
    else "General Care"
)


# =====================================
# WEATHER DATA
# =====================================

if simulate_cold:

    weather = {
        "city": city,
        "temp_c": 7,
        "feels_like_c": 5,
        "humidity": 78,
        "description": "extreme cold wave",
        "is_cold_wave": True,

        "forecast_available": False,
        "upcoming_cold_wave": False,
        "forecast_min_temp": None,
        "forecast_min_feels_like": None,
        "forecast_time": None,
    }

    aqi = 215
    aqi_label = "Poor · High Asthma Risk"

else:

    try:

        weather = get_weather(city)

        aqi = weather.get("aqi", 92)
        aqi_label = weather.get("aqi_label", "Moderate")

    except Exception as exc:

        st.error(f"Weather API Error: {exc}")

        weather = {
            "city": city,
            "temp_c": 26,
            "feels_like_c": 26,
            "humidity": 61,
            "description": "haze",
            "is_cold_wave": False,

            "forecast_available": False,
            "upcoming_cold_wave": False,
            "forecast_min_temp": None,
            "forecast_min_feels_like": None,
            "forecast_time": None,
        }

        aqi = 110
        aqi_label = "Moderate"


# =====================================
# FORECAST SIMULATION
# =====================================

if simulate_forecast:

    weather["forecast_available"] = True
    weather["upcoming_cold_wave"] = True
    weather["forecast_min_temp"] = 8.0
    weather["forecast_min_feels_like"] = 6.0
    weather["forecast_time"] = "Forecast simulation - next 24 hours"


# =====================================
# CURRENT RISK DETECTION
# =====================================

is_critical = weather["is_cold_wave"] or aqi >= 200


# =====================================
# CURRENT WEATHER CONTEXT
# =====================================

current_context_key = (
    f"{elder_name}|{city}|{weather['temp_c']}|"
    f"{aqi}|{language}|{conditions_str}"
)

if st.session_state.get("ai_context_key") != current_context_key:

    st.session_state["ai_advisory_text"] = None
    st.session_state["ai_audio_bytes"] = None
    st.session_state["ai_voice_engine"] = None

    st.session_state["ai_context_key"] = current_context_key


# =====================================
# SAFE WEATHER ADVISORIES
# =====================================

SAFE_ADVISORIES = {

    "Telugu (తెలుగు)": (
        f"{weather['city']}లో వాతావరణం సాధారణంగా ఉంది "
        f"({weather['temp_c']}°C, {weather['description']}). "
        "సాధారణ జాగ్రత్తలు మరియు సరిపడా నీరు తాగడం సరిపోతుంది."
    ),

    "Hindi (हिंदी)": (
        f"{weather['city']} में मौसम सामान्य है "
        f"({weather['temp_c']}°C, {weather['description']})। "
        "घर के अंदर सामान्य आराम और पर्याप्त पानी पीना उचित है।"
    ),

    "Tamil (தமிழ்)": (
        f"{weather['city']} நகரில் வானிலை மிதமாக உள்ளது "
        f"({weather['temp_c']}°C, {weather['description']}). "
        "வழக்கமான ஓய்வும் போதுமான தண்ணீர் அருந்துவதும் போதுமானது."
    ),

    "Kannada (ಕನ್ನಡ)": (
        f"{weather['city']} ನಲ್ಲಿ ಹವಾಮಾನ ಸಾಮಾನ್ಯವಾಗಿದೆ "
        f"({weather['temp_c']}°C, {weather['description']}). "
        "ಸಾಮಾನ್ಯ ವಿಶ್ರಾಂತಿ ಮತ್ತು ಸಾಕಷ್ಟು ನೀರು ಕುಡಿಯುವುದು ಸೂಕ್ತ."
    ),

    "Bengali (বাংলা)": (
        f"{weather['city']}-এ আবহাওয়া স্বাভাবিক রয়েছে "
        f"({weather['temp_c']}°C, {weather['description']})। "
        "স্বাভাবিক বিশ্রাম ও পর্যাপ্ত জল পান করার পরামর্শ দেওয়া হচ্ছে."
    ),

    "English": (
        f"Weather in {weather['city']} is moderate "
        f"({weather['temp_c']}°C, {weather['description']}). "
        "Normal indoor comfort and hydration recommended."
    ),
}


# =====================================
# MAIN DASHBOARD HEADER
# =====================================

head_col1, head_col2 = st.columns([4, 1])

with head_col1:

    st.title("🛡️ WinterShield")

    st.caption(
        "AI Cold-Wave & Elderly Wellness Guardian — AWS Predictive Care"
    )

with head_col2:

    st.success("● Live Monitoring Active")

st.divider()


# =====================================
# WEATHER METRIC CARDS
# =====================================

c1, c2, c3 = st.columns(3)

with c1:

    with st.container(border=True):

        st.metric(
            label="🌡️ Temperature",
            value=f"{weather['temp_c']}°C",
            delta=f"Feels like {weather['feels_like_c']}°C",
        )

        if weather["is_cold_wave"]:
            st.error(f"COLD WAVE WARNING ({weather['temp_c']}°C)")
        else:
            st.success("COMFORTABLE TEMP")


with c2:

    with st.container(border=True):

        st.metric(
            label="🌬️ Air Quality Index",
            value=f"{aqi} AQI",
            delta=f"Humidity: {weather['humidity']}%",
        )

        if aqi >= 150:
            st.warning(aqi_label)
        else:
            st.success(aqi_label)


with c3:

    with st.container(border=True):

        st.metric(
            label="⚠️ AI Health Risk Level",
            value="CRITICAL / HIGH" if is_critical else "LOW / NORMAL",
        )

        if is_critical:
            st.error("Immediate Protective Action Required")
        else:
            st.success("Routine monitoring is sufficient")


st.write("")


# =====================================
# EARLY COLD-WAVE FORECAST PREDICTION
# =====================================

st.subheader("🔮 Early Cold-Wave Prediction")

if not weather.get("forecast_available", False):

    st.warning(
        "Weather forecast is currently unavailable. "
        "Please try again later."
    )

    st.session_state["forecast_audio_bytes"] = None
    st.session_state["forecast_voice_engine"] = None
    st.session_state["last_forecast_voice_key"] = None


elif weather.get("upcoming_cold_wave", False):

    st.warning("⚠️ UPCOMING COLD-WAVE RISK DETECTED")

    st.write(
        f"Forecast minimum temperature: "
        f"**{weather['forecast_min_temp']}°C**"
    )

    st.write(
        f"Forecast minimum feels-like temperature: "
        f"**{weather['forecast_min_feels_like']}°C**"
    )

    st.write(
        f"Expected cold period: "
        f"**{weather['forecast_time']}**"
    )

    st.info(
        "Please keep warm clothes ready and take precautions."
    )

    forecast_key = (
        f"{elder_name}|{city}|"
        f"{weather['forecast_min_temp']}|"
        f"{weather['forecast_min_feels_like']}|"
        f"{weather['forecast_time']}|{language}"
    )

    if (
        st.session_state.get("last_forecast_voice_key")
        != forecast_key
    ):

        with st.spinner("Generating early warning voice message..."):

            try:

                audio_bytes, engine_used = generate_forecast_voice(
                    weather,
                    elder_name,
                    lang_clean
                )

                if not audio_bytes:
                    raise ValueError(
                        "Voice generator returned empty audio."
                    )

                st.session_state["forecast_audio_bytes"] = audio_bytes
                st.session_state["forecast_voice_engine"] = engine_used
                st.session_state["last_forecast_voice_key"] = forecast_key

            except Exception as exc:

                st.session_state["forecast_audio_bytes"] = None
                st.session_state["forecast_voice_engine"] = None

                st.error(
                    f"Forecast voice generation failed: {exc}"
                )

    if st.session_state.get("forecast_audio_bytes"):

        st.success("🔊 Early warning voice message generated!")

        st.caption(
            f"Selected language: {lang_clean} | "
            f"Voice Engine: {st.session_state['forecast_voice_engine']}"
        )

        st.audio(
            st.session_state["forecast_audio_bytes"],
            format="audio/mp3"
        )

        st.caption(
            "Press Play to hear the advance warning."
        )


else:

    st.success(
        "No upcoming cold-wave risk detected in the next 24 hours."
    )

    if weather.get("forecast_min_temp") is not None:

        st.write(
            f"Forecast minimum temperature: "
            f"**{weather['forecast_min_temp']}°C**"
        )

    st.session_state["forecast_audio_bytes"] = None
    st.session_state["forecast_voice_engine"] = None
    st.session_state["last_forecast_voice_key"] = None


st.divider()


# =====================================
# CURRENT CRITICAL RISK ALERT SYSTEM
# =====================================

if is_critical:

    auto_alert_key = (
        f"{current_context_key}|critical=True"
    )

    if (
        st.session_state.get("last_auto_voice_key")
        != auto_alert_key
    ):

        with st.spinner(
            "Critical risk detected — generating AI advisory & voice alert..."
        ):

            ai_text = generate_bedrock_advisory(
                temp_c=weather["temp_c"],
                aqi=aqi,
                conditions=conditions_str,
                language=lang_clean,
                city=weather["city"],
            )

            audio_bytes, engine_used = generate_voice_alert(
                text=ai_text,
                language=lang_clean,
            )

            st.session_state["ai_advisory_text"] = ai_text
            st.session_state["ai_audio_bytes"] = audio_bytes
            st.session_state["ai_voice_engine"] = engine_used

            st.session_state["last_auto_voice_key"] = auto_alert_key


    with st.container(border=True):

        st.error(
            f"🚨 **AI Personalized Health & Safety Advisory ({language})**"
        )

        st.write(
            f"**{elder_name}** "
            f"({age} yrs · {conditions_str} · {weather['city']})"
        )

        st.caption(
            f"Caregiver alert target: {caregiver_email} (Amazon SNS) · "
            f"Voice: Amazon Polly / gTTS ({language})"
        )


    if st.button(
        "🔊 Refresh AI Advisory & Voice Alert",
        use_container_width=True
    ):

        with st.spinner(
            "Refreshing personalized advisory with Amazon Bedrock..."
        ):

            ai_text = generate_bedrock_advisory(
                temp_c=weather["temp_c"],
                aqi=aqi,
                conditions=conditions_str,
                language=lang_clean,
                city=weather["city"],
            )

            audio_bytes, engine_used = generate_voice_alert(
                text=ai_text,
                language=lang_clean,
            )

            st.session_state["ai_advisory_text"] = ai_text
            st.session_state["ai_audio_bytes"] = audio_bytes
            st.session_state["ai_voice_engine"] = engine_used

            st.session_state["last_auto_voice_key"] = auto_alert_key


    advisory_text = (
        st.session_state.get("ai_advisory_text") or ""
    )

    if advisory_text:

        st.info(
            f"**Amazon Bedrock Advisory ({lang_clean}):** "
            f"{advisory_text}"
        )


    if st.session_state.get("ai_audio_bytes"):

        st.caption(
            f"Voice Engine Used: "
            f"**{st.session_state['ai_voice_engine']}**"
        )

        play_id = f"ws_audio_{abs(hash(auto_alert_key))}"

        play_autoplay_audio(
            st.session_state["ai_audio_bytes"],
            play_id
        )


    # =====================================
    # CAREGIVER EMAIL THROUGH LAMBDA + SNS
    # =====================================

    payload = {

        "elder_name": elder_name,
        "age": age,
        "city": city,
        "temp_c": weather["temp_c"],
        "aqi": aqi,
        "aqi_label": aqi_label,
        "conditions": conditions_str,

        "advisory": (
            advisory_text
            or (
                f"Extreme cold wave in {weather['city']} "
                f"({weather['temp_c']}°C, AQI {aqi})."
            )
        ),

        "caregiver_email": caregiver_email,
        "language": lang_clean,
    }

    alert_key = (
        f"{elder_name}|{city}|{weather['temp_c']}|"
        f"{aqi}|{caregiver_email}|{language}"
    )

    if st.session_state.get("last_alert_key") != alert_key:

        try:

            sent, status_info, alert_text = trigger_lambda_alert(
                payload
            )

            err_text = "" if sent else status_info

        except Exception as exc:

            sent = False
            err_text = str(exc)
            alert_text = ""

        st.session_state["last_alert_key"] = alert_key
        st.session_state["last_alert_sent"] = sent
        st.session_state["last_alert_error"] = err_text
        st.session_state["last_alert_body"] = alert_text


    if st.session_state.get("last_alert_sent"):

        st.success("✅ Lambda → SNS alert dispatched!")

    elif st.session_state.get("last_alert_error"):

        st.error(
            f"❌ Lambda alert failed: "
            f"{st.session_state.get('last_alert_error')}"
        )


# =====================================
# LOW / NORMAL RISK
# =====================================

else:

    st.session_state.pop("last_alert_key", None)

    st.session_state.pop("last_auto_voice_key", None)

    st.session_state["ai_advisory_text"] = None
    st.session_state["ai_audio_bytes"] = None
    st.session_state["ai_voice_engine"] = None

    selected_safe = SAFE_ADVISORIES.get(
        language,
        SAFE_ADVISORIES["English"]
    )

    with st.container(border=True):

        st.success(
            f"✅ **AI Personalized Health & Safety Advisory ({language})**"
        )

        st.write(
            f"**{elder_name}** "
            f"({age} yrs · {conditions_str} · {weather['city']})"
        )

        st.write(selected_safe)


# =====================================
# SAVE WELLNESS DATA TO DYNAMODB
# =====================================

if save_clicked:

    try:

        saved = save_wellness_log(
            user_id=f"{elder_name}_{age}",
            weather_info=weather,

            wellness_status=(
                f"{conditions_str} | "
                f"Lang: {language} | "
                f"Risk: {'CRITICAL' if is_critical else 'LOW'}"
            ),
        )

        st.success(
            f"Saved profile & alert for **{elder_name}** "
            f"to Amazon DynamoDB at `{saved['timestamp']}`"
        )

    except Exception as exc:

        st.error(f"DynamoDB Error: {exc}")


# =====================================
# VIEW SAVED PROFILES
# =====================================

st.write("")

with st.expander("🗂️ View Saved Profiles (Amazon DynamoDB)"):

    try:

        logs = get_all_wellness_logs()

        if logs:

            st.dataframe(
                logs,
                use_container_width=True
            )

        else:

            st.info(
                "No records saved in DynamoDB yet. "
                "Click 'Save to AWS DynamoDB' in the sidebar!"
            )

    except Exception as exc:

        st.error(f"Could not fetch records: {exc}")


# =====================================
# PROJECT DISCLAIMER
# =====================================

st.divider()

st.caption(
    "WinterShield AI provides environmental wellness alerts "
    "based on weather data and project-defined thresholds. "
    "It is not a medical diagnosis or a substitute for official "
    "weather warnings or professional medical advice."
)
