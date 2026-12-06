from datetime import datetime
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import requests
import streamlit as st

API_URL = "https://api.open-meteo.com/v1/forecast"
API_DOCS = "https://open-meteo.com/en/docs"
TIMEZONE = "America/Costa_Rica"
FORECAST_DAYS = 7
CITIES = {
    "San José": (9.933, -84.083),
    "Cartago": (9.864, -83.920),
    "Liberia": (10.635, -85.438),
    "Limón": (9.990, -83.036),
    "Puntarenas": (9.976, -84.838),
}
DAILY_FIELDS = {
    "time": "Fecha",
    "temperature_2m_min": "Mínima",
    "temperature_2m_max": "Máxima",
    "precipitation_sum": "Precipitación",
}
MIN_TEMP, MAX_TEMP, PRECIPITATION = list(DAILY_FIELDS.values())[1:]


def normalize_forecast(payload):
    """Convierte el JSON de Open-Meteo en una fila por ciudad y fecha."""
    if not isinstance(payload, list) or len(payload) != len(CITIES):
        raise ValueError("La respuesta no incluye el pronóstico de todas las ciudades.")

    frames = []
    for location_id, (city, location) in enumerate(zip(CITIES, payload)):
        if not isinstance(location, dict) or location.get("location_id", 0) != location_id:
            raise ValueError("No se pudo identificar el orden de las ciudades.")
        daily = location.get("daily")
        if not isinstance(daily, dict):
            raise ValueError(f"No hay pronóstico diario para {city}.")
        for field in DAILY_FIELDS:
            if not isinstance(daily.get(field), list) or len(daily[field]) != FORECAST_DAYS:
                raise ValueError(f"El pronóstico de {city} está incompleto.")

        frame = pd.DataFrame({label: daily[field] for field, label in DAILY_FIELDS.items()})
        frame["Fecha"] = pd.to_datetime(frame["Fecha"], format="%Y-%m-%d", errors="coerce")
        if frame["Fecha"].isna().any():
            raise ValueError(f"El pronóstico de {city} contiene fechas inválidas.")
        expected_dates = pd.date_range(frame["Fecha"].iloc[0], periods=FORECAST_DAYS)
        if not pd.DatetimeIndex(frame["Fecha"]).equals(expected_dates):
            raise ValueError(f"El pronóstico de {city} contiene fechas inválidas o discontinuas.")

        for column in (MIN_TEMP, MAX_TEMP, PRECIPITATION):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        valid_readings = (
            frame[MIN_TEMP].between(-90, 60)
            & frame[MAX_TEMP].between(-90, 60)
            & frame[MAX_TEMP].ge(frame[MIN_TEMP])
            & frame[PRECIPITATION].ge(0)
            & frame[PRECIPITATION].lt(float("inf"))
        )
        if not valid_readings.all():
            raise ValueError(f"El pronóstico de {city} contiene valores faltantes o fuera de rango.")

        frames.append(frame.assign(Ciudad=city))
    return pd.concat(frames, ignore_index=True)


@st.cache_data(ttl=900, show_spinner=False)
def fetch_forecast():
    """Consulta las cinco ubicaciones en un GET y guarda el resultado 15 minutos."""
    latitudes, longitudes = zip(*CITIES.values())
    response = requests.get(
        API_URL,
        params={
            "latitude": ",".join(map(str, latitudes)),
            "longitude": ",".join(map(str, longitudes)),
            "daily": ",".join(field for field in DAILY_FIELDS if field != "time"),
            "forecast_days": FORECAST_DAYS,
            "timezone": TIMEZONE,
            "temperature_unit": "celsius",
            "precipitation_unit": "mm",
        },
        timeout=(5, 15),
    )
    response.raise_for_status()
    data = normalize_forecast(response.json())
    return data, datetime.now(ZoneInfo(TIMEZONE))


def format_number(value):
    return f"{value:.1f}".replace(".", ",")


def chart_date_axis(data):
    return alt.X(
        "Fecha:T",
        title="Fecha",
        axis=alt.Axis(format="%d/%m", values=data["Fecha"].tolist(), labelAngle=0, grid=False),
    )


