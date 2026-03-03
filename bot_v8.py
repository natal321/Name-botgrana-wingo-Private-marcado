# -*- coding: utf-8 -*-
# BotGrana WingoGol v8.1 - Render.com ready
# Mini HTTP server embutido para manter o Render acordado 24h
import threading, time, requests, os
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler

# ═══════════════════════════════════════════════════════════════
#  CONFIGURACOES — edite apenas aqui
# ═══════════════════════════════════════════════════════════════
TOKEN        = "8169719357:AAG_07KeWAYvHL0bfUhGWStztPCJHKlLbjE"
CHAT_ID      = "-1002713150569"
API_CURRENT  = "https://draw.ar-lottery01.com/WinGo/WinGo_1M.json"
API_HISTORY  = "https://draw.ar-lottery01.com/WinGo/WinGo_1M/GetHistoryIssuePage.json"

VALOR_BASE   = 1.00   # aposta inicial R$1
GALE_MULT    = 3.0    # multiplicador 3x  (1 -> 3 -> 9 -> 27 -> 81 -> 243)
MAX_GALES    = 5      # ate 5 reentradas
PAYOUT       = 1.96   # multiplicador de premio bruto
STOP_WIN     = 20.0   # para ao lucrar R$20
STOP_LOSS    = -20.0  # para ao perder R$20
PAUSA_APOS   = 3      # pausa apos N losses consecutivos
PAUSA_ROUNDS = 2      # rodadas a pular na pausa
SLEEP        = 1.5    # intervalo entre polls (seg)
HIST_N       = 100    # rodadas buscadas da API
JANELA       = 30     # janela para calculo de probabilidade
STREAK_MIN   = 3      # streak minimo para inversao
PROB_LIM     = 54.0   # limiar de probabilidade (%)
REPORT_N     = 10     # relatorio a cada N entradas
SEP          = "--------------------"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0 Safari/537.36",
    "Accept":     "application/json, */*",
    "Referer":    "https://ar-lottery01.com/",
    "Origin":     "https://ar-lottery01.com",
}

# Emojis
E_BOT  = "\U0001f916"; E_OK   = "\U0001f7e2"; E_ERR  = "\u274c"
E_WARN = "\u26a0";     E_IN   = "\U0001f3b0"; E_WIN  = "\u2705"
E_LOSE = "\u274c";     E_GALE = "\U0001f504"; E_DIN  = "\U0001f4b0"
E_AZUL = "\U0001f535"; E_AMAR = "\U0001f7e1"; E_BR   = "\U0001f1e7\U0001f1f7"
E_CHART= "\U0001f4ca"; E_REL  = "\U0001f4cb"; E_FIRE = "\U0001f525"
E_SKULL= "\U0001f480"; E_CLOCK= "\u23f1";     E_PAUSA= "\u23f8"
E_STOP = "\U0001f6d1"; E_TROFE= "\U0001f3c6"; E_STR  = "\U0001f501"
E_PIN  = "\U0001f4cc"; E_BRAIN= "\U0001f9e0"; E_NEW  = "\U0001f195"

running    = False
bot_thread = None
start_time = datetime.now()

# ═══════════════════════════════════════════════════════════════
#  MINI HTTP SERVER — mantém o Render.com acordado
#  UptimeRobot pinga /health a cada 5 min, impedindo o spin-down
# ═══════════════════════════════════════════════════════════════
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        uptime = int((datetime.now() - start_time).total_seconds() // 60)
        status = "RUNNING" if running else "STOPPED"
        body   = "BotGrana v8.1 | Status: {} | Uptime: {}min".format(status, uptime)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))
    def log_message(self, *args):
        pass  # silencia logs do servidor HTTP

def iniciar_http_server():
    PORT = int(os.environ.get("PORT", 8080))
    srv  = HTTPServer(("0.0.0.0", PORT), HealthHandler)
    print("[HTTP] Servidor de saude na porta {}".format(PORT))
    srv.serve_forever()

http_thread = threading.Thread(target=iniciar_http_server, daemon=True)
http_thread.start()

