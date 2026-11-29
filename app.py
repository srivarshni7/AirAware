
import streamlit as st
import requests
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="AirAware | Urban Air Assistant",
    page_icon="🌍",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #07111f, #10253a);
    color: #f1f5f9;
}

[data-testid="stMetric"] {
    background: rgba(255,255,255,.06);
    padding: 18px;
    border: 1px solid #29445c;
    border-radius: 15px;
}

[data-testid="stMetricValue"],
[data-testid="stMetricValue"] div,
[data-testid="stMetricValue"] span {
    color: #ffffff !important;
}

[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] div,
[data-testid="stMetricLabel"] span {
    color: #f1f5f9 !important;
}

[data-testid="stMetricDelta"] {
    color: #ffffff !important;
}

div.stButton > button {
    background: #00c896;
    color: #07111f;
    border-radius: 10px;
    font-weight: 700;
    border: 0;
}

h1, h2, h3 {
    color: #e7f5ff;
}
</style>
""", unsafe_allow_html=True)


def aqi_status(aqi):
    if aqi <= 50:
        return "Good", "🟢"
    if aqi <= 100:
        return "Moderate", "🟡"
    if aqi <= 150:
        return "Unhealthy for Sensitive Groups", "🟠"
    if aqi <= 200:
        return "Unhealthy", "🔴"
    if aqi <= 300:
        return "Very Unhealthy", "🟣"
    return "Hazardous", "⚫"


def get_city(city):
    url = "https://geocoding-api.open-meteo.com/v1/search"

    r = requests.get(
        url,
        params={
            "name": city,
            "count": 1,
            "language": "en",
            "format": "json"
        },
        timeout=15
    )
    r.raise_for_status()

    results = r.json().get("results")

    if not results:
        return None

    return results[0]


def get_air_data(lat, lon):
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,"
            "ozone,sulphur_dioxide,us_aqi,european_aqi"
        ),
        "timezone": "auto"
    }

    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()

    return r.json()


def get_ai_advice(city, aqi, status, pollutants, api_key):
    prompt = f"""You are a friendly urban air quality and health awareness assistant.

City: {city}
US AQI: {aqi} ({status})
Pollutants: {pollutants}

Give a concise response with:
1. What this AQI level means in plain English.
2. Three practical precautions for today.
3. Advice for sensitive people.

