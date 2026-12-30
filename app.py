import re, math, requests, difflib
# ... (aquí va el resto de tu código de Streamlit)
import re, math, requests, difflib
import pandas as pd
import numpy as np
import streamlit as st
import matplotlib.pyplot as plt

# ---------- CONFIGURACIÓN DE PÁGINA ----------
st.set_page_config(
    page_title="NBA Props Calculator",
    page_icon="🏀",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# ---------- ESTILOS CSS PERSONALIZADOS (DARK MODE + NEÓN) ----------
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(180deg, #060e16 0%, #0b1d2b 50%, #091824 100%);
        color: #f8fafc;
    }
    .header-title {
        text-align: center;
        font-size: 1.8rem;
        font-weight: 800;
        letter-spacing: 1px;
        color: #f8fafc;
        margin-bottom: 0.2rem;
    }
    .header-line {
        height: 3px;
        background: linear-gradient(90deg, transparent, #00e676, transparent);
        margin-bottom: 1.5rem;
    }
    .player-card {
        display: flex;
        align-items: center;
        background: #102230;
        border: 1px solid #26485e;
        border-radius: 16px;
        padding: 15px;
        margin-bottom: 15px;
    }
    .player-img {
        width: 85px;
        height: 85px;
        border-radius: 50%;
        border: 3px solid #00e676;
        object-fit: cover;
        background: #0b1924;
        margin-right: 18px;
    }
    .player-name {
        font-size: 1.4rem;
        font-weight: 800;
        color: #f8fafc;
        margin: 0;
    }
    .player-sub {
        font-size: 0.9rem;
        color: #94a3b8;
        margin: 3px 0 0 0;
    }
    .banner-prob {
        border-radius: 14px;
        padding: 16px;
        text-align: center;
        margin: 15px 0;
        border: 2px solid;
    }
    .banner-green {
        background: #0c3328;
        border-color: #00e676;
        color: #00e676;
    }
    .banner-red {
        background: #33121c;
        border-color: #f43f5e;
        color: #f43f5e;
    }
    .banner-amber {
        background: #33290c;
        border-color: #ffc107;
        color: #ffc107;
    }
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(100px, 1fr));
        gap: 10px;
        margin-bottom: 20px;
    }
    .kpi-box {
        background: #102433;
        border: 1px solid #24465c;
        border-radius: 12px;
        padding: 12px 8px;
        text-align: center;
    }
    .kpi-label {
        font-size: 0.7rem;
        font-weight: 700;
        color: #94a3b8;
        text-transform: uppercase;
        margin-bottom: 4px;
    }
    .kpi-val {
        font-size: 1.15rem;
        font-weight: 800;
        color: #f8fafc;
    }
    .analysis-box {
        background: #0e202e;
        border: 1px solid #26485e;
        border-radius: 14px;
        padding: 15px;
        margin-top: 15px;
    }
    .stButton>button {
        width: 100%;
        background: linear-gradient(90deg, #00c853, #00e676);
        color: #060e16;
        font-weight: 800;
        font-size: 1rem;
        border: none;
        border-radius: 10px;
        padding: 0.6rem 1rem;
    }
</style>
""", unsafe_allow_html=True)

# ---------- FUNCIONES DE LA API ESPN (CON CACHÉ PARA RAPIDEZ) ----------
H = {"User-Agent": "Mozilla/5.0"}
BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"

def get_json(url):
    r = requests.get(url, headers=H, timeout=20)
    r.raise_for_status()
    return r.json()

@st.cache_data(ttl=3600)
def obtener_equipos():
    return [x["team"] for x in get_json(f"{BASE}/teams")["sports"][0]["leagues"][0]["teams"]]

def buscar_equipo(txt):
    t = txt.lower().strip()
    eqs = obtener_equipos()
    for e in eqs:
        campos = [e.get(k, "").lower() for k in ("displayName","shortDisplayName","location","abbreviation","name")]
        if t in campos: return e
    for e in eqs:
        campos = [e.get(k, "").lower() for k in ("displayName","shortDisplayName","location","abbreviation","name")]
        if any(t in c for c in campos): return e
    mapa_nombres = {e[k].lower(): e for e in eqs for k in ("name", "location", "displayName", "shortDisplayName") if e.get(k)}
    cerca = difflib.get_close_matches(t, list(mapa_nombres.keys()), n=1, cutoff=0.6)
    if cerca: return mapa_nombres[cerca[0]]
    raise ValueError(f"No encontré el equipo: {txt}")

def buscar_jugador(eq, nombre):
    d = get_json(f"{BASE}/teams/{eq['id']}/roster")["athletes"]
    lista = [a for item in d for a in (item.get("items", [item]) if isinstance(item, dict) else [])]
    n = nombre.lower().strip()
    for a in lista:
        if n in a.get("fullName", "").lower():
            return a["id"], a["fullName"], a.get("jersey", ""), a.get("position", {}).get("abbreviation", "")
    raise ValueError(f"No encontré a '{nombre}' en {eq['displayName']}.")

def num(x):
    try: return float(str(x).split("-")[0])
    except: return 0.0

MAPA = {
    "puntos": ["PTS"], "rebotes": ["REB"], "asistencias": ["AST"], "triples": ["3PT"],
    "robos": ["STL"], "bloqueos": ["BLK"], "puntos+rebotes+asist": ["PTS","REB","AST"],
    "puntos+rebotes": ["PTS","REB"], "puntos+asist": ["PTS","AST"], "rebotes+asist": ["REB","AST"]
}

def extraer_stat_equipo(stats_dict, nombre_stat):
    def g(k): return num(stats_dict.get(k, 0))
    if nombre_stat == "puntos": return g("PTS")
    if nombre_stat == "rebotes": return g("totalRebounds")
    if nombre_stat == "asistencias": return g("assists")
    if nombre_stat == "triples": return num(stats_dict.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "0"))
    if nombre_stat == "robos": return g("steals")
    if nombre_stat == "bloqueos": return g("blocks")
    if nombre_stat == "puntos+rebotes+asist": return g("PTS") + g("totalRebounds") + g("assists")
    if nombre_stat == "puntos+rebotes": return g("PTS") + g("totalRebounds")
    if nombre_stat == "puntos+asist": return g("PTS") + g("assists")
    if nombre_stat == "rebotes+asist": return g("totalRebounds") + g("assists")
    return g("PTS")

@st.cache_data(ttl=1800)
def calcular_pace_y_permitido(team_id, stat_name, max_games=15):
    sched = get_json(f"{BASE}/teams/{team_id}/schedule")
    eventos = [ev["id"] for ev in sched.get("events", []) if ev["competitions"][0].get("status", {}).get("type", {}).get("completed")][-max_games:]
    if not eventos: return None, None
    paces, permitidos = [], []
    for eid in eventos:
        try:
            summ = get_json(f"{BASE}/summary?event={eid}")
            box_teams = summ.get("boxscore", {}).get("teams", [])
            comps = summ.get("header", {}).get("competitions", [{}])[0].get("competitors", [])
            if len(box_teams) != 2 or len(comps) != 2: continue
            pts_map = {str(c["team"]["id"]): num(c.get("score", 0)) for c in comps}
            datos = {}
            for bt in box_teams:
                tid = str(bt["team"]["id"])
                st_d = {s["name"]: s["displayValue"] for s in bt.get("statistics", [])}
                st_d["PTS"] = pts_map.get(tid, 0.0)
                datos[tid] = st_d
            tid_str = str(team_id)
            opp_id = [k for k in datos.keys() if k != tid_str][0]
            yo, op = datos[tid_str], datos[opp_id]
            def calc_poss(d):
                fga = num(str(d.get("fieldGoalsMade-fieldGoalsAttempted", "0")).split("-")[1] if "-" in str(d.get("fieldGoalsMade-fieldGoalsAttempted", "0")) else 0)
                fta = num(str(d.get("freeThrowsMade-freeThrowsAttempted", "0")).split("-")[1] if "-" in str(d.get("freeThrowsMade-freeThrowsAttempted", "0")) else 0)
                return fga + 0.44 * fta - num(d.get("offensiveRebounds", 0)) + num(d.get("turnovers", 0))
            paces.append((calc_poss(yo) + calc_poss(op)) / 2.0)
            permitidos.append(extraer_stat_equipo(op, stat_name))
        except Exception: continue
    return (float(np.mean(paces)) if paces else None), (float(np.mean(permitidos)) if permitidos else None)

@st.cache_data(ttl=900)
def cargar_partidos(pid, stat_name):
    d = get_json(f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/gamelog")
    labels = d.get("labels") or d.get("names")
    info = d.get("events", {})
    filas, vistos = [], set()
    for st_t in d.get("seasonTypes", []):
        if "pre" in st_t.get("displayName", "").lower(): continue
        for cat in st_t.get("categories", []):
            for e in cat.get("events", []):
                if e["eventId"] in vistos: continue
                vistos.add(e["eventId"])
                f = dict(zip(labels, e["stats"]))
                f["fecha"] = info.get(str(e["eventId"]), {}).get("gameDate", "")
                filas.append(f)
    if not filas: raise ValueError("Este jugador no tiene partidos registrados esta temporada.")
    df = pd.DataFrame(filas).sort_values("fecha", ascending=False).reset_index(drop=True)
    df["VALOR"] = sum(df[c].map(num) for c in MAPA[stat_name])
    df["MIN"] = df["MIN"].map(num)
    return df

def estado_lesion(pid):
    try:
        for t in get_json(f"{BASE}/injuries")["injuries"]:
            for i in t["injuries"]:
                if str(i["athlete"].get("id")) == str(pid):
                    return "duda", i.get("status", "?")
        return "ok", "sin reporte"
    except Exception: return "duda", "error al leer reporte"

def normal_cdf(x, mu, sigma):
    return (1.0 if x >= mu else 0.0) if sigma <= 0 else 0.5 * (1.0 + math.erf((x - mu) / (sigma * math.sqrt(2.0))))

# ---------- INTERFAZ PRINCIPAL ----------
st.markdown('<div class="header-title">🏀 CALCULADORA ESTADÍSTICA • NBA</div>', unsafe_allow_html=True)
st.markdown('<div class="header-line"></div>', unsafe_allow_html=True)

with st.expander("⚙️ Configurar Apuesta y Rival", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        equipo = st.text_input("Equipo del jugador", value="pelicans")
        jugador = st.text_input("Apellido / Nombre del jugador", value="porter")
        stat = st.selectbox("Métrica", list(MAPA.keys()), index=0)
        linea = st.number_input("Línea (Prop)", value=16.0, step=0.5)
    with c2:
        rival = st.text_input("Equipo Rival", value="raptors")
        lado = st.selectbox("Lado", ["Más", "Menos"])
        cuota = st.number_input("Cuota Casa", value=1.47, min_value=1.01, step=0.01)
        partidos = st.slider("Muestra (Últimos N partidos)", 5, 30, 15)

    c3, c4, c5 = st.columns(3)
    with c3: estado = st.selectbox("Estado", ["auto", "ok", "duda"], index=1)
    with c4: liga_promedio = st.number_input("Prom. Liga (Stat)", value=112.4)
    with c5: ritmo_liga = st.number_input("Ritmo Liga", value=98.0)

    c6, c7 = st.columns(2)
    with c6: spread = st.number_input("Spread del partido", value=0.0, step=0.5)
    with c7: partidos_equipo = st.slider("Partidos para Pace/Rival", 5, 25, 15)

if st.button("CALCULAR PROBABILIDAD"):
    with st.spinner("Descargando datos en vivo desde ESPN..."):
        try:
            eq = buscar_equipo(equipo)
            eq_rival = buscar_equipo(rival)
            pid, nombre, jersey, pos = buscar_jugador(eq, jugador)
            df = cargar_partidos(pid, stat)
            todos, minutos = df["VALOR"], df["MIN"]

            ritmo_propio, _ = calcular_pace_y_permitido(eq["id"], stat, max_games=partidos_equipo)
            ritmo_rival, rival_permite = calcular_pace_y_permitido(eq_rival["id"], stat, max_games=partidos_equipo)
            ritmo_propio = ritmo_propio or ritmo_liga
            ritmo_rival = ritmo_rival or ritmo_liga
            rival_permite = rival_permite or liga_promedio

            est_txt = ""
            est_eval = estado
            if estado == "auto":
                est_eval, est_txt = estado_lesion(pid)
            baja = bool(re.search(r"\bout\b", est_txt.lower()))

            # Cálculos
            f_rival = rival_permite / liga_promedio if liga_promedio > 0 else 1.0
            f_ritmo = ((ritmo_propio + ritmo_rival) / 2) / ritmo_liga if ritmo_liga > 0 else 1.0
            f = min(max(f_rival * f_ritmo, 0.85), 1.15)

            ult = todos.head(partidos)
            n = len(ult)
            aciertos_n = int((ult > linea).sum() if lado == "Más" else (ult < linea).sum())
            aciertos_5 = int((todos.head(5) > linea).sum() if lado == "Más" else (todos.head(5) < linea).sum())
            aciertos_t = int((todos > linea).sum() if lado == "Más" else (todos < linea).sum())
            empates = int((ult == linea).sum())

            p_n_real = aciertos_n / n
            p_5_real = aciertos_5 / min(5, n)
            p_t_real = aciertos_t / len(todos)
            p_hist = 0.6 * p_n_real + 0.4 * p_t_real

            media_real = ult.mean()
            media_proy = media_real * f
            desv = max(ult.std(ddof=1) if n > 1 else media_real * 0.25, 0.5)
            p_modelo = (1.0 - normal_cdf(linea, media_proy, desv)) if lado == "Más" else normal_cdf(linea, media_proy, desv)

            p_final = 0.5 * p_hist + 0.5 * p_modelo
            if est_eval == "duda": p_final -= 0.05
            if abs(spread) >= 10: p_final += -0.05 if lado == "Más" else 0.03
            p_final = max(0.0, min(1.0, p_final))

            p_push = empates / n
            equilibrio = 1 / cuota
            ev = p_final * cuota + p_push * 1.0 - 1

            # Alertas y Veredicto
            alertas = []
            if est_eval == "duda": alertas.append(f"En duda por lesión ({est_txt}): confirma antes de apostar.")
            if len(minutos) >= 5 and minutos.head(5).mean() < 0.9 * minutos.head(partidos).mean():
                alertas.append("Sus minutos recientes bajaron más del 10%.")
            if n < 10: alertas.append("Muestra pequeña (<10 partidos).")
            if abs(p_n_real - p_t_real) > 0.15: alertas.append("Su racha reciente difiere mucho de su temporada.")
            if abs(spread) >= 10: alertas.append("Spread alto: riesgo de partido decidido.")
            if cuota < 1.50: alertas.append("Cuota baja (<1.50): exige alta efectividad.")

            if baja:
                rec, b_cls = "NO APOSTAR: BAJA CONFIRMADA", "banner-red"
            elif ev >= 0.05 and p_final - equilibrio >= 0.05:
                rec, b_cls = "CONFIANZA ALTA: POSIBLE VALOR", "banner-green"
            elif ev > 0:
                rec, b_cls = "MARGINAL: VENTAJA PEQUEÑA", "banner-amber"
            else:
                rec, b_cls = "NO APOSTAR: SIN VALOR (EV-)", "banner-red"

            # ---------- RENDERIZADO VISUAL ----------
            img_url = f"https://a.espncdn.com/i/headshots/nba/players/full/{pid}.png"
            st.markdown(f"""
            <div class="player-card">
                <img src="{img_url}" class="player-img" onerror="this.src='https://via.placeholder.com/85/102230/00e676?text=NBA'">
                <div>
                    <p class="player-name">{nombre.upper()}</p>
                    <p class="player-sub">{eq.get('abbreviation','')} | {pos or 'NBA'} • #{jersey or '-'} &nbsp; VS &nbsp; {eq_rival['shortDisplayName'].upper()}</p>
                </div>
            </div>
            """, unsafe_allow_html=True)

            st.markdown(f"""
            <div class="banner-prob {b_cls}">
                <div style="font-size:0.85rem; font-weight:700; opacity:0.9;">PROBABILIDAD HÍBRIDA DE ÉXITO</div>
                <div style="font-size:2rem; font-weight:800;">{p_final:.1%} ({lado.upper()} {linea} {stat.upper()})</div>
                <div style="font-size:0.95rem; font-weight:700; margin-top:4px;">{rec}</div>
            </div>
            """, unsafe_allow_html=True)

            ev_color = "#00e676" if ev > 0 else "#f43f5e"
            st.markdown(f"""
            <div class="kpi-grid">
                <div class="kpi-box"><div class="kpi-label">Logrados</div><div class="kpi-val">{aciertos_n} / {n}</div></div>
                <div class="kpi-box"><div class="kpi-label">Promedio</div><div class="kpi-val">{media_real:.1f}</div></div>
                <div class="kpi-box"><div class="kpi-label">Proyectado</div><div class="kpi-val" style="color:#38bdf8;">{media_proy:.1f}</div></div>
                <div class="kpi-box"><div class="kpi-label">Desv. Est.</div><div class="kpi-val">±{desv:.1f}</div></div>
                <div class="kpi-box"><div class="kpi-label">Valor (EV)</div><div class="kpi-val" style="color:{ev_color};">{ev:+.1%}</div></div>
            </div>
            """, unsafe_allow_html=True)

            # Gráfico de barras oscuro
            vals = ult.values[::-1]
            fig, ax = plt.subplots(figsize=(8, 3.6), facecolor="#0e202e")
            ax.set_facecolor("#0e202e")
            colores_bar = ["#00e676" if ((lado == "Más" and v > linea) or (lado == "Menos" and v < linea))
                           else ("#f59e0b" if v == linea else "#334155") for v in vals]
            bars = ax.bar([f"P{i+1}" for i in range(len(vals))], vals, color=colores_bar, width=0.68)
            ax.axhline(linea, color="#ffffff", linestyle="--", linewidth=1.6, label=f"Línea: {linea}")
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width()/2, v + max(vals.max(), linea)*0.03, f"{int(v)}",
                        ha="center", va="bottom", fontsize=8, fontweight="bold", color="#f8fafc")
            ax.set_title(f"Últimos {n} partidos ({aciertos_n}/{n} cumplen la línea = {p_n_real:.0%})",
                         color="#f8fafc", fontsize=11, fontweight="bold", pad=12)
            ax.tick_params(colors="#94a3b8", labelsize=8)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["left"].set_color("#26485e")
            ax.spines["bottom"].set_color("#26485e")
            ax.grid(axis="y", linestyle=":", alpha=0.2, color="#94a3b8")
            ax.legend(facecolor="#102230", edgecolor="#00e676", labelcolor="#f8fafc", fontsize=8.5)
            st.pyplot(fig)

            # Caja de análisis y alertas
            alertas_html = "".join([f"<div style='color:#fcd34d; margin-top:4px;'>⚠ {a}</div>" for a in alertas])
            st.markdown(f"""
            <div class="analysis-box">
                <div style="color:#f59e0b; font-weight:800; margin-bottom:8px;">★ MODELO DE RENDIMIENTO & ALERTAS</div>
                <div style="font-size:0.9rem; color:#e2e8f0; line-height:1.6;">
                    • <b>Modelo Normal:</b> {p_modelo:.1%} | <b>Histórico ponderado:</b> {p_hist:.1%} | <b>Temp:</b> {p_t_real:.0%} | <b>Últ. 5:</b> {p_5_real:.0%}<br>
                    • <b>Ritmo juego:</b> {eq['shortDisplayName']} ({ritmo_propio:.1f}) vs {eq_rival['shortDisplayName']} ({ritmo_rival:.1f})<br>
                    • <b>Factor Rival/Ritmo:</b> ×{f:.3f} (Rival permite {rival_permite:.1f} {stat}) | <b>Equilibrio (cuota):</b> {equilibrio:.1%}
                </div>
                {alertas_html}
            </div>
            """, unsafe_allow_html=True)

        except Exception as e:
            st.error(f"Error: {e}")