# ─── tabela de apostas para exibicao rapida ─────────────────────
def tabela_gales():
    linhas = []
    acum   = 0.0
    for i in range(MAX_GALES + 1):
        v    = round(VALOR_BASE * (GALE_MULT ** i), 2)
        acum += v
        lab  = "Entrada" if i == 0 else "Gale {}".format(i)
        linhas.append("  {}: R${:.2f}  (acum R${:.2f})".format(lab, v, acum))
    return "\n".join(linhas)

# ═══════════════════════════════════════════════════════════════
#  TELEGRAM
# ═══════════════════════════════════════════════════════════════
def send(txt):
    try:
        r = requests.post(
            "https://api.telegram.org/bot{}/sendMessage".format(TOKEN),
            data={"chat_id": CHAT_ID, "text": str(txt)[:4096]},
            timeout=15)
        j = r.json()
        if j.get("ok"):
            return j["result"]["message_id"]
    except Exception as e:
        print("[SEND ERR]", e)
    return None

def edit(mid, txt):
    if not mid:
        return
    try:
        requests.post(
            "https://api.telegram.org/bot{}/editMessageText".format(TOKEN),
            data={"chat_id": CHAT_ID, "message_id": mid, "text": str(txt)[:4096]},
            timeout=15)
    except Exception:
        pass

def ts():
    return datetime.now().strftime("%d/%m %H:%M:%S")

# ═══════════════════════════════════════════════════════════════
#  API WINGO
# ═══════════════════════════════════════════════════════════════
def get_cur():
    for _ in range(4):
        try:
            r = requests.get(API_CURRENT, headers=HEADERS, timeout=8)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(2)
    return None

def get_hist_raw(n=100):
    for _ in range(4):
        try:
            r = requests.get(
                API_HISTORY,
                params={"pageNo": 1, "pageSize": n},
                headers=HEADERS,
                timeout=12)
            if r.status_code == 200:
                data  = r.json()
                lista = (
                    data.get("data", {}).get("list") or
                    data.get("list") or
                    data.get("data", {}).get("records") or
                    data.get("records") or []
                )
                if lista:
                    return lista
        except Exception:
            pass
        time.sleep(2)
    return []

def extrair_issue(data):
    tentativas = [
        lambda d: d.get("current", {}).get("issueNumber"),
        lambda d: d.get("currentIssue", {}).get("issueNumber"),
        lambda d: d.get("data", {}).get("current", {}).get("issueNumber"),
        lambda d: d.get("data", {}).get("currentIssue", {}).get("issueNumber"),
        lambda d: str(d.get("issueNumber", "")),
    ]
    for fn in tentativas:
        try:
            v = fn(data)
            if v and str(v) not in ("None", ""):
                return str(v)
        except Exception:
            pass
    return ""

def get_num_from_hist(issue_alvo, lista):
    issue_alvo = str(issue_alvo)
    for item in lista:
        iss = str(item.get("issueNumber") or item.get("issue") or "")
        if iss == issue_alvo:
            num = item.get("number") or item.get("winNumber") or item.get("num")
            if num is not None:
                return int(num)
    return None

# ═══════════════════════════════════════════════════════════════
#  WAIT_RESULT
# ═══════════════════════════════════════════════════════════════
def wait_result(issue_alvo, timeout=95):
    issue_alvo = str(issue_alvo)
    deadline   = time.time() + timeout
    print("{} Aguardando resultado {}...".format(E_CLOCK, issue_alvo[-8:]))

    while time.time() < deadline:
        try:
            d = get_cur()
            if d is None:
                time.sleep(2)
                continue
            cur = extrair_issue(d)
            if cur and cur != issue_alvo:
                print("{} Rodada mudou -> {}. Buscando no historico...".format(E_OK, cur[-8:]))
                for tentativa in range(7):
                    lista = get_hist_raw(10)
                    num   = get_num_from_hist(issue_alvo, lista)
                    if num is not None:
                        print("{} Resultado: {}".format(E_OK, num))
                        return num
                    print("[{}/7] Aguardando indexacao...".format(tentativa + 1))
                    time.sleep(3)
                # fallback: pega o mais recente
                lista = get_hist_raw(3)
                if lista:
                    num = lista[0].get("number") or lista[0].get("winNumber")
                    if num is not None:
                        print("{} Resultado (fallback): {}".format(E_WARN, int(num)))
                        return int(num)
                return None
            time.sleep(SLEEP)
        except Exception as e:
            print("[wait_result]", e)
            time.sleep(2)

    print("{} Timeout".format(E_WARN))
    return None

