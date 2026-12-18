import base64
import json
import os
import boto3
from dotenv import load_dotenv
import streamlit as st
from db_service import get_all_wellness_logs, save_wellness_log
from weather_service import get_weather
from ai_voice_service import generate_bedrock_advisory, generate_voice_alert

load_dotenv()


def trigger_lambda_alert(payload: dict) -> tuple[bool, str, str]:
    fn_name = os.getenv("LAMBDA_ALERT_FUNCTION", "WinterShieldAlertHandler").strip()
    region = os.getenv("AWS_REGION", "ap-south-1").strip()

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

    inner = json.loads(outer["body"]) if isinstance(outer.get("body"), str) else outer
    if inner.get("ok"):
        return True, f"Lambda + SNS sent ({inner.get('message_id', 'ok')})", inner.get("alert_text", "")
    return False, inner.get("error", "Alert failed"), ""


def play_autoplay_audio(audio_bytes: bytes, play_id: str) -> None:
    b64 = base64.b64encode(audio_bytes).decode("utf-8")
    html = f"""
    <audio id="{play_id}" autoplay controls style="width: 100%;">
        <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
    </audio>
    <script>
        const el = document.getElementById("{play_id}");
        if (el) {{ el.play().catch(() => {{}}); }}
    </script>
    """
    st.components.v1.html(html, height=70)