Avoid diagnosing medical conditions.
Do not invent air quality data.
"""

    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": "openai/gpt-oss-120b",
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.4
        },
        timeout=30
    )

    if not r.ok:
        raise RuntimeError(
            f"Groq API ({r.status_code}): {r.text}"
        )

    return r.json()["choices"][0]["message"]["content"]


# Header
st.markdown("# 🌍 AirAware")
st.markdown("### Your AI-powered urban air quality companion")
st.caption("Monitor air pollution. Understand your exposure. Make informed choices.")


# Sidebar
with st.sidebar:
    st.markdown("## ⚙️ Settings")

    city_input = st.text_input("Enter a city", "Chennai")

    groq_key = st.text_input(
        "Groq API key (optional)",
        type="password",
        help="AI recommendations require a Groq API key."
    )

    st.markdown("---")

    st.caption(
        "Live data powered by Open-Meteo. "
        "AI advice powered by Groq when a key is provided."
    )


# City selection
if st.button("🌍 Check Air Quality", type="primary"):
    st.session_state["city"] = city_input.strip()
    st.session_state.pop("ai_advice", None)
    st.session_state.pop("ai_error", None)

if "city" not in st.session_state:
    st.session_state["city"] = "Chennai"

city = st.session_state["city"]


try:
    location = get_city(city)

    if not location:
        st.error("City not found. Please try another city name.")
        st.stop()

    data = get_air_data(
        location["latitude"],
        location["longitude"]
    )

    current = data.get("current", {})

    aqi = current.get("us_aqi")

    if aqi is None:
        st.error("AQI data is currently unavailable for this location.")
        st.stop()

    status, emoji = aqi_status(aqi)

    resolved_city = location.get("name", city)
    country = location.get("country", "")

    pollutants = {
        "PM2.5": current.get("pm2_5"),
        "PM10": current.get("pm10"),
        "CO": current.get("carbon_monoxide"),
        "NO2": current.get("nitrogen_dioxide"),
        "O3": current.get("ozone"),
        "SO2": current.get("sulphur_dioxide")
    }


    # Location information
    st.markdown(f"## 📍 {resolved_city}, {country}")

    st.caption(
        f"Updated: {current.get('time', 'Unavailable')} "
        "· Data supplied by Open-Meteo"
    )


    # AQI metrics
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "🌫️ US Air Quality Index",
        f"{aqi}",
        f"{emoji} {status}"
    )

    col2.metric(
        "🌍 European AQI",
        current.get("european_aqi", "N/A")
    )

    col3.metric(
        "📍 Location",
        f"{location['latitude']:.2f}, "
        f"{location['longitude']:.2f}"
    )


    # Pollutant chart
    st.markdown("## 🧪 Pollutant levels")

    chart_data = pd.DataFrame({
        "Pollutant": list(pollutants.keys()),
        "Value": [
            v if v is not None else 0
            for v in pollutants.values()
        ]
    })

    fig = px.bar(
        chart_data,
        x="Pollutant",
        y="Value",
        color="Pollutant",
        title="Current pollutant measurements",
        template="plotly_dark"
    )

    fig.update_layout(
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )

    st.plotly_chart(fig, width="stretch")


    # Individual pollutant metrics
    c1, c2, c3 = st.columns(3)

    for col, name, val in zip(
        [c1, c2, c3],
        list(pollutants.keys())[:3],
        list(pollutants.values())[:3]
    ):
        col.metric(
            name,
            f"{val if val is not None else 'N/A'}"
        )

    c4, c5, c6 = st.columns(3)

    for col, name, val in zip(
        [c4, c5, c6],
        list(pollutants.keys())[3:],
        list(pollutants.values())[3:]
    ):
        col.metric(
            name,
            f"{val if val is not None else 'N/A'}"
        )


    # Health interpretation
    st.markdown("## 🩺 What does this mean?")

    if aqi <= 50:
        st.success(
            "Air quality is good. Most people can enjoy outdoor activities."
        )
    elif aqi <= 100:
        st.info(
            "Air quality is generally acceptable. "
            "Some sensitive individuals may experience effects."
        )
    elif aqi <= 150:
        st.warning(
            "Sensitive groups should reduce prolonged "
            "or intense outdoor activity."
        )
    elif aqi <= 200:
        st.error(
            "Everyone may begin to experience effects. "
            "Consider reducing outdoor exertion."
        )
    else:
        st.error(
            "Air pollution is elevated. Consider limiting "
            "outdoor activity and follow local guidance."
        )


    # AI advisor
    st.markdown("## 🤖 AI Health & Activity Advisor")

    if groq_key:

        if st.button("✨ Generate personalized AI advice"):

            with st.spinner("AI is analyzing current air quality..."):

                try:
                    st.session_state["ai_advice"] = get_ai_advice(
                        resolved_city,
                        aqi,
                        status,
                        pollutants,
                        groq_key
                    )

                    st.session_state.pop("ai_error", None)

                except Exception as e:
                    st.session_state["ai_error"] = str(e)
                    st.session_state.pop("ai_advice", None)


        if st.session_state.get("ai_error"):
            st.error(
                f"AI request failed: {st.session_state['ai_error']}"
            )

        if st.session_state.get("ai_advice"):
            st.markdown(st.session_state["ai_advice"])

    else:

        st.info(
            "Enter your Groq API key in the sidebar "
            "to unlock AI-powered advice."
        )

        st.markdown("""
        **General precautions**

        - Check local air quality before outdoor activities.
        - Sensitive individuals should take extra precautions during pollution episodes.
        - Close windows when outdoor pollution is high, and ventilate when conditions improve.
        - Seek professional medical advice for concerning symptoms.
        """)


    st.markdown("---")

    st.caption(
        "AirAware is an informational tool, not a medical device. "
        "AQI values may vary by source and location."
    )


except requests.exceptions.RequestException as e:

    st.error(
        f"Could not retrieve live data. Please try again later. Details: {e}"
    )

except Exception as e:

    st.error(f"Something went wrong: {e}")
