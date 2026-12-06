# Pronóstico de Costa Rica

Dashboard del reto BIS08 de Estructuras de Datos. Explorá el pronóstico de San José, Cartago, Liberia, Limón y Puntarenas para los próximos 3, 5 o 7 días. Los dos filtros actualizan las métricas, los gráficos, la conclusión y la tabla diaria.

![Dashboard de Streamlit con los filtros, los gráficos y la conclusión para San José](captura.png)

## Cómo ejecutarlo

Usá Python 3.12 y una conexión a internet. Desde la carpeta del proyecto, creá y activá un entorno virtual.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS o Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Con el entorno activo, instalá las dependencias y arrancá la app.

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

Abrí [http://localhost:8501](http://localhost:8501) si el navegador no se abre automáticamente. Si PowerShell bloquea la activación, usá el ejecutable del entorno directamente.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Fuente y tratamiento de los datos

- **API pública** [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs). El endpoint consultado es `https://api.open-meteo.com/v1/forecast`. La consulta educativa no requiere una clave.
- **Extracción.** `requests.get()` envía las coordenadas de las cinco ciudades en una sola petición. El JSON contiene siete días por ubicación, con temperatura mínima y máxima en °C y precipitación acumulada diaria en mm. Las fechas usan la zona horaria de Costa Rica.
- **Validación.** pandas normaliza el JSON en 35 filas y cinco columnas. Se comprueba que estén las cinco ubicaciones, que cada una tenga siete fechas consecutivas y que los valores sean numéricos y coherentes. La app informa si hay un problema de conexión, un error HTTP o un cambio en el formato de la respuesta.
- **Actualización.** `st.cache_data` conserva la respuesta válida por 15 minutos para que cambiar un filtro no implique otra consulta. El botón **Actualizar datos** permite consultar de nuevo. La hora visible corresponde a la última extracción.
- **Interpretación.** Los datos son pronósticos. Las líneas muestran la máxima y la mínima de cada día, y las barras muestran el acumulado diario previsto en milímetros. La conclusión identifica la máxima del período y los días con más precipitación prevista.

## Investigación previa

| Pregunta | Aplicación en el reto |
| --- | --- |
| ¿Qué es una API REST y cómo se usa GET? | Una API REST expone recursos por HTTP. Este proyecto usa `requests.get(url, params=..., timeout=...)` para recuperar el pronóstico. |
| ¿Qué es JSON y cómo pasa a pandas? | JSON representa datos con objetos, listas y valores. `response.json()` produce estructuras de Python y `pd.DataFrame()` convierte los arreglos diarios en filas y columnas. |
| ¿Qué puede fallar? | Una consulta puede tardar, fallar por red, devolver un error HTTP o cambiar de estructura. Se fijan tiempos de espera, se comprueba el estado HTTP y se valida el contenido antes de graficar. |
| ¿Qué hacen los componentes de Streamlit? | `st.title()` muestra el título, `st.write()` presenta texto, `st.dataframe()` muestra la tabla y `st.selectbox()` devuelve la opción elegida. |
| ¿Qué cambia respecto de un gráfico fijo? | La app vuelve a calcular el subconjunto y las visualizaciones cada vez que se elige otra ciudad o período. |
| ¿Cómo se inicia? | Desde la terminal con `streamlit run app.py`. |
| ¿Para qué sirve `st.cache_data`? | Reutiliza el resultado de la descarga durante un tiempo definido y evita consultas repetidas al ajustar los filtros. |

[Guía de Requests](https://requests.readthedocs.io/en/latest/user/quickstart/) · [Documentación de la caché de Streamlit](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data)
