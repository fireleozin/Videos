import os, sys, threading, time
from pathlib import Path
# Numa sessão de nuvem do Claude Code, herdar as variáveis CLAUDE_* fez um 401 ficar 60 s parado; com o ambiente limpo
# (medido em ../limpo_401.py) saiu em 2,2 s. O `claude` de verdade também pode achar sozinho um login desta máquina:
# por isso os servidores falsos não gravam valor de login. Teste automático deve usar um `claude` FALSO (CORTES_CLAUDE).
LIMPO = {"PATH": "/opt/node22/bin:/usr/local/bin:/usr/bin:/bin", "HOME": "/home/user/wt/rascunho/ia/home", "LANG": "C.UTF-8",
         "CLAUDE_CONFIG_DIR": "/home/user/wt/rascunho/ia/cc-assin", "DISABLE_AUTOUPDATER": "1"}
os.environ.clear(); os.environ.update(LIMPO)
sys.path.insert(0, "/home/user/wt/rascunho/ia/prototipo")
import camada as C, proto as P
R = Path("/home/user/wt/rascunho/ia"); B = "http://127.0.0.1:18993/"; ETQ = ["risada", "choque"]
FR = {"F1": "fala galera beleza", "F2": "hoje deu trezentos reais", "F3": "o cara do posto não tinha troco"}
fp, t = {}, 0.0
for k, f in FR.items():
    fp[k] = [[t + i * .35, t + i * .35 + .3, w, .9] for i, w in enumerate(f.split())]; t += 6
PED = "coloca uma risada quando eu falar do cara do posto"
MSG, mapa, tempos = P.montar(PED, list(FR.items()), (), ETQ); E = P.esquema(ETQ)
def assin(cen, lim=60, canc=None): return C.assinatura("/opt/claude-code/bin/claude", P.SISTEMA, MSG, E, modelo="claude-haiku-5-5", esforco="low", max_tokens=2000, limite_s=lim, cancelar=canc, trabalho=R / "dados" / "claude_trabalho",
        env_extra={"ANTHROPIC_BASE_URL": B + cen, "NO_PROXY": "127.0.0.1", "HTTPS_PROXY": "http://127.0.0.1:18992"})
def chave(cen, lim=60, canc=None): return C.chave("chave-FALSA", P.SISTEMA, MSG, E, modelo="claude-haiku-5-5", esforco="low", max_tokens=2000, limite_s=lim, cancelar=canc, base_url=B + cen)
def local(cen, lim=60, canc=None): return C.openai_compat(B + cen + "/v1", "chave-falsa", P.SISTEMA, MSG, E, modelo="qwen", max_tokens=2000, limite_s=lim, cancelar=canc)
def tenta(nome, f, *a):
    t = time.time()
    try:
        r = f(*a); ok, conf, nao = P.validar(r.dados, PED, fp, set(), tempos, mapa, ETQ, 20.0)
        print(f"{nome:26s} ok em {time.time()-t:.2f} s | {r.via} {r.modelo} {r.entrada}/{r.saida} usd={r.usd} | aceitas={ok} confirmar={len(conf)} recusadas={len(nao)}")
    except C.ErroIA as e: print(f"{nome:26s} ErroIA({e.codigo}) em {time.time()-t:.2f} s")
def cancela(nome, f, dep=1.5):
    ev = threading.Event(); threading.Timer(dep, ev.set).start(); t = time.time()
    try: f("mudo", 60, ev); print(nome, "terminou?!")
    except C.ErroIA as e: print(f"{nome:26s} ErroIA({e.codigo}) {time.time()-t-dep:.2f} s depois do cancelar")
# o caminho da assinatura abre o `claude` de verdade: só com "python3 ponta.py assinatura"
for n, f in ((("assinatura", assin),) if "assinatura" in sys.argv[1:] else ()) + (("chave", chave), ("openai", local)):
    tenta(n + " ok", f, "ok"); tenta(n + " 401", f, "401"); tenta(n + " 429", f, "429"); tenta(n + " tempo limite 2 s", f, "mudo", 2.0); cancela(n + " cancelar", f)
tenta("chave recusa", chave, "recusa"); tenta("chave cortado", chave, "cortado"); tenta("chave invalido", chave, "invalido"); tenta("openai cortado", local, "cortado"); tenta("openai desvio (307)", local, "desvio")
print("derrubar:", getattr(C.chave, "ultimo", None)); time.sleep(1); print("threads vivas:", [x.name for x in threading.enumerate() if x is not threading.main_thread()])
