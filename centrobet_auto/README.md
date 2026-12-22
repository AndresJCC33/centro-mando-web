# CENTROBET AUTO

Toma los picks del Centro de Mando, los busca en TriunfoBet, comprueba que sean exactamente la misma apuesta y los reproduce en un **simulador con créditos virtuales**. Corre solo, no repite apuestas y deja todo anotado.

**No apuesta dinero.** No inicia sesión en TriunfoBet, no pide ni guarda contraseñas y no tiene ninguna función que envíe una apuesta. `tests/test_solo_simulacion.py` revisa el código y falla si alguien la agrega.

## Por qué no entra a la cuenta de TriunfoBet

Revisado el 21-dic-2026 en las páginas oficiales:

- No se encontró un modo de demostración para deportes. Las [condiciones generales](https://triunfobet.com/pages/general-conditions) dicen que no se da crédito virtual por participar en los juegos.
- Los [términos](https://triunfobet.com/pages/terms-and-conditions) prohíben usar software para automatizar apuestas y las condiciones generales prohíben usar inteligencia artificial. La consecuencia puede ser el cierre de la cuenta y la pérdida del saldo.
- Los partidos y las cuotas se ven sin iniciar sesión, así que entrar a la cuenta no agregaría nada.

Del reglamento deportivo solo se leyó una parte (es muy largo); en ella no aparece ningún modo de demostración.

## Dónde se ve y cómo se controla

| | Panel web del teléfono | Panel completo |
|---|---|---|
| Qué es | `centrobet.html`, pestaña **Simulador** del Centro de Mando | `panel.py` (Streamlit) y API (FastAPI) |
| Bot | Corre en GitHub Actions después de cada lectura de TriunfoBet | Corre en tu computadora |
| Control | Actions → *CENTROBET AUTO (simulador)* → *Run workflow* | Botones del panel |

Son dos instalaciones separadas: cada una tiene su propia base de datos y sus propios créditos.

## Instalar en una computadora

Hace falta Python 3.11 o más nuevo.

- **Windows:** doble clic en `arrancar.bat`
- **Mac o Linux:** `./arrancar.sh`
- **Docker:** escribe `CENTROBET_TOKEN=una-clave-larga` en un archivo `.env` y corre `docker compose up -d`

A mano:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
playwright install chromium            # solo para leer la pantalla
python -m centrobet correr             # el bot, sin parar
streamlit run panel.py                 # panel: http://localhost:8501
uvicorn centrobet.api:app              # API:   http://localhost:8000/docs
python -m pytest tests                 # pruebas
```

Otras órdenes: `python -m centrobet ayuda`.

## Cómo está hecho

```
Centro de Mando ──► origen.py ─┐                              ┌─► panel.py (Streamlit)
 (datos/*.json)   origen_web.py│                              ├─► api.py (FastAPI)
                               ▼                              │
                     bot.py ─► validador.py ─► simulador.py ─► SQLite ─► publicar.py ─► centrobet.html
                               ▲        ▲                     ▲
TriunfoBet ──────► destino.py ─┘  nombres.py · mercados.py    │
 (cuotas públicas)                                            │
Marcadores ──────► resultados.py ─────────────────────────────┘
```

| Archivo | Qué hace |
|---|---|
| `centrobet/config.py` | Opciones, con tipo y rango. Un valor fuera de rango se rechaza |
| `centrobet/db.py` | Base SQLite: transacciones y un libro de créditos que no se puede modificar ni borrar |
| `centrobet/red.py` | Descargas con reintentos y espera creciente |
| `centrobet/origen.py` | Lee los picks de los archivos que alimentan la página |
| `centrobet/origen_web.py` | Lee los picks de la pantalla (Playwright y BeautifulSoup), como respaldo o para comparar |
| `centrobet/destino.py` | Cartelera de TriunfoBet y búsqueda del partido |
| `centrobet/nombres.py` | Correspondencia de nombres de equipos |
| `centrobet/mercados.py` | Mercados, líneas, cuotas y calificación |
| `centrobet/validador.py` | Los controles antes de operar |
| `centrobet/simulador.py` | Créditos, topes, paradas, simples y combinadas |
| `centrobet/resultados.py` | Marcadores y liquidación |
| `centrobet/bot.py` | La vuelta completa y el bucle continuo |
| `centrobet/estadisticas.py` | Rendimiento |
| `centrobet/api.py`, `panel.py` | API y panel |
| `centrobet/repeticion.py` | Pasa el bot por los datos del pasado |
| `nube.sh` | Una vuelta en GitHub Actions |

## Qué comprueba antes de operar

Un solo «no» frena la operación, y el panel muestra cuál fue:

1. El partido no ha empezado y faltan al menos 3 minutos.
2. Las cuotas de TriunfoBet tienen 30 minutos o menos.
3. Es el mismo partido: deporte, torneo, hora y **los dos** equipos. Si hay dos candidatos parecidos, no se elige ninguno. Si el pick trae el enlace del evento, tiene que ser el mismo.
4. Es el mismo mercado, el mismo lado y la misma línea. Con +4.5 en el pick y +3.5 en TriunfoBet, no se opera.
5. El margen de la casa es normal (cuotas sin sentido se descartan).
6. Con la cuota de TriunfoBet queda 3 % o más de valor.
7. La cuota no está muy lejos de la del pick.
8. No se repite, hay una sola por partido y no pasa los topes.

Además, el texto que se ve en el pick y sus datos tienen que decir lo mismo.

## Estados de un pick

`NUEVA` → `EN_ESPERA` (algo no pasó; se revisa en cada vuelta) → `SIMULADA`, `DESCARTADA` (empezó o no tiene arreglo) o `RETIRADA` (el Centro de Mando lo quitó; si vuelve, se retoma).

## Topes y paradas

| Situación | Qué pasa |
|---|---|
| 15 operaciones o 150 créditos en el día, o 30 % del saldo en juego | No abre más; sigue cuando haya espacio |
| Pierde 60 créditos en el día, o 10 seguidas | Se pausa y sigue solo al día siguiente |
| El saldo cae 25 % desde su máximo, o baja de 100 | Se detiene hasta que lo reanudes |
| Sin conexión o archivo dañado | No opera; reintenta solo y avisa cuando vuelve |

Todo se cambia en `config.yaml`, en los paneles o con `python -m centrobet config nombre=valor`. En pausa sigue leyendo y anotando resultados.

## Resultados

Se califican con el marcador final y se comparan con lo que dice el Centro de Mando. Si no coinciden, la operación queda abierta y se avisa. Sin marcador a las 72 horas, se devuelven los créditos. En fútbol todo se califica a los 90 minutos. En una combinada, una selección devuelta o anulada no cuenta para el pago.

## Probarlo con el pasado

```bash
python -m centrobet.repeticion --repo .. --desde 2026-12-18 --ver
```

Usa la historia de git: en cada vuelta el bot solo ve lo que estaba publicado a esa hora. Acepta ajustes al final, por ejemplo `simulador.modo_monto=kelly`.

## Seguridad

- La API solo responde en la misma computadora. Para usarla por red hay que poner `CENTROBET_TOKEN` y `CENTROBET_HOSTS`, y conviene una conexión cifrada delante.
- El panel de Streamlit pide clave si existe `CENTROBET_TOKEN`.
- El panel del teléfono es público, como el resto del Centro de Mando: muestra créditos virtuales y ajustes, nada personal.

## Lo que no hace

- No sabe de cuotas en vivo ni de mercados de jugadores.
- No juega líneas de cuarto (2.25, 2.75).
- Las tareas de GitHub pueden retrasarse varios minutos: si una cuota dura muy poco, puede perderla.
- Un buen resultado con créditos no garantiza ganancias con dinero.
