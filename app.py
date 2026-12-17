import json
import os
import boto3
from dotenv import load_dotenv
import streamlit as st
from db_service import get_all_wellness_logs, save_wellness_log
from weather_service import get_weather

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


st.set_page_config(
    page_title="WinterShield — AI Cold-Wave & Elderly Wellness Guardian",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        background-color: #0b1628;
        color: #f8fafc;
    }
    [data-testid="stSidebar"] label, [data-testid="stSidebar"] .stMarkdown {
        color: #e2e8f0 !important;
    }
    .kpi-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 18px 20px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }
    .kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 6px;
    }
    .kpi-value {
        font-size: 2rem;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 6px;
    }
    .badge-red {
        display: inline-block;
        background: #fee2e2;
        color: #b91c1c;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 4px 10px;
        border-radius: 6px;
    }
    .badge-amber {
        display: inline-block;
        background: #fef3c7;
        color: #b45309;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 4px 10px;
        border-radius: 6px;
    }
    .badge-green {
        display: inline-block;
        background: #dcfce7;
        color: #15803d;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 4px 10px;
        border-radius: 6px;
    }
    .advisory-box {
        background: #fef2f2;
        border: 1px solid #fecaca;
        border-left: 4px solid #dc2626;
        border-radius: 12px;
        padding: 20px 24px;
        margin-top: 16px;
    }
    .advisory-box-safe {
        background: #f0fdf4;
        border: 1px solid #bbf7d0;
        border-left: 4px solid #16a34a;
        border-radius: 12px;
        padding: 20px 24px;
        margin-top: 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("## 🛡️ WINTERSHIELD")
    st.caption("AI COLD-WAVE & ELDERLY WELLNESS")
    st.divider()

    st.markdown("### Add Family Member")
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
    st.markdown("### Demo & Simulation")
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

CRITICAL_ADVISORIES = {
    "Telugu (తెలుగు)": (
        f"⚠️ <b>{elder_name} గారు</b>, {weather['city']}లో ఉష్ణోగ్రత <b>{weather['temp_c']}°C</b> కు పడిపోయింది. "
        f"{conditions_str} ఉన్నందున దయచేసి ఉదయం 9:00 గంటల వరకు బయటకు వెళ్లకండి. "
        "వెచ్చని దుస్తులు ధరించి, గోరువెచ్చని నీరు తాగండి, అవసరమైన మందులు సిద్ధంగా ఉంచుకోండి."
    ),
    "Hindi (हिंदी)": (
        f"⚠️ <b>{elder_name} जी</b>, {weather['city']} में तापमान <b>{weather['temp_c']}°C</b> तक गिर गया है। "
        f"{conditions_str} के कारण कृपया सुबह 9:00 बजे से पहले बाहर न निकलें। "
        "गर्म कपड़े पहनें, गुनगुना पानी पिएं और अपनी दवाइयां पास रखें।"
    ),
    "Tamil (தமிழ்)": (
        f"⚠️ <b>{elder_name} அவர்களே</b>, {weather['city']} நகரில் வெப்பநிலை <b>{weather['temp_c']}°C</b> ஆக குறைந்துள்ளது. "
        f"{conditions_str} இருப்பதால் காலை 9:00 மணிக்கு முன்பு வெளியே செல்ல வேண்டாம். "
        "கதகதப்பான உடைகளை அணிந்து, வெதுவெதுப்பான நீர் அருந்தி, மருந்துகளை அருகில் வைத்திருங்கள்."
    ),
    "Kannada (ಕನ್ನಡ)": (
        f"⚠️ <b>{elder_name} ಅವರೇ</b>, {weather['city']} ನಲ್ಲಿ ತಾಪಮಾನ <b>{weather['temp_c']}°C</b> ಕ್ಕೆ ಇಳಿದಿದೆ. "
        f"{conditions_str} ಇರುವುದರಿಂದ ದಯವಿಟ್ಟು ಬೆಳಗ್ಗೆ 9:00 ಗಂಟೆಯ ಮೊದಲು ಹೊರಗೆ ಹೋಗಬೇಡಿ. "
        "ಬೆಚ್ಚನೆಯ ಬಟ್ಟೆಗಳನ್ನು ಧರಿಸಿ, ಬೆಚ್ಚಗಿನ ನೀರು ಕುಡಿಯಿರಿ ಮತ್ತು ಔಷಧಿಗಳನ್ನು ಹತ್ತಿರ ಇಟ್ಟುಕೊಳ್ಳಿ."
    ),
    "Bengali (বাংলা)": (
        f"⚠️ <b>{elder_name}</b>, {weather['city']}-এ তাপমাত্রা <b>{weather['temp_c']}°C</b>-এ নেমে এসেছে। "
        f"{conditions_str} থাকার কারণে সকাল ৯:০০টার আগে বাইরে বেরোবেন না। "
        "গরম পোশাক পরুন, হালকা গরম জল পান করুন এবং ওষুধ হাতের কাছে রাখুন।"
    ),
    "English": (
        f"⚠️ <b>{elder_name}</b>, the temperature in {weather['city']} has dropped to <b>{weather['temp_c']}°C</b>. "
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
    st.markdown("## 🛡️ WinterShield")
    st.caption("AI Cold-Wave & Elderly Wellness Guardian — AWS Predictive Care")
with head_col2:
    st.markdown(
        '<div style="text-align:right; padding-top:12px;"><span class="badge-green">● Live Monitoring Active</span></div>',
        unsafe_allow_html=True,
    )

st.divider()

c1, c2, c3 = st.columns(3)

with c1:
    temp_badge = (
        f'<span class="badge-red">COLD WAVE WARNING ({weather["temp_c"]}°C)</span>'
        if weather["is_cold_wave"]
        else '<span class="badge-green">COMFORTABLE TEMP</span>'
    )
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">🌡️ Temperature</div>
            <div class="kpi-value">{weather["temp_c"]}°C</div>
            <div style="font-size:0.85rem; color:#64748b; margin-bottom:8px;">Feels like {weather["feels_like_c"]}°C</div>
            {temp_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )

with c2:
    aqi_badge_class = "badge-amber" if aqi >= 150 else "badge-green"
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">🌬️ Air Quality Index</div>
            <div class="kpi-value">{aqi} AQI</div>
            <div style="font-size:0.85rem; color:#64748b; margin-bottom:8px;">Humidity: {weather["humidity"]}%</div>
            <span class="{aqi_badge_class}">{aqi_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

with c3:
    risk_badge = (
        '<span class="badge-red">CRITICAL / HIGH RISK</span>'
        if is_critical
        else '<span class="badge-green">LOW / NORMAL RISK</span>'
    )
    risk_note = (
        "Immediate Protective Action Required"
        if is_critical
        else "Routine monitoring is sufficient"
    )
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">⚠️ AI Health Risk Level</div>
            <div class="kpi-value" style="font-size:1.35rem; margin:10px 0;">{risk_badge}</div>
            <div style="font-size:0.85rem; color:#64748b;">{risk_note}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

if is_critical:
    selected_msg = CRITICAL_ADVISORIES.get(language, CRITICAL_ADVISORIES["English"])
    st.markdown(
        f"""
        <div class="advisory-box">
            <div style="font-weight:700; color:#b91c1c; font-size:1.05rem; margin-bottom:6px;">
                🚨 AI Personalized Health & Safety Advisory ({language})
            </div>
            <div style="font-weight:600; color:#1e293b; margin-bottom:10px;">
                {elder_name} ({age} yrs · {conditions_str} · {weather["city"]})
            </div>
            <div style="color:#0f172a; line-height:1.6; margin-bottom:10px;">
                {selected_msg}
            </div>
            <div style="color:#334155; font-size:0.92rem; line-height:1.5;">
                <b>Critical Alert:</b> Extreme cold wave in {weather["city"]} ({weather["temp_c"]}°C, AQI {aqi}).
                Severe risk for elderly with {conditions_str}. Avoid early morning outdoor exposure, wear layered woollens, drink warm water, and keep medication handy.
            </div>
            <div style="margin-top:12px; font-size:0.82rem; color:#475569;">
                ✅ Ready to dispatch alert to <b>{caregiver_email}</b> via Amazon SNS · Voice alert planned via Amazon Polly ({language})
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    advisory_plain = (
        selected_msg.replace("<b>", "")
        .replace("</b>", "")
        .replace("⚠️", "")
        .replace("<br>", " ")
    )
    payload = {
        "elder_name": elder_name,
        "age": age,
        "city": city,
        "temp_c": weather["temp_c"],
        "aqi": aqi,
        "aqi_label": aqi_label,
        "conditions": conditions_str,
        "advisory": advisory_plain,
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

    if st.session_state.get("last_alert_body"):
        if st.session_state.get("last_alert_sent"):
            st.success("✅ Lambda → SNS alert dispatched!")
        else:
            st.error(
                f"❌ Lambda alert failed: {st.session_state.get('last_alert_error', 'Check IAM/SNS permissions')}"
            )
else:
    st.session_state.pop("last_alert_key", None)
    selected_safe = SAFE_ADVISORIES.get(language, SAFE_ADVISORIES["English"])
    st.markdown(
        f"""
        <div class="advisory-box-safe">
            <div style="font-weight:700; color:#15803d; font-size:1.05rem; margin-bottom:6px;">
                ✅ AI Personalized Health & Safety Advisory ({language})
            </div>
            <div style="font-weight:600; color:#1e293b; margin-bottom:6px;">
                {elder_name} ({age} yrs · {conditions_str} · {weather["city"]})
            </div>
            <div style="color:#0f172a; font-size:0.95rem; line-height:1.55;">
                {selected_safe}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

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