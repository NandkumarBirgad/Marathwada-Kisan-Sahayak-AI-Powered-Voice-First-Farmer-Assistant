from fastapi import APIRouter, HTTPException, Query

from services.weather import MARATHWADA_DISTRICTS, get_weather_forecast

router = APIRouter(tags=["weather"])


@router.get("/weather")
def weather_endpoint(district: str = Query(default="Latur", description="Marathwada district name")):
    try:
        return get_weather_forecast(district=district)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Weather API error: {exc}") from exc


@router.get("/weather/districts")
def list_districts():
    return {"districts": sorted(set(MARATHWADA_DISTRICTS.keys()))}
