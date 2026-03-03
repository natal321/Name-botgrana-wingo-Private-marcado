
    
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

               
