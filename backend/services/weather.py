"""Live weather and spray advisory service using Open-Meteo (free, no API key)."""

import httpx

MARATHWADA_DISTRICTS: dict[str, tuple[float, float]] = {
    "Chh. Sambhajinagar": (19.8762, 75.3433),
    "Aurangabad": (19.8762, 75.3433),
    "Jalna": (19.8347, 75.8816),
    "Beed": (18.9891, 75.7601),
    "Latur": (18.4088, 76.5604),
    "Dharashiv": (18.1860, 76.0419),
    "Osmanabad": (18.1860, 76.0419),
    "Nanded": (19.1383, 77.3210),
    "Parbhani": (19.2608, 76.7748),
    "Hingoli": (19.7174, 77.1494),
}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _resolve_coords(district: str) -> tuple[str, float, float]:
    normalized = district.strip().lower()
    for name, coords in MARATHWADA_DISTRICTS.items():
        if name.lower() == normalized:
            return name, coords[0], coords[1]
    return "Latur", *MARATHWADA_DISTRICTS["Latur"]


def build_spray_advisory(today: dict, daily: list[dict]) -> dict:
    rain_mm = today.get("rain_mm", 0.0) or 0.0
    rain_prob = today.get("rain_prob_pct", 0) or 0
    wind_kmh = today.get("wind_max_kmh", 0.0) or 0.0

    if rain_mm >= 2.0 or rain_prob >= 60:
        spray_ok = False
        spray_advice = f"आज फवारणी करू नका — पावसाची शक्यता ({rain_prob}%, {rain_mm} मिमी)."
    elif wind_kmh >= 15.0:
        spray_ok = False
        spray_advice = f"आज फवारणी करू नका — जोरदार वारा आहे ({wind_kmh} किमी/तास)."
    else:
        spray_ok = True
        spray_advice = "आज सकाळी (7 ते 10) किंवा संध्याकाळी (4 ते 6) फवारणी करू शकता."

    dry_days = 0
    for day in daily:
        if (day.get("rain_mm") or 0.0) < 1.0:
            dry_days += 1
        else:
            break

    if dry_days >= 6:
        drought_risk = "मध्यम ते जास्त (सलग कोरडे दिवस)"
    elif dry_days >= 4:
        drought_risk = "मध्यम"
    else:
        drought_risk = "कमी"

    return {
        "spray_ok": spray_ok,
        "spray_advice_mr": spray_advice,
        "consecutive_dry_days_forecast": dry_days,
        "drought_risk_mr": drought_risk,
    }


def get_weather_forecast(district: str = "Latur") -> dict:
    district_name, lat, lng = _resolve_coords(district)
    params = {
        "latitude": lat,
        "longitude": lng,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,et0_fao_evapotranspiration",
        "timezone": "Asia/Kolkata",
        "forecast_days": 7,
    }

    with httpx.Client(timeout=10.0) as client:
        resp = client.get(OPEN_METEO_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    d = data.get("daily", {})
    dates = d.get("time", [])
    daily: list[dict] = []
    for i, dt in enumerate(dates):
        daily.append(
            {
                "date": dt,
                "temp_max_c": d.get("temperature_2m_max", [None] * len(dates))[i],
                "temp_min_c": d.get("temperature_2m_min", [None] * len(dates))[i],
                "rain_mm": d.get("precipitation_sum", [None] * len(dates))[i],
                "rain_prob_pct": d.get("precipitation_probability_max", [None] * len(dates))[i],
                "wind_max_kmh": d.get("wind_speed_10m_max", [None] * len(dates))[i],
                "et0_mm": d.get("et0_fao_evapotranspiration", [None] * len(dates))[i],
            }
        )

    today = daily[0] if daily else {}
    advisory = build_spray_advisory(today, daily)

    return {
        "district": district_name,
        "lat": lat,
        "lng": lng,
        "today": today,
        "advisory": advisory,
        "forecast_7d": daily,
        "source": "Open-Meteo",
    }