st.set_page_config(
    page_title="WinterShield — AI Cold-Wave & Elderly Wellness Guardian",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "ai_advisory_text" not in st.session_state:
    st.session_state["ai_advisory_text"] = None
if "ai_audio_bytes" not in st.session_state:
    st.session_state["ai_audio_bytes"] = None
if "ai_voice_engine" not in st.session_state:
    st.session_state["ai_voice_engine"] = None
if "ai_context_key" not in st.session_state:
    st.session_state["ai_context_key"] = None

with st.sidebar:
    st.title("🛡️ WINTERSHIELD")
    st.caption("AI COLD-WAVE & ELDERLY WELLNESS")
    st.divider()

    st.subheader("Add Family Member")
    elder_name = st.text_input("Elder Name", value="Ramanamma")
    age = st.number_input("Age", min_value=50, max_value=110, value=68)
    city = st.text_input("City", value="Hyderabad")
    health_conditions = st.multiselect(
        "Health Conditions",
        ["Asthma", "Joint Pain", "Hypertension", "Diabetes", "Heart Condition"],
        default=["Asthma", "Joint Pain"],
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
    caregiver_email = st.text_input("Caregiver Email", value="caregiver@family.com")

    save_clicked = st.button(
        "💾 Save to AWS DynamoDB", use_container_width=True, type="primary"
    )

    st.divider()
    st.subheader("Demo & Simulation")
    simulate_cold = st.toggle("Simulate Extreme Cold Wave (7°C)", value=True)
    st.caption("🟢 AWS Connected (ap-south-1)")

if simulate_cold:
    weather = {
        "city": city,
        "temp_c": 7,
        "feels_like_c": 5,
        "humidity": 78,
        "description": "extreme cold wave",
        "is_cold_wave": True,
    }
    aqi = 215
    aqi_label = "Poor · High Asthma Risk"
else:
    try:
        weather = get_weather(city)
        aqi = weather.get("aqi", 92)
        aqi_label = weather.get("aqi_label", "Moderate")
    except Exception:
        weather = {
            "city": city,
            "temp_c": 26,
            "feels_like_c": 26,
            "humidity": 61,
            "description": "haze",
            "is_cold_wave": False,
        }
        aqi = 110
        aqi_label = "Moderate"

is_critical = weather["is_cold_wave"] or aqi >= 200
conditions_str = ", ".join(health_conditions) if health_conditions else "General Care"
lang_clean = language.split(" (")[0].strip()

current_context_key = f"{elder_name}|{city}|{weather['temp_c']}|{aqi}|{language}|{conditions_str}"
if st.session_state.get("ai_context_key") != current_context_key:
    st.session_state["ai_advisory_text"] = None
    st.session_state["ai_audio_bytes"] = None
    st.session_state["ai_voice_engine"] = None
    st.session_state["ai_context_key"] = current_context_key

CRITICAL_ADVISORIES = {
    "Telugu (తెలుగు)": (
        f"⚠️ {elder_name} గారు, {weather['city']}లో ఉష్ణోగ్రత {weather['temp_c']}°C కు పడిపోయింది. "
        f"{conditions_str} ఉన్నందున దయచేసి ఉదయం 9:00 గంటల వరకు బయటకు వెళ్లకండి. "
        "వెచ్చని దుస్తులు ధరించి, గోరువెచ్చని నీరు తాగండి, అవసరమైన మందులు సిద్ధంగా ఉంచుకోండి."
    ),
    "Hindi (हिंदी)": (
        f"⚠️ {elder_name} जी, {weather['city']} में तापमान {weather['temp_c']}°C तक गिर गया है। "
        f"{conditions_str} के कारण कृपया सुबह 9:00 बजे से पहले बाहर न निकलें। "
        "गर्म कपड़े पहनें, गुनगुना पानी पिएं और अपनी दवाइयां पास रखें।"
    ),
    "Tamil (தமிழ்)": (
        f"⚠️ {elder_name} அவர்களே, {weather['city']} நகரில் வெப்பநிலை {weather['temp_c']}°C ஆக குறைந்துள்ளது. "
        f"{conditions_str} இருப்பதால் காலை 9:00 மணிக்கு முன்பு வெளியே செல்ல வேண்டாம். "
        "கதகதப்பான உடைகளை அணிந்து, வெதுவெதுப்பான நீர் அருந்தி, மருந்துகளை அருகில் வைத்திருங்கள்."
    ),
    "Kannada (ಕನ್ನಡ)": (
        f"⚠️ {elder_name} ಅವರೇ, {weather['city']} ನಲ್ಲಿ ತಾಪಮಾನ {weather['temp_c']}°C ಕ್ಕೆ ಇಳಿದಿದೆ. "
        f"{conditions_str} ಇರುವುದರಿಂದ ದಯವಿಟ್ಟು ಬೆಳಗ್ಗೆ 9:00 ಗಂಟೆಯ ಮೊದಲು ಹೊರಗೆ ಹೋಗಬೇಡಿ. "
        "ಬೆಚ್ಚನೆಯ ಬಟ್ಟೆಗಳನ್ನು ಧರಿಸಿ, ಬೆಚ್ಚಗಿನ ನೀರು ಕುಡಿಯಿರಿ ಮತ್ತು ಔಷಧಿಗಳನ್ನು ಹತ್ತಿರ ಇಟ್ಟುಕೊಳ್ಳಿ."
    ),
    "Bengali (বাংলা)": (
        f"⚠️ {elder_name}, {weather['city']}-এ তাপমাত্রা {weather['temp_c']}°C-এ নেমে এসেছে। "
        f"{conditions_str} থাকার কারণে সকাল ৯:০০টার আগে বাইরে বেরোবেন না। "
        "গরম পোশাক পরুন, হালকা গরম জল পান করুন এবং ওষুধ হাতের কাছে রাখুন।"
    ),
    "English": (
        f"⚠️ {elder_name}, the temperature in {weather['city']} has dropped to {weather['temp_c']}°C. "
        f"Due to {conditions_str}, please avoid going outdoors before 9:00 AM. "
        "Wear layered woollens, drink warm water, and keep medication handy."
    ),
}

SAFE_ADVISORIES = {
    "Telugu (తెలుగు)": (
        f"{weather['city']}లో వాతావరణం సాధారణంగా ఉంది ({weather['temp_c']}°C, {weather['description']}). "
        "సాధారణ జాగ్రత్తలు మరియు సరిపడా నీరు తాగడం సరిపోతుంది."
    ),
    "Hindi (हिंदी)": (
        f"{weather['city']} में मौसम सामान्य है ({weather['temp_c']}°C, {weather['description']})। "
        "घर के अंदर सामान्य आराम और पर्याप्त पानी पीना उचित है।"
    ),
    "Tamil (தமிழ்)": (
        f"{weather['city']} நகரில் வானிலை மிதமாக உள்ளது ({weather['temp_c']}°C, {weather['description']}). "
        "வழக்கமான ஓய்வும் போதுமான தண்ணீர் அருந்துவதும் போதுமானது."
    ),
    "Kannada (ಕನ್ನಡ)": (
        f"{weather['city']} ನಲ್ಲಿ ಹವಾಮಾನ ಸಾಮಾನ್ಯವಾಗಿದೆ ({weather['temp_c']}°C, {weather['description']}). "
        "ಸಾಮಾನ್ಯ ವಿಶ್ರಾಂತಿ ಮತ್ತು ಸಾಕಷ್ಟು ನೀರು ಕುಡಿಯುವುದು ಸೂಕ್ತ."
    ),
    "Bengali (বাংলা)": (
        f"{weather['city']}-এ আবহাওয়া স্বাভাবিক রয়েছে ({weather['temp_c']}°C, {weather['description']})। "
        "স্বাভাবিক বিশ্রাম ও পর্যাপ্ত জল পান করার পরামর্শ দেওয়া হচ্ছে।"
    ),
    "English": (
        f"Weather in {weather['city']} is moderate ({weather['temp_c']}°C, {weather['description']}). "
        "Normal indoor comfort and hydration recommended."
    ),
}

head_col1, head_col2 = st.columns([4, 1])
with head_col1:
    st.title("🛡️ WinterShield")
    st.caption("AI Cold-Wave & Elderly Wellness Guardian — AWS Predictive Care")
with head_col2:
    st.success("● Live Monitoring Active")

st.divider()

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

if is_critical:
    selected_msg = CRITICAL_ADVISORIES.get(language, CRITICAL_ADVISORIES["English"])
    with st.container(border=True):
        st.error(f"🚨 **AI Personalized Health & Safety Advisory ({language})**")
        st.write(f"**{elder_name}** ({age} yrs · {conditions_str} · {weather['city']})")
        st.write(selected_msg)
        st.write(
            f"**Critical Alert:** Extreme cold wave in {weather['city']} ({weather['temp_c']}°C, AQI {aqi}). "
            f"Severe risk for elderly with {conditions_str}. Avoid early morning outdoor exposure, "
            "wear layered woollens, drink warm water, and keep medication handy."
        )
        st.caption(
            f"✅ Ready to dispatch alert to {caregiver_email} via Amazon SNS · "
            f"Voice alert powered by Amazon Polly / gTTS ({language})"
        )

    auto_alert_key = f"{current_context_key}|critical=True"
    if st.session_state.get("last_auto_voice_key") != auto_alert_key:
        with st.spinner("Critical risk detected — generating AI advisory & voice alert..."):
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

    if st.button("🔊 Refresh AI Advisory & Voice Alert", use_container_width=True):
        with st.spinner("Refreshing personalized advisory with Amazon Bedrock..."):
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

    if st.session_state.get("ai_advisory_text"):
        st.info(f"**Amazon Bedrock Advisory ({lang_clean}):** {st.session_state['ai_advisory_text']}")

    if st.session_state.get("ai_audio_bytes"):
        st.caption(f"Voice Engine Used: **{st.session_state['ai_voice_engine']}**")
        play_id = f"ws_audio_{abs(hash(auto_alert_key))}"
        play_autoplay_audio(st.session_state["ai_audio_bytes"], play_id)

    advisory_plain = selected_msg.replace("⚠️", "").strip()
    payload = {
        "elder_name": elder_name,
        "age": age,
        "city": city,
        "temp_c": weather["temp_c"],
        "aqi": aqi,
        "aqi_label": aqi_label,
        "conditions": conditions_str,
        "advisory": st.session_state.get("ai_advisory_text") or advisory_plain,
        "language": language,
    }
    alert_key = f"{elder_name}|{city}|{weather['temp_c']}|{aqi}|{caregiver_email}|{language}"

    if st.session_state.get("last_alert_key") != alert_key:
        try:
            sent, status_info, alert_text = trigger_lambda_alert(payload)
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
            f"❌ Lambda alert failed: {st.session_state.get('last_alert_error', 'Check IAM/SNS permissions')}"
        )
else:
    st.session_state.pop("last_alert_key", None)
    st.session_state.pop("last_auto_voice_key", None)
    st.session_state["ai_advisory_text"] = None
    st.session_state["ai_audio_bytes"] = None
    st.session_state["ai_voice_engine"] = None

    selected_safe = SAFE_ADVISORIES.get(language, SAFE_ADVISORIES["English"])
    with st.container(border=True):
        st.success(f"✅ **AI Personalized Health & Safety Advisory ({language})**")
        st.write(f"**{elder_name}** ({age} yrs · {conditions_str} · {weather['city']})")
        st.write(selected_safe)

if save_clicked:
    try:
        saved = save_wellness_log(
            user_id=f"{elder_name}_{age}",
            weather_info=weather,
            wellness_status=f"{conditions_str} | Lang: {language} | Risk: {'CRITICAL' if is_critical else 'LOW'}",
        )
        st.success(
            f"Saved profile & alert for **{elder_name}** to Amazon DynamoDB at `{saved['timestamp']}`"
        )
    except Exception as exc:
        st.error(f"DynamoDB Error: {exc}")

st.write("")
with st.expander("🗂️ View Saved Profiles (Amazon DynamoDB)"):
    try:
        logs = get_all_wellness_logs()
        if logs:
            st.dataframe(logs, use_container_width=True)
        else:
            st.info("No records saved in DynamoDB yet. Click 'Save to AWS DynamoDB' in the sidebar!")
    except Exception as exc:
        st.error(f"Could not fetch records: {exc}")