# ═══════════════════════════════════════════════════════════════
#  ANALISE
# ═══════════════════════════════════════════════════════════════
def cats_from_hist(lista):
    cats = []
    for item in lista:
        n = item.get("number") or item.get("winNumber") or item.get("num")
        if n is not None:
            try:
                cats.append("S" if int(n) <= 4 else "B")
            except Exception:
                pass
    return cats

def calc_streak(cats):
    if not cats:
        return 0, "?"
    cor, cnt = cats[0], 0
    for c in cats:
        if c == cor:
            cnt += 1
        else:
            break
    return cnt, cor

def decidir(cats):
    if len(cats) < 5:
        return "B", 50.0, "Fallback BIG (hist insuficiente)"

    janela = cats[:JANELA]
    total  = len(janela)
    ps     = janela.count("S") / total * 100
    pb     = 100 - ps
    sn, sc = calc_streak(cats)

    # Camada 1: inversao de streak
    if sn >= STREAK_MIN:
        inv      = "B" if sc == "S" else "S"
        conf     = min(50 + sn * 5, 82)
        nome_sc  = "SMALL" if sc == "S" else "BIG"
        nome_inv = "BIG"   if inv == "B" else "SMALL"
        return inv, conf, "{} Streak {}x {} -> {}".format(E_STR, sn, nome_sc, nome_inv)

    # Camada 2: probabilidade dominante
    if pb >= PROB_LIM:
        return "B", pb, "{} BIG domina {:.0f}% (ult.{})".format(E_CHART, pb, total)
    if ps >= PROB_LIM:
        return "S", ps, "{} SMALL domina {:.0f}% (ult.{})".format(E_CHART, ps, total)

    # Camada 3: ligeira vantagem (fallback suave)
    if pb >= ps:
        return "B", 50 + (pb - 50) * 0.5, "{} BIG ligeiro {:.0f}%".format(E_CHART, pb)
    return "S", 50 + (ps - 50) * 0.5, "{} SMALL ligeiro {:.0f}%".format(E_CHART, ps)

def barra(p, w=20):
    f = max(0, min(w, int(round(p / 100 * w))))
    return "#" * f + "." * (w - f)