def temperature_chart(data):
    temperatures = data.melt(
        id_vars="Fecha",
        value_vars=[MAX_TEMP, MIN_TEMP],
        var_name="Serie",
        value_name="Temperatura",
    )
    return (
        alt.Chart(temperatures)
        .mark_line(point=alt.OverlayMarkDef(size=58, filled=True), strokeWidth=3)
        .encode(
            x=chart_date_axis(data),
            y=alt.Y("Temperatura:Q", title="Temperatura (°C)", scale=alt.Scale(zero=False)),
            color=alt.Color(
                "Serie:N",
                sort=[MAX_TEMP, MIN_TEMP],
                scale=alt.Scale(domain=[MAX_TEMP, MIN_TEMP], range=["#1E54AD", "#087E77"]),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            tooltip=[
                alt.Tooltip("Fecha:T", format="%d/%m", title="Fecha"),
                alt.Tooltip("Serie:N", title="Serie"),
                alt.Tooltip("Temperatura:Q", format=".1f", title="Temperatura (°C)"),
            ],
        )
        .properties(height=270)
    )


def precipitation_chart(data):
    peak = float(data[PRECIPITATION].max())
    return (
        alt.Chart(data)
        .mark_bar(color="#087E77", cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=24)
        .encode(
            x=chart_date_axis(data),
            y=alt.Y(
                f"{PRECIPITATION}:Q",
                title="Precipitación (mm)",
                scale=alt.Scale(domainMin=0, domainMax=1 if peak == 0 else peak * 1.15),
            ),
            tooltip=[
                alt.Tooltip("Fecha:T", format="%d/%m", title="Fecha"),
                alt.Tooltip(f"{PRECIPITATION}:Q", format=".1f", title="Precipitación (mm)"),
            ],
        )
        .properties(height=270)
    )


def peak_dates(data, column):
    days = data.loc[data[column].eq(data[column].max()), "Fecha"].dt.strftime("%d/%m").tolist()
    return " y ".join([", ".join(days[:-1]), days[-1]]) if len(days) > 1 else days[0]


def conclusion(data, city):
    maximum = format_number(data[MAX_TEMP].max())
    highest_precipitation = data[PRECIPITATION].max()
    temperature = f"En **{city}**, la máxima prevista es de **{maximum} °C** ({peak_dates(data, MAX_TEMP)})."
    if highest_precipitation == 0:
        return f"{temperature} No se prevén precipitaciones en el período seleccionado."
    amount = format_number(highest_precipitation)
    dates = peak_dates(data, PRECIPITATION)
    return f"{temperature} El mayor acumulado diario de precipitación previsto es de **{amount} mm** ({dates})."


def main():
    st.set_page_config(page_title="Pronóstico de Costa Rica", page_icon="🌦️", layout="wide")
    st.title("Pronóstico de Costa Rica")
    st.write("Explorá cómo cambian la temperatura y la precipitación prevista en cinco ciudades durante los próximos siete días.")

    city_column, period_column, refresh_column = st.columns([2, 2, 1], vertical_alignment="bottom")
    city = city_column.selectbox("Ciudad", CITIES)
    days = period_column.selectbox("Período desde hoy", [3, 5, 7], index=2, format_func=lambda value: f"{value} días")
    if refresh_column.button("Actualizar datos", width="stretch"):
        fetch_forecast.clear()

    try:
        with st.spinner("Consultando Open-Meteo…"):
            forecast, fetched_at = fetch_forecast()
    except requests.Timeout:
        st.error("Open-Meteo tardó demasiado en responder. Intentá actualizar los datos en unos momentos.")
        return
    except requests.RequestException:
        st.error("No se pudo conectar con Open-Meteo. Revisá la conexión o intentá actualizar los datos.")
        return
    except ValueError as error:
        st.error(f"No se pudo interpretar el pronóstico de Open-Meteo. {error}")
        return

    data = forecast.loc[forecast["Ciudad"].eq(city)].head(days)
    first_date, last_date = data["Fecha"].iloc[[0, -1]].dt.strftime("%d/%m/%Y")
    st.caption(
        f"Del {first_date} al {last_date} · Consultado el {fetched_at:%d/%m/%Y a las %H:%M} (hora de Costa Rica) · [Open-Meteo]({API_DOCS})"
    )

    high, low, rain = st.columns(3)
    high.metric("Temperatura máxima", f"{format_number(data[MAX_TEMP].max())} °C", border=True)
    low.metric("Temperatura mínima", f"{format_number(data[MIN_TEMP].min())} °C", border=True)
    rain.metric("Precipitación acumulada", f"{format_number(data[PRECIPITATION].sum())} mm", border=True)

    left, right = st.columns(2)
    with left.container(border=True):
        st.subheader("Temperatura por día")
        st.altair_chart(temperature_chart(data), width="stretch")
        st.caption("Las líneas muestran la máxima y la mínima previstas.")
    with right.container(border=True):
        st.subheader("Precipitación por día")
        st.altair_chart(precipitation_chart(data), width="stretch")
        st.caption("Cada barra representa el acumulado previsto de ese día.")

    st.subheader("Conclusión")
    st.info(conclusion(data, city), icon="📌")

    st.subheader("Pronóstico diario")
    st.dataframe(
        data[["Fecha", MIN_TEMP, MAX_TEMP, PRECIPITATION]],
        hide_index=True,
        width="stretch",
        column_config={
            "Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
            MIN_TEMP: st.column_config.NumberColumn("Mínima (°C)", format="%.1f"),
            MAX_TEMP: st.column_config.NumberColumn("Máxima (°C)", format="%.1f"),
            PRECIPITATION: st.column_config.NumberColumn("Precipitación (mm)", format="%.1f"),
        },
    )

    with st.expander("Fuente y revisión de datos"):
        st.write(
            f"Consulta GET a [Open-Meteo Weather Forecast API]({API_DOCS}). "
            f"Se recibieron **{len(forecast)} filas** para **{forecast['Ciudad'].nunique()} ciudades**, "
            f"con **{len(forecast.columns)} columnas** por fila."
        )
        st.code(API_URL, language=None)
        st.caption(
            "Se verifican los campos requeridos, siete fechas consecutivas por ciudad, "
            "temperaturas dentro del rango esperado, mínima menor o igual a máxima "
            "y precipitación finita y no negativa."
        )


if __name__ == "__main__":
    main()