# ═══════════════════════════════════════════════════════════════
#  BOT PRINCIPAL
# ═══════════════════════════════════════════════════════════════
def bot():
    global running

    saldo        = 0.0
    lucro        = 0.0
    wins         = losses = entradas = 0
    seq_w        = seq_l = mw = ml = 0
    t0           = datetime.now()
    last_issue   = None
    cats         = []
    skip_rounds  = 0
    gale_nivel   = 0
    gale_decisao = None
    gale_total   = 0.0
    gale_mid     = None
    erros_api    = 0       # contador de erros consecutivos da API
    MAX_ERROS    = 10      # reconecta apos N erros

    # ── Mensagem de inicio ──────────────────────────────────────
    send("\n".join([
        "{}{} BotGrana WingoGol v8.0 {}{}".format(E_BR, E_BOT, E_BOT, E_BR),
        "Iniciado: {}".format(ts()),
        SEP,
        "{} Base: R${:.2f} | Gales: {} | Mult: {}x | Payout: {}x".format(
            E_DIN, VALOR_BASE, MAX_GALES, int(GALE_MULT), PAYOUT),
        "{} Stop Win: R${:.0f} | Stop Loss: R${:.0f}".format(
            E_TROFE, STOP_WIN, abs(STOP_LOSS)),
        "{} Historico: {} rodadas | Janela: {}".format(
            E_CHART, HIST_N, JANELA),
        "{} Streak min: {}x | Prob min: {:.0f}%".format(
            E_STR, STREAK_MIN, PROB_LIM),
        SEP,
        "{} Sequencia de apostas:".format(E_DIN),
        tabela_gales(),
        SEP,
        "{} Carregando historico...".format(E_BRAIN),
    ]))

    # ── Historico inicial ───────────────────────────────────────
    lista_ini = get_hist_raw(HIST_N)
    cats      = cats_from_hist(lista_ini)

    if cats:
        ps_i             = cats.count("S") / len(cats) * 100
        pb_i             = 100 - ps_i
        sn_i, sc_i       = calc_streak(cats)
        dec_i, cf_i, rz_i = decidir(cats)
        send("\n".join([
            "",
            "{} ANALISE INICIAL - {} rodadas".format(E_CHART, len(cats)),
            SEP,
            "{} SMALL: {:.0f}%  {}".format(E_AZUL, ps_i, barra(ps_i)),
            "{} BIG:   {:.0f}%  {}".format(E_AMAR, pb_i, barra(pb_i)),
            SEP,
            "{} Streak: {}x [{}]".format(
                E_STR, sn_i, "SMALL" if sc_i == "S" else "BIG"),
            "{} Tendencia: {} ({:.0f}%)".format(
                E_AZUL if dec_i == "S" else E_AMAR,
                "SMALL" if dec_i == "S" else "BIG", cf_i),
            "  {}".format(rz_i),
            "{} Bot ATIVO! Aguardando rodada...".format(E_OK),
        ]))
    else:
        cats = ["B", "S", "B", "B", "S", "B", "S", "B", "B", "S"] * 5
        send("{} Historico indisponivel - fallback interno ativo".format(E_WARN))

    # ══════════════════════════════════════════════════════════════
    #  LOOP PRINCIPAL
    # ══════════════════════════════════════════════════════════════
    while running:
        try:
            d = get_cur()
            if d is None:
                erros_api += 1
                if erros_api >= MAX_ERROS:
                    send("{} API sem resposta por {} tentativas. Aguardando 60s...".format(
                        E_WARN, erros_api))
                    time.sleep(60)
                    erros_api = 0
                else:
                    time.sleep(3)
                continue

            erros_api = 0  # reset ao conseguir resposta

            issue = extrair_issue(d)
            if not issue:
                time.sleep(3)
                continue

            # Mesma rodada
            if issue == last_issue:
                time.sleep(SLEEP)
                continue

            # ── Nova rodada ───────────────────────────────────────
            last_issue = issue
            print("{} Nova rodada: {}".format(E_NEW, issue))

            # ── Pausa apos losses ─────────────────────────────────
            if skip_rounds > 0:
                skip_rounds -= 1
                send("{} PAUSA: pulando rodada {} ({} restante(s))".format(
                    E_PAUSA, issue[-8:], skip_rounds))
                time.sleep(SLEEP)
                continue

            # ── Atualiza historico ────────────────────────────────
            lista_new = get_hist_raw(HIST_N)
            if lista_new:
                cats = cats_from_hist(lista_new)

            # ── Decisao (entrada nova ou continua gale) ──────────
            if gale_nivel == 0:
                decisao, conf, razao = decidir(cats)
                gale_decisao = decisao
                gale_total   = 0.0
                gale_mid     = None
                entradas    += 1
            else:
                decisao = gale_decisao
                conf    = 0
                razao   = "{} GALE {}".format(E_GALE, gale_nivel)

            nc     = "SMALL" if decisao == "S" else "BIG"
            ec     = E_AZUL  if decisao == "S" else E_AMAR
            val_ap = round(VALOR_BASE * (GALE_MULT ** gale_nivel), 2)
            gale_total += val_ap
            wr = wins / (wins + losses) * 100 if (wins + losses) else 0

            # ── Mensagem de entrada/gale ──────────────────────────
            if gale_nivel == 0:
                gale_mid = send("\n".join([
                    "",
                    "{} ENTRADA #{} - {}".format(E_IN, entradas, ts()),
                    "{} Rodada: {}".format(E_PIN, issue[-12:]),
                    "{} {} | R${:.2f} | Conf: {:.0f}%".format(ec, nc, val_ap, conf),
                    "  {}".format(razao),
                    "{} W:{} L:{} WR:{:.0f}% | Saldo: R${:.2f}".format(
                        E_DIN, wins, losses, wr, saldo),
                ]))
            else:
                msg_g = "\n".join([
                    "",
                    "{} GALE {}/{} - {}".format(E_GALE, gale_nivel, MAX_GALES, ts()),
                    "{} Rodada: {}".format(E_PIN, issue[-12:]),
                    "{} {} | R${:.2f} (acum: R${:.2f})".format(ec, nc, val_ap, gale_total),
                    "{} W:{} L:{} WR:{:.0f}% | Saldo: R${:.2f}".format(
                        E_DIN, wins, losses, wr, saldo),
                ])
                if gale_mid:
                    edit(gale_mid, msg_g)
                else:
                    gale_mid = send(msg_g)

            # ── Aguarda resultado ─────────────────────────────────
            resultado = wait_result(issue, timeout=95)

            if resultado is None:
                msg_to = "{} Timeout rodada {} - sem resultado".format(E_WARN, issue[-8:])
                if gale_mid:
                    edit(gale_mid, msg_to)
                else:
                    send(msg_to)
                gale_nivel = 0; gale_decisao = None
                gale_total = 0.0; gale_mid = None
                time.sleep(SLEEP)
                continue

            # ── Verifica acerto ───────────────────────────────────
            cat_r   = "S" if int(resultado) <= 4 else "B"
            acertou = (cat_r == decisao)
            nr      = "SMALL" if cat_r == "S" else "BIG"

            if acertou:
                lucro_r  = val_ap * PAYOUT - gale_total
                saldo   += lucro_r
                lucro   += lucro_r
                wins    += 1; seq_w += 1; seq_l = 0
                mw       = max(mw, seq_w)
                wr       = wins / (wins + losses) * 100
                roi      = lucro / (VALOR_BASE * max(entradas, 1)) * 100

                msg_win = "\n".join([
                    "",
                    "{} GREEN! {} - {}".format(E_WIN, nr, ts()),
                    "Num: {} | Apost: R${:.2f} | Lucro: R${:.2f}".format(
                        resultado, gale_total, lucro_r),
                    "{} Saldo: R${:.2f} | W:{} L:{} WR:{:.0f}% ROI:{:.1f}%".format(
                        E_DIN, saldo, wins, losses, wr, roi),
                ])
                if gale_nivel > 0:
                    msg_win += "\n{} Recuperado no Gale {}!".format(E_FIRE, gale_nivel)
                if gale_mid:
                    edit(gale_mid, msg_win)
                else:
                    send(msg_win)

                gale_nivel = 0; gale_decisao = None
                gale_total = 0.0; gale_mid = None

            else:
                if gale_nivel < MAX_GALES:
                    gale_nivel += 1
                    msg_miss = "\n".join([
                        "",
                        "{} MISS - {} - {}".format(E_WARN, nr, ts()),
                        "Num: {} | Apostado ate agora: R${:.2f}".format(resultado, gale_total),
                        "{} Gale {}/{} na proxima rodada...".format(
                            E_GALE, gale_nivel, MAX_GALES),
                    ])
                    if gale_mid:
                        edit(gale_mid, msg_miss)
                    else:
                        gale_mid = send(msg_miss)
                    time.sleep(SLEEP)
                    continue

                else:
                    # RED completo - esgotou todos os gales
                    saldo  -= gale_total
                    lucro  -= gale_total
                    losses += 1; seq_l += 1; seq_w = 0
                    ml      = max(ml, seq_l)
                    wr      = wins / (wins + losses) * 100
                    roi     = lucro / (VALOR_BASE * max(entradas, 1)) * 100

                    msg_red = "\n".join([
                        "",
                        "{} RED! {} - {}".format(E_LOSE, nr, ts()),
                        "Num: {} | Total: R${:.2f} | Perda: R${:.2f}".format(
                            resultado, gale_total, gale_total),
                        "{} Saldo: R${:.2f} | W:{} L:{} WR:{:.0f}% ROI:{:.1f}%".format(
                            E_DIN, saldo, wins, losses, wr, roi),
                    ])

                    if seq_l >= PAUSA_APOS:
                        skip_rounds  = PAUSA_ROUNDS
                        msg_red += "\n{} {} losses! Pausando {} rodadas...".format(
                            E_SKULL, seq_l, PAUSA_ROUNDS)

                    if gale_mid:
                        edit(gale_mid, msg_red)
                    else:
                        send(msg_red)

                    gale_nivel = 0; gale_decisao = None
                    gale_total = 0.0; gale_mid = None

            # ── Relatorio periodico ───────────────────────────────
            if entradas > 0 and entradas % REPORT_N == 0:
                mins = int((datetime.now() - t0).total_seconds() // 60)
                wr   = wins / (wins + losses) * 100 if (wins + losses) else 0
                roi  = lucro / (VALOR_BASE * max(entradas, 1)) * 100
                send("\n".join([
                    "",
                    "{} RELATORIO #{} - {}".format(E_REL, entradas, ts()),
                    SEP,
                    "{} W:{} L:{} WR:{:.0f}%".format(E_WIN, wins, losses, wr),
                    "{} Saldo: R${:.2f} | ROI: {:.1f}%".format(E_DIN, saldo, roi),
                    "{} Seq W: {}x | Seq L: {}x | Tempo: {}min".format(
                        E_FIRE, mw, ml, mins),
                    SEP,
                ]))

            # ── Stop Win / Stop Loss ──────────────────────────────
            if saldo >= STOP_WIN:
                wr = wins / (wins + losses) * 100 if (wins + losses) else 0
                send("{} STOP WIN! Saldo: R${:.2f} | W:{} L:{} WR:{:.0f}%".format(
                    E_TROFE, saldo, wins, losses, wr))
                running = False
                break

            if saldo <= STOP_LOSS:
                wr = wins / (wins + losses) * 100 if (wins + losses) else 0
                send("{} STOP LOSS! Saldo: R${:.2f} | W:{} L:{} WR:{:.0f}%".format(
                    E_STOP, saldo, wins, losses, wr))
                running = False
                break

            time.sleep(SLEEP)

        except Exception as e:
            import traceback
            tb  = traceback.format_exc()[-400:]
            err = "{} ERRO: {}\n{}".format(E_ERR, str(e)[:120], tb)
            print(err)
            send(err[:500])
            time.sleep(5)

    # ── Mensagem final ───────────────────────────────────────────
    wr   = wins / (wins + losses) * 100 if (wins + losses) else 0
    roi  = lucro / (VALOR_BASE * max(entradas, 1)) * 100
    mins = int((datetime.now() - t0).total_seconds() // 60)
    send("\n".join([
        "",
        "{} Bot finalizado - {}".format(E_BOT, ts()),
        SEP,
        "Entradas: {}".format(entradas),
        "{} W:{} L:{} WR:{:.0f}%".format(E_WIN, wins, losses, wr),
        "{} Saldo final: R${:.2f} | ROI: {:.1f}%".format(E_DIN, saldo, roi),
        "Tempo total: {}min".format(mins),
        SEP,
    ]))

# ═══════════════════════════════════════════════════════════════
#  CONTROLE
# ═══════════════════════════════════════════════════════════════
def start():
    global running, bot_thread
    if running:
        print("Bot ja esta rodando.")
        return
    running    = True
    bot_thread = threading.Thread(target=bot, daemon=True)
    bot_thread.start()
    print("Bot iniciado.")

def stop():
    global running
    running = False
    print("Bot parado.")

if __name__ == "__main__":
    start()
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        stop()
        print("Encerrado pelo usuario.")

