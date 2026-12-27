"""Etapas de um lote, executadas em segundo plano (processo separado: continua mesmo se fechar a janela).

  python -m cortes_app.pipeline analisar <lote>          baixa, transcreve, escolhe e critica as sugestões
  python -m cortes_app.pipeline renderizar <lote> [ids]  renderiza o que foi aprovado (ou só os ids), gera a agenda
  python -m cortes_app.pipeline previa <lote> <id>       refaz a prévia de um corte

Modos de lote: "cortes" (vários vídeos curtos verticais) e "edicao" (um vídeo longo editado).
"""
import contextlib
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

from . import config, gopro, midia, pausas, referencias, selecionar, transcrever

EXT_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".3gp"}
EXT_AUDIO_DRIVE = {".m4a", ".mp3", ".wav", ".opus", ".ogg", ".aac", ".flac",   # áudio baixado do Drive (narração)
                   ".3ga", ".amr", ".awb"}           # 1.6.3: gravadores do Android (o .3gp já está em EXT_VIDEO)
# 2 (1.4.0): cortes com ocultar, abrir_com/abrir_com_ligado, selos/selos_ligado, podas/trechos_antes_da_poda,
# sugerido_por, sugestao_original e o plano com "sugestoes". Plano sem "versao" (= 1) abre igual, sem esses campos.
PLANO_VERSAO = 2
MSG_ESPERA_LEVE = "Na fila (modo PC leve): começa quando a outra tarefa terminar"
ETAPAS_ATIVAS = {"na_fila", "baixando", "transcrevendo", "escolhendo", "criticando", "previas", "renderizando"}


def chave_natural(texto) -> list:
    """Chave de ordenação "natural": números comparados como números (GH010580 antes de GH010581, "vídeo 2"
    antes de "vídeo 10") e letras sem diferença de maiúsculas/minúsculas."""
    partes = re.split(r"(\d+)", str(texto).casefold())
    return [int(x) if i % 2 else x for i, x in enumerate(partes)]


def ordem_natural(caminhos) -> list:
    return sorted((str(c) for c in caminhos), key=chave_natural)


# ---------- estado do lote ----------
def pasta(lote: str) -> Path:
    return config.LOTES / lote


def ler(lote: str, nome: str, padrao=None):
    p = pasta(lote) / nome
    for _ in range(5):
        if not p.exists():
            return padrao
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, PermissionError):
            time.sleep(0.05)   # outro processo gravando naquele instante
    return padrao


def gravar(lote: str, nome: str, dados) -> None:
    config.gravar_atomico(pasta(lote) / nome, json.dumps(dados, ensure_ascii=False, indent=2))


def _criado(pid) -> float | None:
    try:
        import psutil
        return psutil.Process(int(pid)).create_time()
    except Exception:
        return None


def gravar_lote(lote: str, dados: dict) -> None:
    """Grava o lote.json preservando o que a usuária mudou pela interface enquanto o processo rodava."""
    with config.trava(pasta(lote) / "lote.json"):
        no_disco = ler(lote, "lote.json", {}) or {}
        # 1.6.3: modo_seguro é do render (_marcar_modo_seguro). 1.7.2: "canal" também é do disco: se o canal foi
        # apagado com o lote rodando, os lotes dele foram passados para outro canal e o processo não pode desfazer
        # isso com a cópia antiga que tinha na memória (só canais_api.apagar muda o canal de um lote)
        for k in ("nome", "postar_em", "modo_seguro", "canal"):
            if k in no_disco:
                dados[k] = no_disco[k]
        gravar(lote, "lote.json", dados)


def trocar_canal_do_lote(lote: str, canal: str) -> None:
    """Muda o canal do lote (só ao apagar um canal). gravar_lote preserva o canal do disco, por isso é à parte."""
    with config.trava(pasta(lote) / "lote.json"):
        dados = ler(lote, "lote.json", {}) or {}
        dados["canal"] = canal
        gravar(lote, "lote.json", dados)


ROTULO_ETAPA = {"baixando": "Baixando os vídeos", "transcrevendo": "Ouvindo os vídeos",
                "escolhendo": "Escolhendo os momentos", "criticando": "Revisor conferindo",
                "previas": "Gerando as prévias", "revisao": "Pronto para você revisar",
                "renderizando": "Gerando os vídeos finais", "pronto": "Vídeos prontos", "erro": "Parou com erro"}


def evento(tipo: str, titulo: str, texto: str = "", lote: str = "", nivel: str = "info") -> None:
    """Uma linha no histórico de novidades (o sininho do app). Nunca derruba o trabalho."""
    try:
        arq = config.DADOS / "eventos.jsonl"
        linha = json.dumps({"quando": time.time(), "tipo": tipo, "titulo": titulo, "texto": texto, "lote": lote,
                            "nivel": nivel}, ensure_ascii=False)
        with open(arq, "a", encoding="utf-8") as f:
            f.write(linha + "\n")
        if arq.stat().st_size > 400_000:          # guarda só as ~500 últimas
            linhas = arq.read_text(encoding="utf-8").splitlines()[-500:]
            config.gravar_atomico(arq, "\n".join(linhas) + "\n")
    except Exception:
        pass


def eventos(depois: float = 0, limite: int = 60) -> list:
    try:
        linhas = (config.DADOS / "eventos.jsonl").read_text(encoding="utf-8").splitlines()[-400:]
    except OSError:
        return []
    out = []
    for l in reversed(linhas):
        try:
            e = json.loads(l)
        except ValueError:
            continue
        if e.get("quando", 0) > depois:
            out.append(e)
        if len(out) >= limite:
            break
    return out


def status(lote: str, etapa: str, progresso: float, mensagem: str, erro: str = "", pid: int | None = None) -> None:
    try:
        antes = ler(lote, "status.json", {}) or {}
        if antes.get("etapa") != etapa and etapa in ROTULO_ETAPA:
            nome = (ler(lote, "lote.json", {}) or {}).get("nome") or lote
            evento("etapa", ROTULO_ETAPA[etapa], (erro or mensagem)[:200] if etapa == "erro" else nome, lote,
                   "erro" if etapa == "erro" else "ok" if etapa in ("revisao", "pronto") else "info")
        grupo = "renderizando" if etapa == "renderizando" else "analise"
        mesmo = antes.get("grupo") == grupo and antes.get("pid") in (os.getpid(), pid)
        inicio = antes.get("inicio") if mesmo and antes.get("inicio") else time.time()
        if antes.get("etapa") != etapa:          # G7: tempo de cada etapa neste PC (previsão aprendida)
            from . import previsao
            previsao.registrar_troca(lote, antes, etapa)
        desde = antes.get("desde") if antes.get("etapa") == etapa and antes.get("desde") else time.time()
        novo = {"etapa": etapa, "progresso": round(progresso, 3), "mensagem": mensagem,
                "erro": erro, "atualizado": time.time(), "pid": pid or os.getpid(),
                "pid_criado": _criado(pid or os.getpid()), "grupo": grupo, "inicio": inicio,
                "desde": desde}
        # 1.6.3: o que ESTA geração pediu (ids, "+curta") continua no status enquanto o MESMO processo grava
        # (a conferência de interrupção usa); status gravado por outro processo (outra geração, o servidor) sai sem
        if antes.get("pid") in (None, pid or os.getpid()):
            if isinstance(antes.get("render_pedido"), dict):
                novo["render_pedido"] = antes["render_pedido"]
        gravar(lote, "status.json", novo)
    except OSError:
        pass   # status é só informativo: nunca derruba o trabalho


def processo_vivo(pid, criado=None) -> bool:
    """O processo ainda existe? Confere também a hora de criação (o Windows reaproveita números de processo).

    1.6.3: sem permissão para ler o processo (psutil.AccessDenied: processo de outro usuário/elevado) ele EXISTE,
    então conta como vivo (não marca como "parou no meio" um render que está rodando). NoSuchProcess = morreu.
    Qualquer outro erro (psutil ausente, pid inválido) = False, como antes: quem chama só conclui "parou" depois
    de 20 a 60 s sem atualização do status, então um falso "morto" nunca interrompe um render que avança."""
    try:
        import psutil
    except ImportError:
        return False
    try:
        if not pid or not psutil.pid_exists(int(pid)):
            return False
        proc = psutil.Process(int(pid))
        if proc.status() == psutil.STATUS_ZOMBIE:
            return False
        if criado is None:
            return True
        try:
            return abs(proc.create_time() - float(criado)) < 2
        except psutil.AccessDenied:
            return True       # existe; sem permissão para conferir a hora de criação
    except psutil.NoSuchProcess:     # (ZombieProcess herda dela: zumbi também conta como morto)
        return False
    except psutil.AccessDenied:
        return True
    except Exception:  # noqa: BLE001
        return False


def status_real(lote: str) -> dict:
    """Status do lote, corrigindo o caso em que o processo morreu (PC desligou, erro grave) sem avisar."""
    st = ler(lote, "status.json", {}) or {}
    if st.get("etapa") in ETAPAS_ATIVAS:
        folga = 60 if st.get("etapa") == "na_fila" else 20
        if not processo_vivo(st.get("pid"), st.get("pid_criado")) and time.time() - float(st.get("atualizado", 0)) > folga:
            if st.get("etapa") == "renderizando":
                st = _render_interrompido(lote, st)
            else:
                st = dict(st, etapa="erro", erro="O processamento parou no meio (o PC desligou ou o programa foi "
                                                 "fechado). Clique em tentar de novo.")
    # tempo que falta (estimado pelo ritmo até agora)
    st["eta_s"] = None
    p, ini = float(st.get("progresso") or 0), st.get("inicio")
    if st.get("etapa") in ETAPAS_ATIVAS and ini and 0.05 < p < 1:
        st["eta_s"] = int((time.time() - float(ini)) * (1 - p) / p)
    if st.get("etapa") in ETAPAS_ATIVAS and st.get("etapa") != "na_fila":   # G7: aprendido com as últimas execuções
        from . import previsao
        st["eta_s"] = previsao.eta(lote, st, st["eta_s"])
    return st


def _gravar_pedido_render(lote: str, ids: list, curta: bool, seguro: bool) -> None:
    """1.6.3: guarda no status.json o que ESTA geração pediu (ids dos itens, "+curta", "+seguro"). Se o PC desligar
    no meio, _render_interrompido marca só esses (e não outros aprovados que a pessoa nem mandou gerar agora)."""
    try:
        st = ler(lote, "status.json", {}) or {}
        st["render_pedido"] = {"ids": [str(x) for x in ids], "curta": bool(curta), "seguro": bool(seguro)}
        gravar(lote, "status.json", st)
    except OSError:
        pass   # é só para a conferência de interrupção: sem ele, vale o comportamento antigo (todos os aprovados)


def _render_interrompido(lote: str, st: dict) -> dict:
    """1.6.3: a geração dos vídeos parou no meio (PC desligou, app fechado, falta de energia). Grava de vez (para a
    barra não ficar parada para sempre): o lote vira erro com "X de N prontos" e cada item pedido NESTA geração que
    ficou sem vídeo ganha erro_render, para a tela oferecer "Tentar de novo" só nos que faltaram (os prontos ficam).
    Os itens pedidos vêm de status.render_pedido; status antigo (sem ele) = todos os aprovados, como antes.
    "+curta" interrompido: o que faltou é a versão curta (erro_curta), a longa continua pronta."""
    msg = "O processamento parou no meio (o PC desligou ou o app fechou no meio da geração)."
    pedido = st.get("render_pedido") if isinstance(st.get("render_pedido"), dict) else {}
    ids_pedidos = [str(x) for x in pedido.get("ids") or [] if x]
    so_curta = bool(pedido.get("curta"))
    try:
        with config.trava(pasta(lote) / "plano.json"):
            plano = ler(lote, "plano.json") or {}
            edicao = plano.get("modo") == "edicao"
            itens = [plano.get("edicao") or {}] if edicao else [c for c in plano.get("cortes") or [] if c.get("aprovado")]
            itens = [c for c in itens if c]
            if ids_pedidos:
                itens = [c for c in itens if str(c.get("id")) in ids_pedidos]
            chave_arq, chave_erro = ("arquivo_curto", "erro_curta") if so_curta else ("arquivo", "erro_render")
            inicio = float(st.get("inicio") or 0)

            def existe(c):
                return bool(c.get(chave_arq)) and Path(c[chave_arq]).is_file()

            def desta_geracao(c):
                # 1.6.3: o vídeo de antes continua no plano até o novo dar certo: só conta como pronto o arquivo
                # gravado DEPOIS do começo desta geração (status sem "inicio" = qualquer arquivo, como antes)
                try:
                    return existe(c) and (not inicio or Path(c[chave_arq]).stat().st_mtime >= inicio - 2)
                except OSError:
                    return False
            prontos = [c for c in itens if desta_geracao(c)]
            mudou = False
            for c in itens:
                if c in prontos or c.get(chave_erro):
                    continue
                c[chave_erro] = ("O PC desligou ou o app fechou no meio da geração da versão curta. "
                                 "Tente de novo." if so_curta else
                                 "O PC desligou ou o app fechou no meio da geração deste vídeo. "
                                 "Tente de novo só este.")
                if so_curta:
                    if not existe(c):
                        for k in CHAVES_CURTA:
                            c.pop(k, None)
                elif existe(c):                  # o vídeo de antes continua pronto (só a nova tentativa parou)
                    c["erro_render_mantido"] = True
                    c["erro_render_em"] = time.time()
                else:
                    for k in ("arquivo", "duracao_final", "qualidade_final", "descricao_final"):
                        c.pop(k, None)
                mudou = True
            if mudou:
                gravar(lote, "plano.json", plano)
        # 1.6.3: temporário da geração que parou. Nunca apaga um .gerando que virou o arquivo do item (último recurso
        # quando o vídeo antigo estava preso no player)
        em_uso = {str(Path(str(c.get(k))).resolve()) for c in ([plano.get("edicao") or {}] + list(plano.get("cortes") or []))
                  for k in ("arquivo", "arquivo_curto") if c.get(k)}
        for t in (pasta(lote) / "prontos").glob("*.gerando*"):
            if str(t.resolve()) in em_uso or str(t.with_suffix(".mp4").resolve()) in em_uso:
                continue
            try:
                t.unlink()
            except OSError:
                pass
        if itens and so_curta:
            msg = ("O processamento parou no meio (o PC desligou ou o app fechou no meio da versão curta). "
                   "O vídeo longo continua pronto; gere a versão curta de novo.")
        elif itens:
            msg = (f"O processamento parou no meio (o PC desligou ou o app fechou no meio: {len(prontos)} de "
                   f"{len(itens)} {'vídeo pronto' if len(itens) == 1 else 'vídeos prontos'}). "
                   + ("Os prontos ficaram salvos; gere de novo só o que faltou." if prontos else
                      "Gere de novo para continuar."))
        log(lote, f"Geração interrompida (processo {st.get('pid')} não existe mais): {len(prontos) if itens else 0} "
                  f"de {len(itens)} prontos" + (" (versão curta)" if so_curta else ""))
        status(lote, "erro", float(st.get("progresso") or 0), st.get("mensagem") or "", erro=msg)
        novo = ler(lote, "status.json", {}) or {}
        if novo.get("etapa") == "erro":
            return novo
    except Exception:  # noqa: BLE001  (é só a conferência ao abrir: no pior caso, mostra o erro sem gravar)
        pass
    return dict(st, etapa="erro", erro=msg)


def originais_sumiram(dados: dict) -> bool:
    """Algum vídeo original do lote não existe mais? Quem decide é o disco (1.7.4): até a 1.7.3 a limpeza e o "apagar as
    cópias" marcavam `originais_apagados` também quando só a prévia tinha sido apagada. A marca só vale no lote que
    não chegou a listar os vídeos."""
    caminhos = [v.get("caminho") for v in dados.get("videos") or [] if isinstance(v, dict) and v.get("caminho")]
    if caminhos:
        return any(not Path(c).exists() for c in caminhos)
    return bool(dados.get("originais_apagados"))


def log(lote: str, msg: str) -> None:
    try:
        with open(pasta(lote) / "log.txt", "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%H:%M:%S}] {msg}\n")
    except OSError:
        pass


def cfg_do_lote(dados: dict) -> dict:
    """Configuração geral + opções escolhidas na criação do lote."""
    cfg = config.carregar()
    op = dados.get("opcoes") or {}
    if op.get("whisper"):
        cfg["whisper_modelo"] = op["whisper"]
    if dados.get("whisper_modelo"):          # o modelo usado na análise vale também na renderização
        cfg["whisper_modelo"] = dados["whisper_modelo"]
    if op.get("acesso_claude"):
        cfg["acesso_claude"] = op["acesso_claude"]
    if op.get("avaliador") == "heuristica":
        cfg["acesso_claude"] = "offline"
    from . import canais
    # hotwords, tema, "jeito de falar", regras do lote e identidade são do canal do lote (lote antigo sem o campo:
    # o canal dono dos lotes antigos, canais.canal_legado)
    cfg["canal"] = canais.canal_do_lote(dados, cfg)
    canais.aplicar(cfg, cfg["canal"])      # 1.7.2: regras do lote (5 cortes, 2 longos, horários) e identidade
    from . import canal_opcoes             # 1.4.1: bipe no palavrão, placas e atraso da narração são do canal
    canal_opcoes.aplicar(cfg, cfg["canal"])
    if op.get("quantidade"):
        cfg["cortes_por_lote"] = int(op["quantidade"])
    try:                                   # 1.8.2: "Duração de cada corte" do Estúdio (a tela mandava e ninguém lia)
        alvo = float(op.get("duracao_alvo_s") or 0)
    except (TypeError, ValueError):
        alvo = 0.0
    if 10 <= alvo <= 180:
        cfg["duracao_alvo"] = alvo
        if alvo < 66:                      # a pessoa pediu curto: o lote não cobra cortes de mais de 1 min
            cfg["cortes_longos"] = 0
    from . import pedido                   # 1.4.1: "O que você quer neste vídeo?" (só vale com o Claude)
    cfg["pedido"] = pedido.do_lote(op.get("pedido"), canais.eh_motorista(cfg, cfg["canal"]))
    for k in ("desfocar_placas", "bipe_palavrao"):     # a escolha feita no lote (Estúdio) vale mais que a do canal
        if isinstance(op.get(k), bool):
            cfg[k] = op[k]
    # editor 1.6: recorte de cada vista da GoPro (estrada/interior), escolhido uma vez por lote
    cfg["vistas_gopro"] = dados.get("vistas_gopro") if isinstance(dados.get("vistas_gopro"), dict) else {}
    # cenas encenadas (novelinhas com conhecidos): nome dito não é bipado; dado pessoal (endereço etc.) continua
    cfg["cenas_encenadas"] = bool(op.get("cenas_encenadas"))
    # a transcrição que ESTE lote usou (nunca troca, nem se a lista de hotwords do canal mudar depois)
    cfg["transcricao_chaves"] = {v["caminho"]: v["transcricao_chave"] for v in dados.get("videos") or []
                                 if v.get("caminho") and v.get("transcricao_chave")}
    # lote que já foi analisado (tem "videos"): a transcrição antiga dele vale sempre (nada de gíria por cima)
    cfg["_lote_existente"] = bool(dados.get("videos"))
    if "desfocar" in op:
        cfg["desfocar_padrao"] = bool(op["desfocar"])
    # "jeito de falar" do canal (ex.: mesmo = memo) entra nas trocas de palavras das legendas
    trocas = {}
    for linha in str((cfg.get("jeito_de_falar") or {}).get(cfg["canal"], "")).splitlines():
        de, sep, para = linha.partition("=")
        if sep and de.strip() and para.strip() and " " not in de.strip():
            trocas[de.strip().lower()] = para.strip()
    if trocas:
        cfg["censura"] = {**trocas, **(cfg.get("censura") or {})}
    cfg["canal_atual"] = cfg["canal"]      # selo da série, estilo por canal
    cfg["modo_lote"] = dados.get("modo") or "cortes"     # 1.7.3: o desafio pode valer só para cortes ou só edição
    # selo da série: dia da GRAVAÇÃO do lote e o texto congelado no 1º render (ver serie_do_lote)
    data = dados.get("dia") or dados.get("data_gravacao")
    if isinstance(data, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
        cfg["data_gravacao"] = data
    sel_lote = dados.get("selo_serie")
    if isinstance(sel_lote, dict) and isinstance(sel_lote.get("texto"), str):
        cfg["selo_serie_lote"] = sel_lote["texto"]
    return cfg


def _canal_padrao() -> str:
    from . import canais
    return canais.canal_padrao(config.carregar())


def criar_lote(links: list, arquivos: list, nome: str = "", modo: str = "cortes",
               formato: str = "horizontal", refs: list | None = None, opcoes: dict | None = None,
               canal: str = "") -> str:
    """arquivos: caminhos no PC (usados no lugar, sem copiar)."""
    config.garantir_pastas()
    base = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    sufixo = "".join(ch if ch.isalnum() else "_" for ch in (nome or "").strip().lower())[:40].strip("_")
    lote = base + (f"_{sufixo}" if sufixo else "")
    (pasta(lote) / "entrada").mkdir(parents=True, exist_ok=True)
    usados = []
    for a in arquivos:
        p = Path(a)
        if p.is_dir():
            usados += ordem_natural(x for x in p.rglob("*") if x.suffix.lower() in EXT_VIDEO and ".parcial" not in x.name and not _de_passagem(x))
        elif p.exists():   # arquivos escolhidos um a um entram na ordem dada (a do Estúdio)
            usados.append(str(p))
    if not (nome or "").strip():   # nome amigável: "Sáb 13/12 · 4 vídeos"
        dias = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        agora = datetime.now()
        n = len(usados) + len([l for l in links if l.strip()])
        nome = f"{dias[agora.weekday()]} {agora:%d/%m} · {'Corte' if modo == 'cortes' else 'Edição'}"
        nome += f" · {n} vídeo{'s' if n != 1 else ''}" if n else ""
    agora = datetime.now()
    postar_em = (agora + __import__("datetime").timedelta(days=1 if agora.hour >= 18 else 0)).strftime("%Y-%m-%d")
    gravar(lote, "lote.json", {"id": lote, "nome": (nome or "").strip(), "criado": time.time(), "modo": modo,
                               "postar_em": postar_em, "canal": canal or _canal_padrao(),
                               "formato": formato, "referencias": refs or [], "opcoes": opcoes or {},
                               "links": [l.strip() for l in links if l.strip()], "links_baixados": {},
                               "arquivos": usados, "videos": []})
    status(lote, "na_fila", 0, "Aguardando início")
    return lote


def iniciar_em_segundo_plano(etapa: str, lote: str, *extra: str, noite: bool = False) -> int:
    """Dispara a etapa num processo separado (continua mesmo se fechar o navegador). Devolve o pid."""
    from . import leve                      # 1.6.1 (L3): modo PC leve = prioridade baixa (os FFmpeg herdam)
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
             | leve.flags_criacao()) if os.name == "nt" else 0
    env = leve.env_filho(dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"))
    env.pop(leve.ENV_NOITE, None)
    if noite:                                # fila da noite: PC leve sem limite de núcleos (ninguém usando o PC)
        env[leve.ENV_NOITE] = "1"
    # a saída bruta do processo vai para um arquivo próprio (o log.txt é escrito só pelo log())
    with open(pasta(lote) / "processo.txt", "a", encoding="utf-8") as saida:
        proc = subprocess.Popen([sys.executable, "-m", "cortes_app.pipeline", etapa, lote, *extra],
                                cwd=str(config.BASE), stdout=saida, stderr=subprocess.STDOUT, creationflags=flags,
                                env=env, start_new_session=(os.name != "nt"))
    return proc.pid


# ---------- download ----------
class DownloadCancelado(RuntimeError):
    pass


def _tam_legivel(b: float) -> str:
    for un in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024 or un == "TB":
            return f"{b:.1f} {un}".replace(".", ",") if un in ("GB", "TB") else f"{b:.0f} {un}"
        b /= 1024
    return ""


def _baixar_pasta_drive(link: str, destino: Path, progresso=None, cancelar=None, conexoes: int = 3) -> list:
    """Baixa uma pasta pública do Google Drive com progresso real (bytes baixados / total), várias conexões ao
    mesmo tempo (o Drive limita cada conexão; 3 em paralelo costuma render bem mais), retomada de onde parou e
    sem baixar os arquivos auxiliares da GoPro (.LRV/.THM). Devolve os caminhos dos vídeos."""
    import concurrent.futures as cf
    import threading
    import gdown
    import requests

    try:
        itens = gdown.download_folder(url=link, output=str(destino), quiet=True, skip_download=True)
    except Exception as e:
        raise RuntimeError("Não consegui abrir a pasta do Drive. Confira se ela está como \"Qualquer pessoa com o "
                           f"link\" (botão Compartilhar). Detalhe: {str(e)[:200]}") from e
    # 1.4.1: áudio também (narração gravada à parte vem junto do vídeo na mesma pasta)
    itens = [i for i in itens if Path(i.path).suffix.lower() in EXT_VIDEO | EXT_AUDIO_DRIVE]
    if not itens:
        raise RuntimeError("A pasta do Drive não tem vídeos nem áudios (ou não está pública).")
    URL = "https://drive.usercontent.google.com/download"
    sess = requests.Session()
    sess.headers["User-Agent"] = "Mozilla/5.0"

    def _abrir(fid: str, inicio: int = 0):
        h = {"Range": f"bytes={inicio}-"} if inicio else {}
        r = sess.get(URL, params={"id": fid, "export": "download", "confirm": "t"}, headers=h, stream=True,
                     timeout=(20, 90))
        if r.status_code in (403, 429) or "text/html" in (r.headers.get("Content-Type") or ""):
            r.close()
            raise RuntimeError("O Google bloqueou o download por excesso de acessos a esse arquivo (cota do Drive). "
                               "Espere algumas horas e tente de novo, ou baixe pelo navegador salvando no D:.")
        r.raise_for_status()
        return r

    # 1) tamanho de cada arquivo (para mostrar "X GB de Y GB" desde o começo)
    tamanhos: dict = {}

    def _tamanho(it):
        r = _abrir(it.id)
        tamanhos[it.id] = int(r.headers.get("Content-Length") or 0)
        r.close()
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(_tamanho, itens))
    total = sum(tamanhos.values())
    ja_baixado = 0
    for it in itens:          # o que já está no disco (retomada) não precisa de espaço de novo
        for cand in (Path(it.local_path), Path(it.local_path + ".parcial")):
            if cand.exists():
                ja_baixado += min(cand.stat().st_size, tamanhos.get(it.id) or 0)
    livre = shutil.disk_usage(destino).free
    if total and livre < (total - ja_baixado) + 2 * 1024 ** 3:
        raise RuntimeError(f"Falta espaço no disco: a pasta tem {_tam_legivel(total)} e o disco tem "
                           f"{_tam_legivel(livre)} livres (é bom sobrar uns 2 GB). Libere espaço ou escolha outra pasta.")

    trava = threading.Lock()
    baixado = {it.id: 0 for it in itens}
    prontos = set()
    inicio_t = time.time()
    amostras = [(inicio_t, 0)]

    def _avisar():
        if not progresso:
            return
        agora = time.time()
        soma = sum(baixado.values())
        amostras.append((agora, soma))
        while len(amostras) > 2 and agora - amostras[0][0] > 15:      # velocidade dos últimos ~15 s
            amostras.pop(0)
        dt = agora - amostras[0][0]
        vel = (soma - amostras[0][1]) / dt if dt > 0.5 else 0
        eta = (total - soma) / vel if vel > 0 and total else None
        linha = (f"at {_tam_legivel(vel)}/s" if vel else "") + \
                (f" ETA {int(eta // 3600):d}:{int(eta % 3600 // 60):02d}:{int(eta % 60):02d}" if eta else "")
        progresso(soma / total if total else 0, linha,
                  {"bytes_baixados": soma, "bytes_total": total, "arquivos_prontos": len(prontos),
                   "arquivos_total": len(itens)})

    def _baixar(it):
        final = Path(it.local_path)
        final.parent.mkdir(parents=True, exist_ok=True)
        esperado = tamanhos.get(it.id) or 0
        if final.exists() and esperado and final.stat().st_size == esperado:   # já baixado antes
            with trava:
                baixado[it.id] = esperado
                prontos.add(it.id)
            return str(final)
        parcial = final.with_name(final.name + ".parcial")
        for tentativa in range(5):
            if cancelar and cancelar():
                raise DownloadCancelado("Download cancelado.")
            ja = parcial.stat().st_size if parcial.exists() else 0
            if esperado and ja == esperado:              # já veio inteiro: só falta trocar o nome
                try:
                    os.replace(parcial, final)
                    with trava:
                        baixado[it.id] = esperado
                        prontos.add(it.id)
                    return str(final)
                except OSError:
                    time.sleep(3)
                    continue
            try:
                r = _abrir(it.id, ja)
                if ja and r.status_code != 206:      # servidor ignorou a retomada: recomeça o arquivo
                    ja = 0
                with r, open(parcial, "ab" if ja else "wb") as f:
                    with trava:
                        baixado[it.id] = ja
                    ultimo = 0.0
                    for bloco in r.iter_content(1024 * 1024):
                        if cancelar and cancelar():
                            raise DownloadCancelado("Download cancelado.")
                        f.write(bloco)
                        with trava:
                            baixado[it.id] += len(bloco)
                            if time.time() - ultimo > 1:
                                ultimo = time.time()
                                _avisar()
                if esperado and parcial.stat().st_size < esperado:
                    raise OSError("conexão caiu no meio do arquivo")
                os.replace(parcial, final)
                with trava:
                    prontos.add(it.id)
                    _avisar()
                return str(final)
            except DownloadCancelado:
                raise
            except Exception:
                if tentativa == 4:
                    raise
                time.sleep(3 * (tentativa + 1))
        return str(final)

    with cf.ThreadPoolExecutor(max(1, conexoes)) as ex:
        futuros = [ex.submit(_baixar, it) for it in itens]
        caminhos = []
        try:
            for fu in futuros:
                caminhos.append(fu.result())
        except BaseException:
            for fu in futuros:
                fu.cancel()
            raise
    return ordem_natural(caminhos)


def _sem_disfarcados(arquivos) -> list:
    """1.7.9: programa, script ou compactado com nome de vídeo ou áudio é apagado antes de chegar à pessoa (os primeiros bytes contam a
    verdade). O antivírus do Windows continua olhando tudo que é gravado; isto é uma barreira a mais, do próprio app."""
    from . import seguranca_midia
    bons, ruins = [], []
    for a in arquivos:
        try:
            with open(a, "rb") as f:
                tipo = seguranca_midia.tipo_pela_assinatura(f.read(64))
        except OSError:
            tipo = None
        (ruins if tipo in seguranca_midia._NOME_PERIGOSO else bons).append(a)
    for a in ruins:
        Path(a).unlink(missing_ok=True)
        evento("download", "Arquivo perigoso recusado", f"{Path(a).name}: não é vídeo nem áudio, é um programa disfarçado. O app apagou.", nivel="erro")
    if ruins and not bons:
        raise RuntimeError("Este arquivo não é vídeo nem áudio: é um programa disfarçado, que pode ter vírus. O app apagou e nada foi aberto.")
    return bons


def _de_passagem(p: Path) -> bool:
    """Dentro da pasta de passagem de um MP3 que está baixando agora na mesma pasta: não é arquivo pronto."""
    return any(x.startswith(".parcial_") for x in p.parts)


def baixar_link(link: str, destino: Path, qualidade: str = "1080p", progresso=None, cancelar=None) -> list:
    """Baixa um link (Google Drive ou qualquer site que o yt-dlp aceite). Devolve os caminhos dos vídeos.
    qualidade "mp3", "m4a" ou "wav" (1.7.9): só o som (não vale para o Drive, que entrega o arquivo como está lá)."""
    link = link.strip()
    destino.mkdir(parents=True, exist_ok=True)
    if qualidade in TIPOS_AUDIO and ("drive.google.com" in link or "docs.google.com" in link):
        raise RuntimeError("Do Google Drive o arquivo vem como está lá. Escolha “Vídeo (MP4)”.")
    if ("drive.google.com" in link or "docs.google.com" in link) and "/folders/" in link:
        return _sem_disfarcados(_baixar_pasta_drive(link, destino, progresso, cancelar))
    from . import drive          # 1.4.1: arquivo único do Drive (vídeo ou áudio), com as checagens de segurança
    if drive.id_do_link(link):
        return [str(drive.baixar_arquivo(link, destino, progresso, cancelar))]
    antes = set(destino.rglob("*"))
    if "drive.google.com" in link or "docs.google.com" in link:
        import inspect
        import gdown

        def _chamar(func, **kw):
            # o gdown muda os parâmetros entre versões (o remaining_ok sumiu na 6.x): passa só os que existem
            aceitos = inspect.signature(func).parameters
            return func(**{k: v for k, v in kw.items() if k in aceitos})
        _chamar(gdown.download, url=link, output=str(destino) + os.sep, fuzzy=True, quiet=True, resume=True,
                retries=3)
    else:
        return _baixar_do_site(link, destino, qualidade, progresso)
    novos = [p for p in set(destino.rglob("*")) - antes
             if p.suffix.lower() in EXT_VIDEO and ".part" not in p.name and not _de_passagem(p)]
    if not novos:
        raise RuntimeError(f"Nenhum vídeo novo veio de {link}. O link é público (qualquer pessoa com o link)? "
                           "Se os vídeos já estavam nessa pasta, use a pasta direto no Estúdio.")
    return ordem_natural(novos)


_PEDE_LOGIN = ("sign in to confirm", "not a bot", "login required", "log in", "cookies", "private video",
               "requested content is not available", "rate-limit", "this video is age-restricted", "login page", "registered users",
               "empty media response")


def env_navegador() -> dict:
    """Ambiente com as pastas originais do Windows (para ler o login do navegador). O app troca APPDATA/
    LOCALAPPDATA/USERPROFILE para o D:, mas o perfil do navegador continua no lugar de sempre."""
    env = dict(os.environ)
    for var, orig in (("USERPROFILE", "CORTES_PERFIL_ORIGINAL"), ("APPDATA", "CORTES_APPDATA_ORIGINAL"),
                      ("LOCALAPPDATA", "CORTES_LOCALAPPDATA_ORIGINAL")):
        if os.environ.get(orig):
            env[var] = os.environ[orig]
    return env


def _rodar_ytdlp(args: list, progresso=None, timeout: float | None = None, cancelar=None) -> tuple:
    from . import contas_sites
    with contas_sites.com_conta(args) as prontos:       # 1.8.3: "conta:youtube" vira um arquivo que só existe enquanto roda
        codigo, linhas = _rodar_ytdlp_pronto(prontos, progresso, timeout, cancelar)
    contas_sites.anotar_uso(args, codigo, "\n".join(linhas))
    return codigo, linhas


def _rodar_ytdlp_pronto(args: list, progresso=None, timeout: float | None = None, cancelar=None) -> tuple:
    """yt-dlp com progresso pela saída. timeout (s) e cancelar() (função que devolve True para parar) encerram o
    yt-dlp e os filhos dele (ffmpeg); aí a última linha diz "ERROR: tempo esgotado" ou "ERROR: cancelado"."""
    import threading
    from .links_seguros import conferir_args
    try:
        args = conferir_args(args)        # "--" antes dos links: um link nunca vira opção do yt-dlp
    except ValueError as e:
        return 1, [f"ERROR: {e}"]
    usa_navegador = "--cookies-from-browser" in args
    proc = subprocess.Popen([sys.executable, "-m", "yt_dlp"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            env=env_navegador() if usa_navegador else None, start_new_session=(os.name != "nt"))
    motivo: list = []
    fim = threading.Event()
    if timeout or cancelar:
        def vigiar():
            t0 = time.monotonic()
            while not fim.wait(0.5):
                if cancelar and cancelar():
                    motivo.append("cancelado")
                elif timeout and time.monotonic() - t0 > timeout:
                    motivo.append("tempo esgotado")
                else:
                    continue
                from .memes import _matar_arvore
                _matar_arvore(proc)
                return
        threading.Thread(target=vigiar, daemon=True).start()
    ultimas = []
    for linha in proc.stdout:
        txt = linha.decode("utf-8", "replace").strip()
        ultimas = (ultimas + [txt])[-30:]
        if progresso and "[download]" in txt and "%" in txt:
            try:
                progresso(float(txt.split("%")[0].split()[-1]) / 100, txt)
            except (ValueError, IndexError):
                pass
    codigo = proc.wait()
    fim.set()
    if motivo:
        return 1, ultimas + [f"ERROR: {motivo[0]}"]
    return codigo, ultimas


TIPOS_AUDIO = ("mp3", "m4a", "wav")


ESPERA_ARQUIVO_PRESO_S = 20
_passagens: set = set()          # pastas de passagem em uso agora (dois downloads iguais ao mesmo tempo)
_trava_passagens = threading.Lock()


def _baixar_do_site(link: str, destino: Path, qualidade: str, progresso=None) -> list:
    """Vídeo (MP4) ou só o som (MP3 192 kbps, M4A ou WAV) de um site. Baixa numa pasta de passagem só deste download e depois leva para a
    pasta certa: dois ao mesmo tempo não se misturam, e o mesmo vídeo em outra qualidade não esbarra no que já está lá (nunca troca um
    arquivo da pessoa: o novo vira "nome (2)"). Link com vários itens traz todos."""
    import hashlib
    import shutil as _sh
    import uuid
    for velha in destino.glob(".parcial_*"):         # sobra de um download interrompido (app fechado no meio) há mais de um dia
        if re.fullmatch(r"\.parcial_[0-9a-f]{8}", velha.name) and velha.is_dir() and time.time() - velha.stat().st_mtime > 86400:
            _sh.rmtree(velha, ignore_errors=True)
    with _trava_passagens:
        # o mesmo pedido usa a mesma pasta: tentar de novo continua de onde a internet caiu
        passagem = destino / f".parcial_{hashlib.sha1(f'{link}|{qualidade}'.encode()).hexdigest()[:8]}"
        if passagem in _passagens:
            passagem = destino / f".parcial_{uuid.uuid4().hex[:8]}"
        _passagens.add(passagem)
    exts = {f".{qualidade}"} if qualidade in TIPOS_AUDIO else EXT_VIDEO
    guardar = False
    try:
        passagem.mkdir(parents=True, exist_ok=True)
        try:
            _baixar_ytdlp(link, passagem, qualidade, progresso)
            falha = None
        except Exception as e:  # noqa: BLE001
            falha = e
        # "x.f137.mp4" (imagem ou som sozinho) e "x.temp.mp4" (junção) são pedaços, não o vídeo
        prontos = ordem_natural(p for p in passagem.iterdir()
                                if p.suffix.lower() in exts and not re.search(r"\.(f[\w-]+|temp)\.\w+$", p.name))
        prontos = _sem_disfarcados(prontos)
        if falha and not prontos:
            # num lote, "tentar de novo" usa a mesma pasta: o pedaço fica e o download continua de onde caiu
            guardar = config.LOTES in passagem.parents and any(p.suffix.startswith(".part") for p in passagem.iterdir())
            raise falha
        if falha:       # lista com um item removido ou privado: os que vieram valem
            evento("download", "Um ou mais vídeos da lista não vieram",
                   f"{len(prontos)} baixado{'s' if len(prontos) != 1 else ''}. O resto deu erro: {str(falha)[:160]}", nivel="erro")
        if not prontos:
            raise RuntimeError("Este vídeo não tem som para salvar." if qualidade in TIPOS_AUDIO else
                               f"Nenhum vídeo veio de {link}. O link é público (qualquer pessoa com o link)?")
        finais = []
        for p in map(Path, prontos):
            final, n = destino / p.name, 2
            fim = time.monotonic() + ESPERA_ARQUIVO_PRESO_S
            while True:
                while final.exists():
                    final, n = destino / f"{p.stem} ({n}){p.suffix}", n + 1
                try:
                    os.rename(p, final)
                    break
                except FileExistsError:           # outro download igual terminou neste instante
                    continue
                except OSError as e:              # antivírus ou indexador do Windows lendo o arquivo recém-gravado
                    if time.monotonic() > fim:
                        guardar = True            # nunca apaga o que já baixou
                        raise RuntimeError(f"O download terminou, mas outro programa está segurando o arquivo. Ele ficou em: {p}") from e
                    time.sleep(0.5)
            finais.append(str(final))
        return finais
    finally:
        if not guardar:
            _sh.rmtree(passagem, ignore_errors=True)
        with _trava_passagens:
            _passagens.discard(passagem)


def altura_da_qualidade(qualidade: str) -> int:
    """"1080p" -> 1080; "melhor" (ou desconhecida) -> 2160, o teto do app."""
    m = re.fullmatch(r"(\d{3,4})p", str(qualidade or ""))
    return min(max(int(m.group(1)), 144), 2160) if m else 2160


def _formato_ytdlp(qualidade: str) -> list:
    """1.7.9: a qualidade é o MENOR lado do vídeo ("res" do yt-dlp). Pela altura, um Short pedido em 1080p vinha em 480p (o 1080p em pé
    tem 1920 de altura), e o 4K vinha em 1080p, porque a busca começava pelo H.264, que no YouTube para em 1080p. Na mesma resolução, o
    H.264 continua primeiro (abre em qualquer PC e a placa decodifica)."""
    if qualidade in TIPOS_AUDIO:
        return ["-f", "ba[ext=m4a]/ba/b", "-x", "--audio-format", qualidade, *({"mp3": ["--audio-quality", "192K"], "m4a": ["--audio-quality", "160K"]}.get(qualidade, []))]
    return ["-f", "bv*+ba/b", "-S", f"res:{altura_da_qualidade(qualidade)},vcodec:h264,acodec:aac", "--merge-output-format", "mp4"]


def _logins_ytdlp(cfg: dict, link: str = "") -> list:
    """Sem login e, se o site pedir, com a conta conectada no app ("Conecte suas contas") ou o login escolhido nas Configurações."""
    from . import contas_sites
    tentativas = [[], *contas_sites.tentativa(link)]
    if cfg.get("cookies_arquivo") and Path(cfg["cookies_arquivo"]).exists():
        tentativas.append(["--cookies", cfg["cookies_arquivo"]])
    if cfg.get("cookies_navegador"):
        tentativas.append(["--cookies-from-browser", cfg["cookies_navegador"]])
    return tentativas


def nota_h264(nota: tuple) -> bool:
    return nota[0] == 3


def _opcoes_do_video(d: dict) -> list:
    """[{qualidade: "1080p", tamanho: bytes ou None}] do que o vídeo tem, da maior para a menor. Tamanho aproximado: o do formato que o
    app baixaria (H.264 primeiro) mais o do som."""
    def num(x):
        return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x < float("inf") else 0.0

    def tam(f):
        return num(f.get("filesize")) or num(f.get("filesize_approx")) or num(f.get("tbr")) * 125 * num(d.get("duration"))
    fs = [f for f in d.get("formats") or [] if isinstance(f, dict)]
    sons = [f for f in fs if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")]
    som = max(sons, key=lambda f: (str(f.get("acodec")).startswith("mp4a"), num(f.get("abr"))), default=None)
    melhor: dict = {}
    for f in fs:
        w, h = num(f.get("width")), num(f.get("height"))
        if f.get("vcodec") == "none" or not w or not h or not 144 <= min(w, h) <= 2160:
            continue
        cod = str(f.get("vcodec")).lower()       # a ordem do yt-dlp com vcodec:h264: H.264, VP9 comum, o resto (HDR e AV1)
        nota = (3 if cod.startswith(("avc", "h264")) else 2 if cod.startswith(("vp9", "vp09")) and not cod.startswith(("vp9.2", "vp09.02"))
                else 1, num(f.get("fps")), num(f.get("tbr")))
        res = int(min(w, h))
        if res not in melhor or nota > melhor[res][0]:
            melhor[res] = (nota, f)
    out = []
    for res in sorted(melhor, reverse=True):
        f = melhor[res][1]
        t = tam(f)
        if t and f.get("acodec") == "none" and som:
            t += tam(som)
        # vídeo de cinema (1920x804) é o "1080p" que o site mostra
        lado = max(num(f.get("width")), num(f.get("height")))
        nome = next((n for n, x in ((2160, 3840), (1440, 2560), (1080, 1920), (720, 1280), (480, 854), (360, 640))
                     if abs(lado - x) <= x * 0.01 and res < n), res)
        out.append({"qualidade": f"{res}p", "nome": f"{nome}p", "tamanho": int(t) or None, "h264": nota_h264(melhor[res][0])})
    return out


_consultas: dict = {}            # link -> (hora, resultado); vale 10 min
_consulta_agora: dict = {"link": None, "vez": 0, "fim": None}
_trava_consulta = threading.Lock()


def esquecer_consultas() -> None:
    """A pessoa entrou ou saiu de uma conta: o que o link "não deixava ver" pode ter mudado."""
    with _trava_consulta:
        _consultas.clear()


def consultar_link(link: str) -> dict:
    """1.7.9: título, duração e qualidades que o link tem, sem baixar nada. Sem `opcoes`, `motivo` diz por quê (login, indisponivel,
    playlist, sem_info). Uma por vez: link novo cancela a consulta do anterior; o mesmo link espera a que já está rodando."""
    with _trava_consulta:
        q = _consultas.get(link)
        if q and time.time() - q[0] < 600:
            return q[1]
        esperar = _consulta_agora["fim"] if _consulta_agora["link"] == link else None
        if esperar is None:
            _consulta_agora["vez"] += 1
            vez, fim = _consulta_agora["vez"], threading.Event()
            _consulta_agora.update(link=link, fim=fim)
    if esperar is not None:
        esperar.wait(100)
        with _trava_consulta:
            q = _consultas.get(link)
        return q[1] if q else {"titulo": None, "duracao": None, "opcoes": [], "motivo": "sem_info"}
    try:
        r = _consultar_link(link, lambda: _consulta_agora["vez"] != vez)
        with _trava_consulta:
            if _consulta_agora["vez"] == vez:            # cancelada: o resultado não vale
                if len(_consultas) > 50:
                    _consultas.clear()
                _consultas[link] = (time.time() - (0 if r["opcoes"] else 570), r)      # sem resposta boa: vale só 30 s
        return r
    finally:
        with _trava_consulta:
            if _consulta_agora["vez"] == vez:
                _consulta_agora.update(link=None, fim=None)
        fim.set()


def _consultar_link(link: str, cancelar) -> dict:
    vazio = {"titulo": None, "duracao": None, "opcoes": [], "motivo": "sem_info"}
    if "drive.google.com" in link or "docs.google.com" in link:
        return vazio
    linhas: list = []
    for extra in _logins_ytdlp(config.carregar(), link):
        codigo, linhas = _rodar_ytdlp(["--no-playlist", "--playlist-items", "1", "--no-warnings", "--cache-dir", str(config.CACHE / "yt-dlp"),
                                       "--retries", "1", "--socket-timeout", "15", "-J"] + extra + ["--", link], timeout=45, cancelar=cancelar)
        if codigo == 0:
            break
        texto = " ".join(linhas).lower()
        if not any(k in texto for k in _PEDE_LOGIN) or cancelar():
            sumiu = any(k in texto for k in ("video unavailable", "removed", "404", "not exist"))
            return dict(vazio, motivo="indisponivel" if sumiu else "sem_info")
    else:
        cfg = config.carregar()
        return dict(vazio, motivo="login_recusado" if len(_logins_ytdlp(cfg, link)) > 1 else "login")
    try:
        d = json.loads(next(x for x in reversed(linhas) if x.startswith("{")))
    except (StopIteration, ValueError):
        return vazio
    if d.get("_type") in ("playlist", "multi_video"):
        return dict(vazio, titulo=str(d.get("title") or "")[:200] or None, motivo="playlist")
    dur, ops = d.get("duration"), _opcoes_do_video(d)
    return {"titulo": str(d.get("title") or "")[:200] or None, "duracao": float(dur) if isinstance(dur, (int, float)) else None,
            "opcoes": ops, "motivo": None if ops else "sem_info"}


class PedeLogin(RuntimeError):
    """O site só entrega este vídeo a quem tem conta (a tela oferece entrar e tentar de novo)."""


def _baixar_ytdlp(link: str, destino: Path, qualidade: str, progresso=None) -> None:
    """Baixa com o yt-dlp. Se o site pedir login/verificação, tenta de novo com o login do navegador escolhido
    nas Configurações (cookies), e explica o que fazer quando não der."""
    cfg = config.carregar()
    base = ["--no-playlist", "--restrict-filenames", "--newline", "--cache-dir", str(config.CACHE / "yt-dlp"),
            "--retries", "5", "--fragment-retries", "10", *_formato_ytdlp(qualidade),
            "-o", str(destino / "%(title).70s_%(id)s.%(ext)s")]
    tentativas = _logins_ytdlp(cfg, link)
    ultimas = []
    for extra in tentativas:
        codigo, ultimas = _rodar_ytdlp(base + extra + ["--", link], progresso)
        if codigo == 0:
            return
        texto = " ".join(ultimas).lower()
        if not any(k in texto for k in _PEDE_LOGIN):
            break                      # erro que login não resolve (link errado, vídeo removido…)
    texto = " ".join(ultimas).lower()
    if any(k in texto for k in _PEDE_LOGIN):
        from . import contas_sites
        raise PedeLogin(f"O site pediu login ou verificação e não deixou baixar {link}. {contas_sites.dica(link, cfg, chr(10).join(ultimas))}")
    if qualidade in TIPOS_AUDIO and "audio codec" in texto:
        raise RuntimeError("Este vídeo não tem som para salvar.")
    if "unsupported url" in texto:
        raise RuntimeError(f"Este link não é de um site suportado: {link}")
    if "video unavailable" in texto or "removed" in texto or "404" in texto:
        raise RuntimeError(f"O vídeo não está disponível (removido ou privado): {link}")
    raise RuntimeError(f"Não consegui baixar {link}:\n" + "\n".join(ultimas[-6:]))


def atualizar_baixador() -> str:
    """Atualiza o yt-dlp (o YouTube muda sempre; versões novas corrigem). Usa o uv da pasta do app.
    Não roda com lote em andamento (no Windows, arquivos em uso não podem ser trocados)."""
    import shutil as _sh
    if config.LOTES.exists() and any(status_real(p.parent.name).get("etapa") in ETAPAS_ATIVAS
                                     for p in config.LOTES.glob("*/lote.json")):
        return "ocupado"
    uv = _sh.which("uv")
    if not uv:
        return "uv não encontrado"
    py = Path(sys.executable).with_name("python.exe") if os.name == "nt" else Path(sys.executable)
    py = py if py.exists() else Path(sys.executable)                 # pythonw.exe atrapalha o uv
    r = subprocess.run([uv, "pip", "install", "-U", "yt-dlp[default]", "--python", str(py)],
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=600)
    return "ok" if r.returncode == 0 else r.stderr.decode("utf-8", "replace")[-300:]


def hora_gravacao(caminho: str) -> str | None:
    """Data e hora local da 1ª imagem (ISO, sem fuso), pelo creation_time do arquivo. A GoPro grava a hora LOCAL
    marcada como se fosse UTC (o "Z" não vale): para ela a hora é usada como está; para celular (UTC de verdade)
    converte para o fuso do PC. None se não houver ou for de relógio zerado (antes de 2015). O relógio da câmera
    ainda pode estar errado: quem usa confere com as horas ditas na fala (heuristica.horas_do_lote)."""
    try:
        r = midia.rodar([midia.FFPROBE, "-v", "error", "-show_entries", "format_tags=creation_time",
                         "-of", "default=nw=1:nk=1", caminho])
        bruto = r.stdout.decode("utf-8", "replace").strip().splitlines()[0].strip()
    except Exception:  # noqa: BLE001
        return None
    try:
        dt = datetime.fromisoformat(bruto.replace("Z", "+00:00"))
    except ValueError:
        return None
    if re.match(r"^G[HXOP]", Path(caminho).name.upper()):
        dt = dt.replace(tzinfo=None)
    elif dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt.isoformat(timespec="seconds") if dt.year >= 2015 else None


def _preparar_videos(lote: str, dados: dict, cfg: dict) -> list:
    entrada = pasta(lote) / "entrada"
    baixados = dados.setdefault("links_baixados", {})
    links = dados.get("links", [])
    for i, link in enumerate(links):
        if link in baixados and all(Path(p).exists() for p in baixados[link]):
            continue   # tentar de novo não baixa outra vez
        status(lote, "baixando", 0.02 + 0.06 * i / max(len(links), 1), f"Baixando {link[:60]}")
        baixados[link] = baixar_link(link, entrada, (dados.get("opcoes") or {}).get("qualidade", "1080p"))
        log(lote, f"Baixado de {link}: {[Path(p).name for p in baixados[link]]}")
        gravar_lote(lote, dados)
    caminhos = list(dados.get("arquivos", [])) + [p for ps in baixados.values() for p in ps]
    caminhos = [c for c in dict.fromkeys(caminhos) if Path(c).suffix.lower() in EXT_VIDEO and Path(c).exists()]
    if not caminhos:
        raise RuntimeError("Nenhum vídeo encontrado nos links/arquivos do lote.")
    caminhos = _copiar_de_cartao(lote, caminhos, entrada, dados)
    status(lote, "baixando", 0.08, "Organizando arquivos (GoPro)…")
    antes_juntar = list(caminhos)
    caminhos = gopro.juntar_capitulos(caminhos, entrada, log=lambda m: log(lote, m))
    try:                                       # H4: marcas HiLight da GoPro (lidas dos capítulos originais)
        from . import marcas
        hilights = marcas.mapear(antes_juntar, caminhos)
    except Exception as e:  # noqa: BLE001
        log(lote, f"Marcas HiLight: não deu para ler ({e})")
        hilights = {}

    videos = []
    dados["whisper_modelo"] = cfg.get("whisper_modelo", "large-v3-turbo")
    for i, c in enumerate(caminhos):
        inf = midia.info(c)
        base, fatia = 0.1 + 0.55 * i / len(caminhos), 0.55 / len(caminhos)
        status(lote, "transcrevendo", base, f"Ouvindo o vídeo {i + 1} de {len(caminhos)}")
        tr = transcrever.transcrever(
            c, dict(cfg, _transcricao_nova=not cfg.get("_lote_existente")), progresso=lambda p, aviso=None, b=base, f=fatia, k=i + 1, t=len(caminhos):
            status(lote, "transcrevendo", b + f * p,
                   f"Vídeo {k} de {t}: {aviso}" if aviso else f"Ouvindo o vídeo {k} de {t} ({int(p * 100)}%)"))
        db = pausas.energia(c) if inf.tem_audio else None
        reac = pausas.reacoes(tr["palavras"], db) if db is not None else []
        status(lote, "transcrevendo", base + fatia * 0.98, f"Procurando rostos no vídeo {i + 1} de {len(caminhos)}")
        try:
            from . import rostos
            pres = rostos.presenca(c, inf)
        except Exception as e:
            log(lote, f"Não deu para medir rostos em {Path(c).name}: {e}")
            pres = []
        v = {"id": f"V{i + 1}", "nome": Path(c).name, "caminho": c, "duracao": inf.duracao,
             "vertical": inf.vertical, "transcricao": tr, "reacoes": reac, "rostos": pres,
             "gravado_em": hora_gravacao(c), "transcricao_chave": tr.get("_chave"),
             "hilights": hilights.get(c) or []}
        # sinais da seleção (risada/grito, tom por frase relativo ao próprio arquivo): extras, nunca travam o lote
        try:
            from . import heuristica
            heuristica.preparar_sinais(v, db)
        except Exception as e:  # noqa: BLE001
            log(lote, f"Sinais de áudio indisponíveis em {Path(c).name}: {e}")
        videos.append(v)
    dados["videos"] = [{k: v[k] for k in ("id", "nome", "caminho", "duracao", "vertical", "gravado_em",
                                          "transcricao_chave", "hilights")
                        if v.get(k) is not None or k not in ("transcricao_chave", "hilights")}
                       for v in videos]
    gravar_lote(lote, dados)
    try:     # 1.6.2: presença de rostos por vídeo, para a fila "Analisar e gerar" (passageiro) sem medir de novo
        gravar(lote, "rostos.json", {v["id"]: v.get("rostos") or [] for v in videos})
    except OSError:
        pass
    return videos


def _removivel(caminho: str) -> bool:
    """O arquivo está num cartão de memória/pendrive (ou na pasta DCIM da câmera)?"""
    try:
        import psutil
        unidade = os.path.splitdrive(os.path.abspath(caminho))[0].upper()
        for p in psutil.disk_partitions(all=False):
            if os.path.splitdrive(p.mountpoint)[0].upper() == unidade and unidade:
                return "removable" in (p.opts or "")
    except Exception:
        pass
    return False


def _copiar_de_cartao(lote: str, caminhos: list, entrada: Path, dados: dict) -> list:
    """Vídeos direto do cartão da GoPro/pendrive são copiados para a pasta do app: assim o cartão pode sair
    (e ser formatado) sem quebrar a prévia e a renderização."""
    no_cartao = [c for c in caminhos if _removivel(c)]
    if not no_cartao:
        return caminhos
    copia = entrada / "do_cartao"
    copia.mkdir(parents=True, exist_ok=True)
    total = sum(os.path.getsize(c) for c in no_cartao) or 1
    feito, novos = 0, {}
    import hashlib
    for c in no_cartao:   # uma subpasta por pasta de origem: dois cartões com o mesmo GH010580.MP4 não se misturam
        sub = hashlib.sha1(str(Path(c).resolve().parent).encode()).hexdigest()[:8]
        destino = copia / sub / Path(c).name
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not destino.exists() or destino.stat().st_size != os.path.getsize(c):
            parcial = destino.with_name(destino.name + ".parcial")
            with open(c, "rb") as src, open(parcial, "wb") as dst:
                while True:
                    bloco = src.read(16 * 1024 * 1024)
                    if not bloco:
                        break
                    dst.write(bloco)
                    feito += len(bloco)
                    status(lote, "baixando", 0.02 + 0.06 * feito / total,
                           f"Copiando do cartão ({feito / 1e9:.1f} de {total / 1e9:.1f} GB)")
            parcial.replace(destino)
        else:
            feito += destino.stat().st_size
        novos[c] = str(destino)
    dados["arquivos"] = [novos.get(c, c) for c in dados.get("arquivos", [])]
    dados["copiado_do_cartao"] = True
    gravar_lote(lote, dados)
    log(lote, f"{len(no_cartao)} vídeo(s) copiados do cartão. Já pode tirar o cartão.")
    status(lote, "baixando", 0.08, "Cópia do cartão concluída: já pode tirar o cartão.")
    return [novos.get(c, c) for c in caminhos]


def _regras(dados: dict) -> str:
    """Regras + guias de referência DO CANAL do lote (nunca de outro canal)."""
    from . import canais
    cfg = config.carregar()
    canal = canais.canal_do_lote(dados, cfg)
    nome = (canais.canal(cfg, canal) or {}).get("nome") or canal
    return canais.regras_texto(canal, nome) + referencias.guias_ativos(dados.get("referencias") or None, canal)


def _completar(c: dict, videos_cam: dict, trs: dict, cfg: dict, rapido: bool = False) -> dict:
    """Campos calculados de um corte: duração bruta, duração depois das pausas e alerta do +1 min."""
    c["duracao"] = round(sum(float(t["fim"]) - float(t["inicio"]) for t in c["trechos"]), 1)
    pmax = float(cfg.get("pausa_max_cortes" if c.get("formato", "vertical") == "vertical" else "pausa_max_edicao", 0.7))
    if c.get("tirar_pausas", True):
        c["duracao_estimada"] = pausas.duracao_sem_pausas(c["trechos"], videos_cam, trs, pmax, rapido=rapido)
    else:
        c["duracao_estimada"] = c["duracao"]
    minimo = float(cfg.get("duracao_longa_min", 64))
    if not cfg.get("usar_tela_final", True):   # sem tela final, o conteúdo sozinho precisa passar dos 65 s
        minimo = max(minimo, 66.0)
    c["alerta_longo"] = bool(c.get("longo")) and c["duracao_estimada"] < minimo
    return c


# ---------- etapa 1: analisar ----------
def analisar(lote: str) -> None:
    dados = ler(lote, "lote.json")
    cfg = cfg_do_lote(dados)
    videos = _preparar_videos(lote, dados, cfg)
    try:                      # 1.7.4: "vire a massa" não é voz de GPS fora do canal de motorista
        from . import heuristica
        heuristica.marcar_neutros(videos, cfg)
    except Exception as e:  # noqa: BLE001
        log(lote, f"Tipo do canal: não deu para conferir ({e})")
    try:                      # 1.4.1: vistas da GoPro da última vez (mesmo canal e câmera), se o lote não tem as suas
        from . import vistas_canal
        if vistas_canal.aplicar_no_lote(dados):
            gravar_lote(lote, dados)
            cfg["vistas_gopro"] = dados["vistas_gopro"]
            log(lote, f"Vistas da GoPro da última vez aplicadas ({dados['vistas_origem']['camera']})")
    except Exception as e:  # noqa: BLE001
        log(lote, f"Vistas da última vez: não deu ({e})")
    regras = _regras(dados)
    if dados.get("modo") == "edicao":
        _analisar_edicao(lote, dados, videos, cfg, regras)
    else:
        _analisar_cortes(lote, dados, videos, cfg, regras)
    try:     # a revisão já pergunta o faturamento do dia gravado, se a série estiver ligada e ele faltar
        serie_do_lote(lote, congelar=False)
    except Exception as e:  # noqa: BLE001
        log(lote, f"Série do canal: não deu para conferir o valor do dia ({e})")


def data_gravacao(lote: str, dados: dict) -> str:
    """Dia em que o lote foi GRAVADO (AAAA-MM-DD): o "dia" do lote, se houver; senão a data da 1ª imagem dos vídeos
    (creation_time, a mais antiga); senão o dia em que o lote foi criado. Gravado no lote.json (data_gravacao)."""
    for k in ("dia", "data_gravacao"):
        v = dados.get(k)
        if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return v
    datas = []
    for v in (dados.get("videos") or [])[:6]:
        h = hora_gravacao(str(v.get("caminho") or "")) if v.get("caminho") else None
        if h:
            datas.append(h[:10])
    data = min(datas) if datas else time.strftime("%Y-%m-%d", time.localtime(dados.get("criado") or time.time()))
    atual = ler(lote, "lote.json") or dados        # (gravar_lote já usa a trava do lote.json)
    atual["data_gravacao"] = data
    gravar_lote(lote, atual)
    dados["data_gravacao"] = data
    return data


def serie_do_lote(lote: str, congelar: bool = True, cfg: dict | None = None) -> str | None:
    """Selo do desafio deste lote ("DIA 12 · META 30K: R$ 8.400", "EP 5"), CONGELADO por lote: calculado pelo dia
    da gravação (desafio.selo_do_lote, a mesma função da revisão e do Destaq Cut) e gravado no lote.json
    (selo_serie = {texto, data, fixado_em, ep?}) no 1º render. Gerar de novo depois não muda o vídeo já postado; a
    pessoa troca pela tela (apagar/editar selo_serie). Só congela quando o valor do dia gravado já está anotado (ou o
    desafio não pede) e o desafio não terminou. Episódio: o número é gasto no 1º render (o próximo lote usa N+1);
    lote que nunca foi gerado não gasta número.
    Também mantém serie_faturamento_pendente = {data, canal, pergunta, unidade…} quando falta o valor do dia gravado.
    Devolve o texto em uso (None = desafio desligado; "" = não vale para este modo de lote)."""
    from . import desafio
    dados = ler(lote, "lote.json")
    cfg = cfg or cfg_do_lote(dados)
    canal = cfg.get("canal") or dados.get("canal") or cfg.get("canal_padrao") or ""
    d = desafio.do_canal(cfg, canal)
    pendente = None
    texto = None
    if d["ligado"]:
        data = data_gravacao(lote, dados)
        s = desafio.selo_do_lote(cfg, dict(dados, modo=dados.get("modo") or cfg.get("modo_lote")), canal, data)
        pendente = s["pendente"]
        texto = s["texto"]
        if congelar and texto and not s["congelado"] and not pendente and not s["terminou"]:
            if s["ep"] is not None and d["avancar"] == "por_lote":
                # 1.7.3 (crítico, F4): dois lotes gerados juntos (ou com o cfg lido antes do outro congelar) pegavam
                # o MESMO número. Agora o número é reservado dentro da trava da config: lê o n de novo, congela e
                # avança na mesma trava
                try:
                    texto = _congelar_episodio(lote, cfg, canal, data) or texto
                except Exception as e:  # noqa: BLE001  (o vídeo sai; o próximo lote pode repetir o número)
                    log(lote, f"Desafio: não deu para reservar o episódio ({e})")
            else:
                atual = ler(lote, "lote.json")
                atual["selo_serie"] = {"texto": texto, "data": data, "fixado_em": int(time.time())}
                gravar_lote(lote, atual)
    atual = ler(lote, "lote.json")
    if "serie_faturamento_pendente" not in atual or atual.get("serie_faturamento_pendente") != pendente:
        atual["serie_faturamento_pendente"] = pendente
        gravar_lote(lote, atual)
    return texto


def _congelar_episodio(lote: str, cfg: dict, canal: str, data: str) -> str | None:
    """Congela o selo de episódio do lote com o número ATUAL da config e avança o número, tudo na trava da config.
    Devolve o texto congelado (None = nada a congelar: outro render deste lote já congelou, ou o desafio mudou)."""
    import copy
    from . import desafio
    with config.trava(config.CONFIG_FILE):
        dados = ler(lote, "lote.json")
        fresco = config.carregar()
        c_f = desafio._canal(fresco, desafio._canal_id(fresco, canal))
        d_f = desafio.do_canal(fresco, canal)
        cfg2 = copy.deepcopy(cfg)
        c2 = desafio._canal(cfg2, desafio._canal_id(cfg2, canal))
        if c2 is not None and d_f["tipo"] == "episodio":
            desafio.gravar(c2, dict(desafio.do_canal(cfg2, canal), n=d_f["n"]))
        s = desafio.selo_do_lote(cfg2, dict(dados, modo=dados.get("modo") or cfg2.get("modo_lote")), canal, data)
        if not s["texto"] or s["congelado"] or s["pendente"] or s["terminou"]:
            return s["texto"] if s["congelado"] else None
        fixo = {"texto": s["texto"], "data": data, "fixado_em": int(time.time())}
        if s["ep"] is not None:
            fixo["ep"] = int(s["ep"])
        dados["selo_serie"] = fixo
        gravar_lote(lote, dados)
        if s["ep"] is not None and c_f is not None and d_f["tipo"] == "episodio" and d_f["n"] <= int(s["ep"]):
            d_f["n"] = int(s["ep"]) + 1
            desafio.gravar(c_f, d_f)
            config.salvar(fresco)
        return s["texto"]


def avancar_episodio(canal: str, ep_usado: int) -> None:
    """Episódio gasto no 1º render: o próximo lote usa ep_usado + 1 (nunca volta para trás)."""
    from . import desafio
    with config.trava(config.CONFIG_FILE):
        cfg = config.carregar()
        c = next((x for x in cfg.get("canais") or [] if isinstance(x, dict) and x.get("id") == canal), None)
        if c is None:
            return
        d = desafio.do_canal(cfg, canal)
        if d["tipo"] != "episodio" or d["n"] > ep_usado:
            return
        d["n"] = ep_usado + 1
        desafio.gravar(c, d)
        config.salvar(cfg)


def _escolher_com_reserva(lote: str, dados: dict, func_ia, func_offline):
    """Tenta com o Claude; sem IA ou se o Claude falhar (limite, sem login), usa o modo offline e avisa."""
    try:
        res = func_ia()
        dados["avaliador"] = "claude"
        gravar_lote(lote, dados)
        return res
    except selecionar.SemIA:
        dados["avaliador"] = "heuristica"
    except Exception as e:  # noqa: BLE001  (sem chave, sem internet, limite, resposta estranha: segue sem IA)
        log(lote, f"Claude indisponível, usando o modo sem IA: {type(e).__name__}: {e}")
        dados["avaliador"] = "heuristica"
        motivo = str(e) if isinstance(e, (RuntimeError, TimeoutError, OSError)) and str(e) else \
            "resposta fora do formato esperado"
        dados["aviso"] = (f"{motivo}. As sugestões foram feitas no modo sem IA." if isinstance(e, selecionar.SemCorte) else
                          f"O Claude não respondeu ({motivo.rstrip('.')}). As sugestões foram feitas no modo sem IA.")
    gravar_lote(lote, dados)
    return func_offline()


def _sobrepoe(c: dict, outros: list, folga: float = 5.0) -> bool:
    """O corte c usa o mesmo pedaço de vídeo (±folga s) de algum dos outros?"""
    for t in c.get("trechos", []):
        for o in outros:
            for x in o.get("trechos", []):
                if x["video"] == t["video"] and not (float(t["fim"]) + folga <= float(x["inicio"])
                                                     or float(t["inicio"]) >= float(x["fim"]) + folga):
                    return True
    return False


def _extras_do_claude(cortes: list, cfg: dict) -> list:
    """1.7.2 "Mais sugestões" (canal com a opção ligada): o Claude sugeriu além de cortes + reservas. As reservas de
    sempre ficam no lote (com prévia); o resto sai de `cortes` (in-place) e volta como "Outras ideias" (sem prévia,
    recolhidas no fim da revisão), as mais fortes primeiro. Desligado: nada muda."""
    if int(cfg.get("sugestoes_extras_ia") or 0) <= 0:
        return []
    extras: list = []
    reservas = sorted([c for c in cortes if c.get("reserva")], key=lambda c: -c.get("forca", 0))
    for c in reservas[int(cfg.get("cortes_reserva", 2)):]:
        cortes[:] = [x for x in cortes if x is not c]
        c.update(id=f"S{len(extras) + 1}", aprovado=False, reserva=False, sugestao=True, horario="")
        c["sugestao_original"] = _foto_sugestao(c)
        extras.append(c)
    return extras


def _foto_sugestao(c: dict) -> dict:
    """Como o corte saiu da análise (para registrar depois o que a revisão mudou: gancho, trechos, decisão)."""
    return {"titulo_gancho": c.get("titulo_gancho", ""), "forca": c.get("forca"),
            "trechos": [{k: t.get(k) for k in ("video", "inicio", "fim")} for t in c.get("trechos", [])],
            "aprovado": bool(c.get("aprovado", True)), "reserva": bool(c.get("reserva"))}


def _analisar_cortes(lote: str, dados: dict, videos: list, cfg: dict, regras: str) -> None:
    from . import heuristica
    offline = cfg.get("acesso_claude") == "offline"
    status(lote, "escolhendo", 0.7, "Escolhendo os melhores momentos (modo sem IA)…" if offline
           else "O Claude está escolhendo os melhores momentos…")
    sugestoes: list = []          # "Outras sugestões" (até ~15 no total com os cortes), sempre da heurística
    cortes = _escolher_com_reserva(lote, dados, lambda: selecionar.escolher(videos, cfg, regras),
                                   lambda: heuristica.escolher(videos, cfg, sugestoes))
    n_total = int(cfg.get("cortes_por_lote", 5)) + int(cfg.get("cortes_reserva", 2))
    reserva_h: list = []
    if dados.get("avaliador") == "claude":
        # a heurística (grátis, segundos) também roda: completa a quantidade se o Claude entregou menos (ou teve
        # corte descartado pela fala-chave), repõe longo rejeitado e alimenta as "Outras sugestões"
        try:
            reserva_h = heuristica.escolher(videos, cfg, sugestoes)
        except Exception as e:  # noqa: BLE001
            log(lote, f"Modo sem IA (reserva) falhou: {e}")
        validos = [c for c in cortes if c.get("aprovado", True)]
        livres = [c for c in reserva_h if not _sobrepoe(c, validos)]
        if len(validos) + len(livres) < int(cfg.get("cortes_por_lote", 5)):
            try:                    # 1.8.2: pouco vídeo e poucos cortes: procura de novo só no que o Claude deixou livre
                reserva_h += heuristica.escolher(videos, cfg, ocupados=validos + livres)
            except Exception as e:  # noqa: BLE001
                log(lote, f"Completar no que sobrou do vídeo falhou: {e}")
        for c in reserva_h:
            if len(validos) >= n_total:
                break
            if not _sobrepoe(c, validos):
                c["motivo"] = "Completado no modo sem IA (o Claude sugeriu menos). " + c.get("motivo", "")
                cortes.append(c)
                validos.append(c)
    cortes = selecionar.ajustar_cortes(cortes, videos)
    cortes = heuristica.finalizar(cortes, videos, cfg)
    op = dados.get("opcoes") or {}
    videos_cam = {v["id"]: v["caminho"] for v in videos}
    trs = {v["id"]: v["transcricao"] for v in videos}
    padrao = {"modo": op.get("modo") or "auto", "desfocar": bool(cfg.get("desfocar_padrao")),
              "tirar_pausas": bool(cfg.get("tirar_pausas", True)), "formato": "vertical",
              "qualidade": op.get("qualidade", "1080p")}
    for n, c in enumerate(cortes, 1):
        c.update(padrao, id=f"C{n}", aprovado=bool(c.get("aprovado", True)))
        c.setdefault("sugerido_por", dados.get("avaliador") or "heuristica")
        c.setdefault("hashtags", heuristica.hashtags_do_canal(cfg))      # corte do Claude: as do canal do lote
        c.setdefault("etiquetas", [])
        c.setdefault("emojis", [])

    if cfg.get("critico_editorial", True) and cortes and dados.get("avaliador") == "claude":
        status(lote, "criticando", 0.8, "O revisor está conferindo as sugestões…")
        try:
            criticas = selecionar.criticar(cortes, videos, cfg, regras)
            # tudo é calculado em cópias e só aplicado no fim: um erro no meio não deixa o lote meio revisado
            import copy as _copy
            novos_cortes = []
            for c in cortes:
                c = _copy.deepcopy(c)
                a = criticas.get(c["id"]) if isinstance(criticas, dict) else None
                if not isinstance(a, dict) or a.get("veredito") not in ("aprovar", "ajustar", "rejeitar"):
                    novos_cortes.append(c)
                    continue
                problemas = [str(x) for x in a.get("problemas") or [] if isinstance(x, (str, int, float))][:8]
                c["critica"] = {"veredito": a["veredito"], "nota": a.get("nota"), "problemas": problemas}
                try:                       # a nota do revisor entra na força (60% sugestão, 40% revisor)
                    nota = max(0.0, min(100.0, float(a.get("nota"))))
                    c["forca"] = int(round(0.6 * float(c.get("forca", 0)) + 0.4 * nota))
                except (TypeError, ValueError):
                    pass
                corrigidos = selecionar.trechos_validos(a.get("trechos_corrigidos"), videos)
                if a["veredito"] == "ajustar" and corrigidos:
                    novos = selecionar.ajustar_as_palavras(corrigidos, videos)
                    if novos:
                        c["trechos_originais"], c["trechos"] = c["trechos"], novos
                        for k in ("trechos_antes_da_poda", "podas"):
                            c.pop(k, None)
                        heuristica.finalizar([c], videos, cfg, puxar_inicio=False)
                elif a["veredito"] == "rejeitar":
                    c["aprovado"] = False
                novos_cortes.append(c)
            cortes = novos_cortes
        except Exception as e:
            log(lote, f"Crítico editorial falhou (seguindo sem ele): {e}")
            dados["aviso"] = "O revisor (Claude) não respondeu: as sugestões não passaram pela revisão automática."
            gravar_lote(lote, dados)

    for c in cortes:
        _completar(c, videos_cam, trs, cfg)
    # revisor rejeitou um longo e ficaram menos longos do que o canal pede: repõe com o longo da reserva
    n_longos = int(cfg.get("cortes_longos", 2))
    bons_longos = [c for c in cortes if c.get("aprovado", True) and c.get("longo") and not c.get("alerta_longo")]
    if dados.get("avaliador") == "claude" and len(bons_longos) < n_longos:
        ativos = [c for c in cortes if c.get("aprovado", True)]
        for c in [x for x in reserva_h if x.get("longo")]:
            if len(bons_longos) >= n_longos:
                break
            if c in cortes or _sobrepoe(c, ativos):
                continue
            ajustado = selecionar.ajustar_cortes([c], videos)
            if not ajustado:
                continue
            c = heuristica.finalizar(ajustado, videos, cfg, outros=cortes)[0]
            c.update(padrao, id=f"C{len(cortes) + 1}", aprovado=True)
            c["motivo"] = "Reposição: o revisor rejeitou um corte longo. " + c.get("motivo", "")
            _completar(c, videos_cam, trs, cfg)
            if c.get("alerta_longo"):
                continue
            cortes.append(c)
            ativos.append(c)
            bons_longos.append(c)
    cortes = selecionar.agendar(selecionar.separar_reservas(cortes, cfg), cfg)
    for c in cortes:
        c["sugestao_original"] = _foto_sugestao(c)
    # outras sugestões (tela "Outras sugestões"): mesmo formato do corte, fora da fila (aprovado false)
    total_sug = max(int(cfg.get("sugestoes_total") or 15), n_total)
    extras = _extras_do_claude(cortes, cfg)
    for c in selecionar.ajustar_cortes([s for s in sugestoes if not _sobrepoe(s, cortes + extras, 0.0)], videos):
        if len(cortes) + len(extras) >= total_sug:
            break
        if any(e["trechos"] == c["trechos"] for e in extras):
            continue
        heuristica.finalizar([c], videos, cfg, outros=cortes + extras)
        c.update(padrao, id=f"S{len(extras) + 1}", aprovado=False, reserva=False, sugestao=True, horario="")
        c.setdefault("sugerido_por", "heuristica")
        _completar(c, videos_cam, trs, cfg, rapido=True)
        c["sugestao_original"] = _foto_sugestao(c)
        extras.append(c)
    horas = next((v.get("_horas") for v in videos if v.get("_horas")), None)
    plano = {"modo": "cortes", "versao": PLANO_VERSAO, "cortes": cortes, "sugestoes": extras}
    if horas:
        plano["horas_camera"] = horas
    if cfg.get("pedido"):                  # 1.4.1: pedido da dona para este lote e o "Não deu para…" do Claude
        plano["pedido"] = cfg["pedido"]
        plano["aviso_pedido"] = cfg.get("_aviso_pedido") or None
    gravar(lote, "plano.json", plano)
    for n, c in enumerate(cortes):
        status(lote, "previas", 0.88 + 0.12 * n / max(len(cortes), 1), f"Gerando prévia {n + 1}/{len(cortes)}")
        _previa_e_marcar(lote, c["id"], cfg)
    longos = sum(1 for c in cortes if c.get("longo") and not c.get("alerta_longo"))
    # 1.7.4: "com mais de 1 min" só interessa no canal que pede cortes longos
    com_longos = f" ({longos} com mais de 1 min)" if int(cfg.get("cortes_longos", 2)) > 0 else ""
    status(lote, "revisao", 1.0, f"{len(cortes)} cortes sugeridos{com_longos}. Revise e aprove.")


def _item(plano: dict, item_id: str) -> dict | None:
    if not plano:
        return None
    if plano.get("modo") == "edicao":
        return plano["edicao"] if plano["edicao"].get("id") == item_id else None
    return next((c for c in plano.get("cortes", []) if c["id"] == item_id), None)


def _previa_e_marcar(lote: str, item_id: str, cfg: dict | None = None) -> None:
    """Gera a prévia e grava o estado no plano (sem perder edições feitas na interface nesse meio tempo)."""
    plano = ler(lote, "plano.json")
    item = _item(plano, item_id)
    if not item:
        return
    limite = 60 if plano.get("modo") == "edicao" else None
    ok = previa_real(lote, item, cfg, limite=limite)
    with config.trava(pasta(lote) / "plano.json"):
        plano = ler(lote, "plano.json")            # relê: a usuária pode ter editado enquanto gerava
        alvo = _item(plano, item_id)
        if alvo is not None:
            alvo["previa_estado"] = "pronta" if ok else "erro"
            alvo["previa_versao"] = int(time.time())
            # 1.6.3 (A2): a prévia de verdade falhou (mesmo que a simples tenha saído): o render avisa antes
            falha = item.get("_previa_falha")
            if falha:
                alvo["previa_falha"] = falha["motivo"]
                alvo["previa_travou"] = bool(falha["travou"])
            else:
                alvo.pop("previa_falha", None)
                alvo.pop("previa_travou", None)
            if ok:
                alvo["previa_arquivo"] = ok.name
            gravar(lote, "plano.json", plano)
    if ok:   # apaga prévias antigas deste corte (se alguma estiver aberta na interface, fica para a próxima)
        for velha in (pasta(lote) / "previas").glob(f"{item_id}_*.mp4"):
            if velha != ok:
                try:
                    velha.unlink()
                except OSError:
                    pass


def previa_real(lote: str, item: dict, cfg: dict | None = None, limite: float | None = None) -> Path | None:
    """Prévia no formato final (enquadramento, gancho e legenda), pequena e rápida."""
    from . import renderizar as rend
    dados = ler(lote, "lote.json")
    cfg = cfg or cfg_do_lote(dados)
    videos = {v["id"]: v["caminho"] for v in dados["videos"]}
    ids = {t["video"] for t in item["trechos"] if t.get("video") in videos}
    trs = {vid: transcrever.transcrever(videos[vid], cfg) for vid in ids}
    # os outros vídeos do lote entram só pelo cache (nada de transcrever agora): o tom de referência da voz
    # principal (cor por quem fala) é o do lote inteiro, igual ao do render final
    for vid, cam in videos.items():
        if vid not in trs:
            try:
                d = transcrever.em_cache(cam, cfg)
                if d:
                    trs[vid] = d
            except Exception:   # noqa: BLE001  (vídeo apagado/movido: só fica fora da referência)
                pass
    alvo = dict(item)
    if limite:   # vídeo longo: só o começo
        acc, cortados = 0.0, []
        for t in item["trechos"]:
            if acc >= limite:
                break
            cortados.append(dict(t, fim=min(float(t["fim"]), float(t["inicio"]) + limite - acc)))
            acc += cortados[-1]["fim"] - float(t["inicio"])
        alvo["trechos"] = cortados
    if (ler(lote, "plano.json") or {}).get("modo") != "edicao":
        _preparar_copia_leve(alvo, videos)       # 1.6.1 (L2)
    # nome novo a cada versão: no Windows o arquivo antigo pode estar aberto no player da interface
    saida = pasta(lote) / "previas" / f"{item['id']}_{int(time.time() * 1000)}.mp4"
    trabalho = pasta(lote) / "trabalho" / f"previa_{item['id']}"
    try:
        from . import narracao       # 1.4.1: lote com narração por cima tem render próprio
        if narracao.ativa(lote):
            return narracao.previa(lote, item, cfg, saida, trabalho, limite or 60.0)
        from . import musica_yt      # música escolhida na revisão (lote/corte) e "Cortar no ritmo" (1.5)
        cfg_m = musica_yt.cfg_do_corte(cfg, item, ler(lote, "plano.json"))
        rend.renderizar_corte(alvo, videos, trs, cfg_m, trabalho, saida, previa=True)
        return saida
    except Exception as e:   # prévia é só conveniência; tenta a versão simples
        log(lote, f"Prévia {item['id']} falhou ({e}); usando prévia simples")
        item["_previa_falha"] = {"motivo": texto_falha(e)[:300],
                                 "travou": _foi_trava(e)}
        try:
            gerar_previa(alvo["trechos"], videos, saida)
            return saida
        except Exception as e2:
            log(lote, f"Prévia simples {item['id']} falhou: {e2}")
            return None
    finally:
        shutil.rmtree(trabalho, ignore_errors=True)


def nome_item(c: dict, edicao: bool = False) -> str:
    """1.6.3: como a tela chama um item, sem id interno (C1, E1): "o vídeo" na Edição completa, "o corte das 18:00"
    nos Cortes (pelo horário de publicação) ou, sem horário, pelo título."""
    if edicao:
        return "o vídeo"
    h = str(c.get("horario") or "").strip()
    if h:
        return f"o corte das {h}"
    titulo = str(c.get("titulo_gancho") or c.get("titulo") or "").strip()
    return f"o corte “{titulo[:40]}”" if titulo else "o corte sem horário"


def nomes_itens(itens: list, edicao: bool = False) -> str:
    """"o corte das 12:00", "os cortes das 12:00 e 18:00", "os 2 cortes (12:00 e sem horário)" ou "o vídeo".
    Sempre começa com "o"/"os" (quem chama faz "d" + nomes_itens(...) = "do corte…"/"dos cortes…")."""
    nomes = [nome_item(c, edicao) for c in itens]
    if not nomes:
        return ""
    if len(nomes) == 1:
        return nomes[0]
    if edicao:
        return "o vídeo"
    horarios = [str(c.get("horario") or "").strip() for c in itens]
    if all(horarios):
        return f"os cortes das {', '.join(horarios[:-1])} e {horarios[-1]}"
    # 1.6.3: misturado (horário, sem horário, título) = contagem com os rótulos curtos entre parênteses:
    # "os 3 cortes (12:00, sem horário e “Corrida”)"; com mais de 4, só a contagem ("os 6 cortes")
    if len(itens) > 4:
        return f"os {len(itens)} cortes"
    rotulos, sem = [], 0
    for c, h in zip(itens, horarios):
        titulo = str(c.get("titulo_gancho") or c.get("titulo") or "").strip()
        if h or titulo:
            rotulos.append(h or f"“{titulo[:40]}”")
        else:
            sem += 1
    if not rotulos:
        return f"os {len(itens)} cortes sem horário"
    if sem:
        rotulos.append("sem horário" if sem == 1 else f"{sem} sem horário")
    return f"os {len(itens)} cortes ({', '.join(rotulos[:-1])} e {rotulos[-1]})"


def texto_falha(e: BaseException) -> str:
    """1.6.3: primeira linha da falha em linguagem de leigo. A trava/lentidão do ffmpeg vinda direto do vigia
    ("Tempo esgotado: ffmpeg estava lento demais (0.031x …)") vira a frase simples; os números ficam no log."""
    from . import midia
    texto = (str(e).strip().splitlines() or [type(e).__name__])[0]
    if isinstance(e, midia.Lento) or (isinstance(e, midia.Travou) and "lento demais" in texto):
        return "A montagem do vídeo travou: andava devagar demais e ia levar horas, então foi interrompida."
    if isinstance(e, midia.Travou) or texto.lower().startswith("tempo esgotado"):
        return "A montagem do vídeo travou (parou de avançar) e foi interrompida."
    return texto


def _foi_trava(e: BaseException) -> bool:
    """A falha foi uma trava (o FFmpeg parou de avançar), e não um erro comum?"""
    from . import midia
    while e is not None:
        if isinstance(e, midia.Travou) or "travou" in str(e).lower() or "tempo esgotado" in str(e).lower():
            return True
        e = e.__cause__
    return False


CENA_SEM_FALA_S = 6.0       # clipe sem fala: entra inteiro até aqui; do mais comprido, o melhor pedaço deste tamanho


def _cenas_sem_fala(videos: list, cfg: dict) -> list:
    """1.7.7: ninguém fala em nenhum vídeo. O roteiro é feito pela fala, e clipes curtos assim davam um plano vazio, que só quebrava na
    hora de gerar. Entram todos, na ordem, pela imagem; se passar do tamanho pedido, cada um encurta por igual (nunca menos de 1,5 s)."""
    from . import cenas as _cenas
    teto = float(cfg.get("duracao_edicao_max", 15) or 15) * 60
    durs = [(v, float(v["transcricao"].get("duracao") or v.get("duracao") or 0)) for v in videos]
    durs = [(v, d) for v, d in durs if 1.0 <= d < float("inf")]
    cada = max(min(CENA_SEM_FALA_S, teto / max(len(durs), 1)), 1.5)
    out = []
    for v, d in durs:
        a, b = 0.0, d
        if d > cada + 0.05:
            a, b = (d - cada) / 2, (d + cada) / 2
            try:
                a, b = _cenas.melhor_janela(_cenas.amostras(v["caminho"]), 0.0, d, min(cada, 2.0), cada) or (a, b)
            except Exception:  # noqa: BLE001  (sem leitura da imagem: o meio do vídeo)
                pass
        out.append({"video": v["id"], "inicio": round(float(a), 2), "fim": round(float(b), 2), "capitulo": "", "sem_fala": True})
    return out


def _analisar_edicao(lote: str, dados: dict, videos: list, cfg: dict, regras: str) -> None:
    from . import heuristica
    status(lote, "escolhendo", 0.7, "Montando o roteiro de edição…")
    from . import narracao
    juntar = narracao.tipo_do_lote(dados) == "juntar"
    if juntar:                    # 1.7.7: não há o que escolher (e não gasta IA); o roteiro da fala fica só para trocar o tipo depois
        ed = heuristica.escolher_edicao(videos, cfg)
    else:
        ed = _escolher_com_reserva(lote, dados, lambda: selecionar.escolher_edicao(videos, cfg, regras),
                                   lambda: heuristica.escolher_edicao(videos, cfg))
    cenas = []
    for c in ed["cenas"]:
        aj = selecionar.ajustar_as_palavras([c], videos)
        cenas += [dict(t, capitulo=c.get("capitulo", "")) for t in aj]
    so_imagem = not cenas
    if so_imagem:
        cenas = _cenas_sem_fala(videos, cfg)
        log(lote, f"Nenhuma fala nos {len(videos)} vídeos: roteiro com as imagens, na ordem ({len(cenas)} cenas)")
        if not cenas and not juntar:
            raise RuntimeError("Não achei nada para montar nestes vídeos: eles estão vazios ou têm menos de 1 segundo. Confira os arquivos.")
    op = dados.get("opcoes") or {}
    item = {"id": "E1", "titulos": ed["titulos"], "titulo": (ed["titulos"] or ["Vídeo"])[0],
            "descricao": ed["descricao"], "momento_thumbnail": ed.get("momento_thumbnail"),
            "trechos": cenas, "formato": dados.get("formato", "horizontal"), "modo": op.get("modo") or "auto",
            "legendas": bool(cfg.get("legendas_edicao", True)), "tirar_pausas": bool(cfg.get("tirar_pausas", True)),
            "desfocar": bool(cfg.get("desfocar_padrao")), "titulo_gancho": "", "aprovado": True,
            "qualidade": op.get("qualidade", "1080p")}
    # 1.4.1: tipo do vídeo (vlog/narração). "Conversa": devolve o item sem mexer
    item = narracao.preparar_edicao(lote, dados, videos, cfg, item, status=lambda e, p, m: status(lote, e, p, m),
                                    log=lambda m: log(lote, m))
    if cfg.get("bipe_palavrao") and not item.get("narracao"):     # 1.4.1: palavrão com bipe também na edição
        heuristica._ocultar(item, {v["id"]: v for v in videos}, cfg)
    _completar(item, {v["id"]: v["caminho"] for v in videos}, {v["id"]: v["transcricao"] for v in videos}, cfg)
    if item.get("narracao"):    # narração: a duração é a da linha do tempo da narração (nada de tirar pausas)
        item["duracao_estimada"] = item.get("duracao_narracao") or item["duracao_estimada"]
    item["alerta_longo"] = False
    if op.get("destino") in ("curto", "os_dois"):   # 1.6.1: versão curta (até 2min59) para Reels/TikTok/Shorts
        from . import versao_curta
        item["destino"] = op["destino"]
        try:
            versao_curta.calcular(lote, item, cfg)
        except Exception as e:  # noqa: BLE001  (a versão longa segue; a curta pode ser refeita na revisão)
            log(lote, f"Versão curta: não deu para calcular ({e})")
    plano_ed = {"modo": "edicao", "edicao": item}
    if cfg.get("pedido"):                  # 1.4.1: pedido da dona para este lote e o "Não deu para…" do Claude
        plano_ed.update(pedido=cfg["pedido"], aviso_pedido=cfg.get("_aviso_pedido") or None)
    gravar(lote, "plano.json", plano_ed)
    status(lote, "previas", 0.95, "Gerando prévia do começo do vídeo…")
    _previa_e_marcar(lote, "E1", cfg)
    if item.get("narracao"):     # 1.4.1: narração por cima (nada de pausas tiradas)
        status(lote, "revisao", 1.0, f"Narração encaixada nas cenas (~{item['duracao_estimada'] / 60:.1f} min). "
                                     "Confira o encaixe e aprove.")
        return
    if juntar:
        status(lote, "revisao", 1.0, f"{len(item['trechos'])} vídeos juntos, inteiros e na ordem (~{item['duracao_estimada'] / 60:.1f} min). "
                                     "Confira a ordem e aprove.")
        return
    if so_imagem:
        status(lote, "revisao", 1.0, f"Não achei fala nestes vídeos: montei {len(cenas)} cenas só com as imagens, na ordem "
                                     f"(~{item['duracao_estimada'] / 60:.1f} min). Para contar a história, use “Narração por cima”; para usar cada vídeo inteiro, troque o tipo para “Só juntar os vídeos”.")
        return
    status(lote, "revisao", 1.0, f"Roteiro com {len(cenas)} cenas (~{item['duracao_estimada'] / 60:.1f} min "
                                 f"depois de tirar as pausas). Revise e aprove.")


def recalcular(lote: str, plano: dict) -> dict:
    """Recalcula durações depois de uma edição feita na interface."""
    dados = ler(lote, "lote.json")
    cfg = cfg_do_lote(dados)
    videos_cam = {v["id"]: v["caminho"] for v in dados["videos"]}
    trs = {}
    for v in dados["videos"]:
        try:
            # só o cache: salvar a revisão nunca pode rodar o Whisper dentro do pedido (minutos com a tela parada)
            t = transcrever.em_cache(v["caminho"], cfg)
            if t:
                trs[v["id"]] = t
        except Exception:
            pass
    atual = ler(lote, "plano.json") or {}
    for k in ("sugestoes", "versao", "horas_camera"):      # a tela pode mandar o plano sem as chaves novas
        if k not in plano and k in atual:
            plano[k] = atual[k]
    itens = [plano["edicao"]] if plano.get("modo") == "edicao" else plano.get("cortes", [])
    por_id = {v["id"]: {"id": v["id"], "caminho": v["caminho"], "transcricao": trs[v["id"]]}
              for v in dados["videos"] if v["id"] in trs}
    from . import heuristica
    heuristica.marcar_neutros(list(por_id.values()), cfg)
    for c in itens:
        c["trechos"] = [t for t in c.get("trechos", []) if t.get("video") in videos_cam
                        and float(t.get("fim", 0)) > float(t.get("inicio", 0))]
        _completar(c, videos_cam, trs, cfg, rapido=True)   # na edição pela interface: só o que já está em cache
        if plano.get("modo") == "edicao":
            c["alerta_longo"] = False
            if c.get("narracao") and c.get("duracao_narracao"):   # 1.4.1: duração da linha do tempo da narração
                c["duracao_estimada"] = c["duracao_narracao"]
            if c.get("destino") in ("curto", "os_dois") and not c.get("narracao"):   # 1.6.1: cenas mudaram
                try:
                    from . import versao_curta
                    versao_curta.calcular(lote, c, cfg)
                except Exception as e:  # noqa: BLE001
                    log(lote, f"Versão curta: não deu para refazer ({e})")
        # trechos editados: o que bipar/esconder acompanha (palavras do cache, sem reprocessar). Se faltar a
        # transcrição de algum vídeo do corte, NÃO mexe: lote antigo segue no caminho antigo (privacidade do render)
        if any(t.get("video") not in por_id for t in c.get("trechos", [])):
            if int(plano.get("versao") or 1) >= 2:      # plano novo sem o cache: avisa na revisão
                aviso = ("A lista do que esconder (bipes e palavras) não foi refeita para o trecho editado: falta a "
                         "transcrição de um dos vídeos. Confira o corte antes de gerar.")
                if aviso not in (c.get("avisos") or []):
                    c.setdefault("avisos", []).append(aviso)
            continue
        try:
            from . import heuristica
            heuristica._ocultar(c, por_id, cfg)
            if plano.get("versao") or all(all(t.get("video") in por_id for t in x.get("trechos", [])) for x in itens):
                plano["versao"] = max(int(plano.get("versao") or 1), PLANO_VERSAO)
        except Exception as e:  # noqa: BLE001
            log(lote, f"Não deu para atualizar o que ocultar: {e}")
    if plano.get("modo") != "edicao":
        try:                        # par "Parte 1/2" revalidado na edição (fora da fila, ordem trocada)
            selecionar.anunciar_partes(plano.get("cortes", []), cfg)
        except Exception:  # noqa: BLE001
            pass
        registrar_decisoes(lote, plano, "revisao", dados)
    return plano


def ler_decisoes(limite: int | None = None) -> list:
    """Registros de dados/decisoes.jsonl (e do .1 antigo), do mais antigo ao mais novo. Linha inválida (gravação
    cortada) é pulada."""
    out = []
    for nome in ("decisoes.1.jsonl", "decisoes.jsonl"):
        try:
            texto = (config.DADOS / nome).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for linha in texto.splitlines():
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
    return out[-limite:] if limite else out


DECISOES_MAX_BYTES = 5 * 1024 * 1024     # passou disso: vira decisoes.1.jsonl (só um arquivo antigo é mantido)


def _trechos_simples(ts) -> list:
    return [[str(t.get("video")), round(float(t.get("inicio", 0)), 1), round(float(t.get("fim", 0)), 1)]
            for t in ts or []]


def registrar_decisoes(lote: str, plano: dict, evento: str, dados: dict | None = None) -> int:
    """Gabarito das decisões (dados/decisoes.jsonl, um JSON por linha): para cada corte do lote, quem sugeriu, a
    nota, se foi aprovado/descartado/reserva, o gancho editado (de → para), se os trechos foram editados e se foi
    postado. Só o que já está no plano (nada de dados pessoais a mais). Só grava o corte que mudou desde o último
    registro (`_decisao` no corte). Falha ao registrar nunca bloqueia a revisão nem a geração. Devolve quantos."""
    try:
        linhas = []
        for c in plano.get("cortes", []) + plano.get("sugestoes", []):
            orig = c.get("sugestao_original") or {}
            estado = ("postado" if c.get("postado") else "descartado" if c.get("descartado")
                      else "aprovado" if c.get("aprovado") else "reserva" if c.get("reserva")
                      else "sugestao" if c.get("sugestao") else "descartado")
            gancho = c.get("titulo_gancho", "")
            editou_trechos = bool(orig.get("trechos")) and \
                _trechos_simples(orig.get("trechos")) != _trechos_simples(c.get("trechos"))
            reg = {"lote": lote, "corte": c.get("id"), "evento": evento,
                   "sugerido_por": c.get("sugerido_por") or (dados or {}).get("avaliador") or "",
                   "nota": c.get("forca"), "nota_revisor": (c.get("critica") or {}).get("nota"),
                   "longo": bool(c.get("longo")), "tipo_historia": c.get("tipo_historia") or "",
                   "estado": estado, "estado_sugerido": "aprovado" if orig.get("aprovado", True) else "reserva",
                   "gancho_de": orig.get("titulo_gancho", gancho), "gancho_para": gancho,
                   "gancho_editado": bool(orig) and orig.get("titulo_gancho", gancho) != gancho,
                   "trechos_editados": editou_trechos,
                   "trechos_de": _trechos_simples(orig.get("trechos")) if editou_trechos else None,
                   "trechos_para": _trechos_simples(c.get("trechos")) if editou_trechos else None,
                   "postado": bool(c.get("postado"))}
            assinatura = json.dumps({k: v for k, v in reg.items() if k != "evento"}, sort_keys=True, ensure_ascii=False)
            if evento != "gerar" and c.get("_decisao") == assinatura:      # só o que mudou
                continue
            c["_decisao"] = assinatura
            reg["quando"] = datetime.now().isoformat(timespec="seconds")
            linhas.append(json.dumps(reg, ensure_ascii=False))
        if not linhas:
            return 0
        arq = config.DADOS / "decisoes.jsonl"
        with config.trava(arq):
            try:
                if arq.exists() and arq.stat().st_size > DECISOES_MAX_BYTES:
                    os.replace(arq, arq.with_name("decisoes.1.jsonl"))
            except OSError:
                pass
            precisa_quebra = False
            try:                         # última gravação cortada (queda de energia): começa numa linha nova
                if arq.exists() and arq.stat().st_size:
                    with open(arq, "rb") as f:
                        f.seek(-1, os.SEEK_END)
                        precisa_quebra = f.read(1) != b"\n"
            except OSError:
                pass
            with open(arq, "a", encoding="utf-8") as f:
                f.write(("\n" if precisa_quebra else "") + "\n".join(linhas) + "\n")
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
        return len(linhas)
    except Exception as e:  # noqa: BLE001
        try:
            log(lote, f"Não deu para registrar as decisões ({e}). Seguindo.")
        except Exception:  # noqa: BLE001
            pass
        return 0


def gerar_previa(trechos: list, videos: dict, saida: Path, limite: float = 120) -> None:
    """Prévia leve (480 px, sem efeitos) só para a revisão."""
    saida.parent.mkdir(parents=True, exist_ok=True)
    entradas, filtros, acc = [], [], 0.0
    for t in trechos:
        if acc >= limite or t.get("video") not in videos:
            break
        i = len(entradas) // 6
        d = min(float(t["fim"]) - float(t["inicio"]), limite - acc)
        acc += d
        entradas += ["-ss", f"{float(t['inicio']):.2f}", "-t", f"{d:.2f}", "-i", videos[t["video"]]]
        filtros.append(f"[{i}:v]{midia.sdr_do_arquivo(videos[t['video']])}fps=24,"
                       f"scale=480:480:force_original_aspect_ratio=decrease,"
                       f"pad=480:480:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS-STARTPTS[v{i}];"
                       f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]")
    n = len(entradas) // 6
    if not n:
        raise RuntimeError("Sem trechos para a prévia.")
    filtros.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]")
    midia.rodar([midia.FFMPEG, "-v", "error", "-y"] + entradas +
                ["-filter_complex", ";".join(filtros), "-map", "[v]", "-map", "[a]",
                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-c:a", "aac", "-b:a", "96k",
                 "-movflags", "+faststart", str(saida)])


# ---------- etapa 2: renderizar ----------
def _tempo(s: float) -> str:
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _preparar_copia_leve(item: dict, videos: dict, max_trecho: float = 300.0) -> None:
    """1.6.1 (L2): a cópia leve (720p) de cada vídeo usado no corte, cobrindo todos os pedaços dele, para as
    leituras de rostos e placas (prévia e render) lerem a cópia em vez do 4K. O vídeo final sai do original."""
    try:
        from . import copia_leve
        faixas: dict = {}
        for t in item.get("trechos") or []:
            cam = videos.get(t.get("video"))
            if cam:
                a, b = faixas.get(cam, (float(t["inicio"]), float(t["fim"])))
                faixas[cam] = (min(a, float(t["inicio"])), max(b, float(t["fim"])))
        for cam, (a, b) in faixas.items():
            if b - a <= max_trecho:
                copia_leve.preparar(cam, a, b)
    except Exception:  # noqa: BLE001  (sem cópia: lê o original, como antes)
        pass


CHAVES_CURTA = ("arquivo_curto", "duracao_curta", "formato_curto")   # 1.6.1: a versão curta de "os dois"


def _apagar_pronto(prontos: Path, arq: Path, manter=()) -> None:
    """Apaga um vídeo pronto (e a miniatura/legenda dele) só se estiver na pasta prontos do lote e não for um dos
    que vão ser gerados agora."""
    try:
        if arq.resolve().parent != prontos.resolve() or arq.suffix.lower() != ".mp4":
            return
        if any(arq.resolve() == Path(m).resolve() for m in manter):
            return
    except OSError:
        return
    for x in (arq, arq.with_suffix(".jpg"), arq.with_suffix(".srt")):
        try:
            x.unlink(missing_ok=True)
        except OSError:
            pass


def _tmp_de(saida: Path) -> Path:
    """1.6.3: nome temporário de um vídeo sendo gerado (….gerando.mp4, na mesma pasta: a troca é um rename)."""
    return saida.with_name(f"{saida.stem}.gerando{saida.suffix}")


def _apagar_tmp(saida: Path) -> None:
    t = _tmp_de(saida)
    # 1.6.3 (crítico): também os parciais do FFmpeg (….gerando.parcial*.mp4), que num 4K podem ter vários GB
    for x in (t, t.with_suffix(".srt"), *t.parent.glob(f"{t.stem}.parcial*")):
        try:
            x.unlink(missing_ok=True)
        except OSError:
            pass


def _instalar_pronto(gerado: Path, destino: Path, tentativas: int = 10, espera: float = 0.3) -> tuple:
    """1.6.3: põe o vídeo recém-gerado (nome temporário) no lugar do pronto, com a legenda .srt dele. Só é chamado
    quando a geração DEU CERTO, então o vídeo antigo só some se houver um novo. No Windows, o antigo aberto no
    player dá PermissionError: tenta de novo algumas vezes; se não der, salva como …_v2.mp4 (e, no último caso,
    deixa o temporário) e avisa. Devolve (caminho final, aviso ou None)."""
    gerado, destino = Path(gerado), Path(destino)
    if gerado == destino:
        return destino, None
    srt_novo = gerado.with_suffix(".srt")

    def mover(alvo: Path) -> None:
        os.replace(gerado, alvo)
        try:
            if srt_novo.is_file():
                os.replace(srt_novo, alvo.with_suffix(".srt"))
            else:
                alvo.with_suffix(".srt").unlink(missing_ok=True)    # legenda da versão antiga não vale mais
        except OSError:
            pass
    for k in range(max(1, tentativas)):
        try:
            mover(destino)
            return destino, None
        except PermissionError:
            if k + 1 < tentativas:
                time.sleep(espera)
    for n in range(2, 50):
        alt = destino.with_name(f"{destino.stem}_v{n}{destino.suffix}")
        if alt.exists():
            continue
        try:
            mover(alt)
            return alt, (f"O vídeo antigo estava aberto em outro programa: o novo foi salvo como {alt.name}.")
        except PermissionError:
            continue
    return gerado, (f"Não consegui trocar o vídeo antigo (aberto em outro programa): o novo ficou salvo como "
                    f"{gerado.name}.")


def _apagar_versao_anterior(prontos: Path, velho: Path, saida: Path) -> None:
    """Versão anterior DESTE item com outro nome (título ou horário mudou): sai da pasta. 1.6.3: só depois que a
    nova deu certo (se a nova falhar, a antiga continua pronta)."""
    try:
        dentro = velho.resolve().parent == prontos.resolve()
    except OSError:
        dentro = False
    if dentro and velho.suffix.lower() == ".mp4" and velho.resolve() != saida.resolve():
        for arq in (velho, velho.with_suffix(".jpg"), velho.with_suffix(".srt"),
                    velho.with_name(f"{velho.stem}_miniatura.jpg")):
            try:
                arq.unlink(missing_ok=True)
            except OSError:   # aberto no player: fica (o plano passa a apontar para o novo)
                pass


def renderizar(lote: str, ids: list | None = None) -> None:
    from . import critico, placa_video
    from . import renderizar as rend
    dados = ler(lote, "lote.json")
    cfg = cfg_do_lote(dados)
    plano = ler(lote, "plano.json")
    try:     # selo da série congelado por lote (dia da gravação; o mesmo em todo render deste lote)
        texto_serie = serie_do_lote(lote, congelar=True, cfg=cfg)
        dados = ler(lote, "lote.json")
        cfg["data_gravacao"] = dados.get("dia") or dados.get("data_gravacao") or cfg.get("data_gravacao")
        if texto_serie is not None:
            cfg["selo_serie_lote"] = texto_serie
    except Exception as e:  # noqa: BLE001  (o selo é extra: o render segue com o cálculo do dia da gravação)
        log(lote, f"Série do canal: selo não congelado ({e})")
    videos = {v["id"]: v["caminho"] for v in dados["videos"]}
    trs = {v["id"]: transcrever.transcrever(v["caminho"], cfg) for v in dados["videos"]}
    prontos = pasta(lote) / "prontos"
    prontos.mkdir(exist_ok=True)
    edicao = plano.get("modo") == "edicao"
    if edicao and not (plano.get("edicao") or {}).get("trechos"):      # 1.7.7: roteiro vazio (lotes de antes): diz o que fazer
        motivo = "O roteiro está vazio: o app não achou fala nos vídeos. Em “Ajustar e gerar de novo”, escolha “Só juntar os vídeos”."
        with config.trava(pasta(lote) / "plano.json"):      # com o motivo no item, a tela de erro mostra o "Ajustar e gerar de novo"
            atual = ler(lote, "plano.json") or plano
            atual["edicao"]["erro_render"] = motivo
            gravar(lote, "plano.json", atual)
        raise RuntimeError(motivo)
    if not edicao:
        registrar_decisoes(lote, plano, "gerar", dados)
    # 1.6.1: "+curta" = só a versão curta ("Gerar versão curta" do Publicar); a longa pronta é reaproveitada
    so_curta = bool(ids) and "+curta" in ids
    # 1.6.3 (A2): "+seguro" = modo seguro (tudo no processador, blocos menores, sem meme, emoji e efeitos de
    # imagem; a música, o bipe, a legenda e o desfoque de placas continuam)
    seguro = bool(ids) and "+seguro" in ids
    ids = [x for x in (ids or []) if x not in ("+curta", "+seguro")] or None
    if seguro:
        cfg["render_seguro"] = True
        os.environ[placa_video.ENV_SEGURO] = "1"   # o detector de placas (DirectML) também fica no processador
    else:
        os.environ.pop(placa_video.ENV_SEGURO, None)
    _marcar_modo_seguro(lote, seguro)        # a tela mostra "gerado no modo seguro" (lote.modo_seguro)
    todos = [plano["edicao"]] if edicao else [c for c in plano["cortes"] if c.get("aprovado")]
    itens = [c for c in todos if not ids or c["id"] in ids]
    if not itens:
        raise RuntimeError("Nenhum corte aprovado para renderizar.")
    _gravar_pedido_render(lote, [c["id"] for c in itens], so_curta, seguro)
    usar_tela = cfg.get("usar_tela_final", True) and not edicao
    # 1.6.3 (A2): a prévia já travou = avisa antes de começar; a placa nem é tentada (vai direto ao processador)
    # e a primeira trava da montagem já para o vídeo (em minutos, não em horas)
    # 1.6.3: a prévia travada vale só para o item dela (ele vai direto ao processador); a placa continua valendo
    # para os outros vídeos do lote (rend._travas_do_item lê o _previa_travou de cada um)
    travadas = [c for c in itens if c.get("previa_travou")]
    rend.zerar_travas()
    if seguro:
        log(lote, "Modo seguro: tudo no processador, blocos menores e sem meme, emoji e efeitos de imagem "
                  "(música, bipe, legenda e desfoque de placas continuam)")
    elif travadas:
        txt = (f"A prévia {'deste vídeo' if edicao else 'd' + nomes_itens(travadas)} travou. Se a montagem "
               f"travar também, ela para em poucos minutos; aí use “Gerar no modo seguro”.")
        log(lote, txt)
        evento("render", "A prévia travou", txt, lote, "erro")
        status(lote, "renderizando", 0.0, txt)
    falhas = []          # (id, motivo) dos cortes que não saíram
    mantidos: set = set()  # 1.6.3: falhou de novo, mas o vídeo de antes continua valendo (não conta como falha)
    feitos = []          # ids dos que saíram (a mensagem final diz quais ficaram prontos e quais faltaram)
    sem_curta = []       # 1.6.1: (id, motivo) quando só a versão curta ("+curta") não saiu
    for i, c in enumerate(itens):
        nome = (f"{rend.slug(c.get('titulo', 'video'))}_{c['id']}" if edicao else
                f"{(c.get('horario') or '').replace(':', 'h')}_{c['id']}_{rend.slug(c.get('titulo_gancho', ''))}".strip("_"))
        # 1.6.1: destino da edição. "curto" = só a versão de até 2min59; "os_dois" = …_youtube.mp4 e …_reels.mp4
        destino = c.get("destino") if edicao and c.get("versao_curta") else None
        nome_base = nome
        if destino == "curto":
            nome = f"{nome_base}_reels"
        elif destino == "os_dois":
            nome = f"{nome_base}_youtube"
        saida = prontos / f"{nome}.mp4"
        saida_curta = prontos / f"{nome_base}_reels.mp4"
        # 1.6.1: a versão curta de antes sai do item (e da pasta, se não for a que vai ser gerada agora): trocar
        # "os dois" por YouTube/curto não pode deixar um _reels.mp4 velho aparecendo em Prontos
        # 1.6.3: só depois que a nova der certo (falhou = a curta antiga continua no item e na pasta)
        velho_curto = str(c.get("arquivo_curto") or "").strip()
        curta_antiga = {k_: c[k_] for k_ in CHAVES_CURTA if k_ in c}
        for k_ in CHAVES_CURTA + ("erro_curta",):
            c.pop(k_, None)
        if destino == "curto":
            c.pop("inicios_trechos", None)        # capítulos são do vídeo longo (a curta não tem)
        manter_curta = {saida, saida_curta if destino == "os_dois" else saida}
        avisos_troca: list = []                   # 1.6.3: vídeo antigo aberto no player na hora da troca
        # só a curta: a longa pronta fica (com o nome …_youtube.mp4, renomeando a de antes se precisar)
        so_esta = so_curta and destino == "os_dois" and Path(str(c.get("arquivo") or "")).is_file() \
            and c.get("duracao_final")
        if so_esta and Path(c["arquivo"]).resolve() != saida.resolve():
            try:
                velho = Path(c["arquivo"])
                for de, para in ((velho, saida), (velho.with_suffix(".jpg"), saida.with_suffix(".jpg")),
                                 (velho.with_suffix(".srt"), saida.with_suffix(".srt"))):
                    if de.is_file():
                        os.replace(de, para)
                c["arquivo"] = str(saida)
            except OSError:
                so_esta = False                    # renomear falhou (aberto no player): gera as duas
        if so_esta:
            c["arquivo"] = str(saida)
            anterior = ""
        else:
            anterior = str(c.get("arquivo") or "").strip()
        # versão anterior DESTE corte (título ou horário mudou): exatamente o arquivo gravado no plano, nunca por
        # glob (o nome sem horário não tem "_" antes do id e, no Windows, o glob ignora maiúsculas e pegaria outro
        # corte). 1.6.3: apagada só depois que a nova deu certo (_apagar_versao_anterior, mais abaixo)

        def prog(p, msg, i=i):
            status(lote, "renderizando", (i + p * 0.9) / len(itens),
                   f"Vídeo {i + 1} de {len(itens)}: {msg}")
        if not edicao:
            prog(0.0, "preparando a análise do vídeo")
            _preparar_copia_leve(c, videos)
        cfg_i = dict(cfg, _previa_travou=bool(c.get("previa_travou")) and not seguro)
        try:
            from . import musica_yt  # música escolhida na revisão (lote/corte) e "Cortar no ritmo" (1.5)
            from . import narracao   # 1.4.1: narração por cima (render próprio, memória baixa)

            finais: dict = {}

            def _um(curta: bool, saida_: Path, prog_) -> float:
                """Um render: a versão longa (o item) ou a curta (sem os pedaços que saem). Pedaço por pedaço.
                1.6.3: gera num nome temporário (….gerando.mp4) e só troca o pronto quando der certo."""
                from . import versao_curta
                tmp_ = _tmp_de(saida_)
                _apagar_tmp(saida_)
                if edicao and narracao.ativa(lote):
                    alvo_ = dict(c) if curta and destino == "os_dois" else c
                    d_ = narracao.renderizar(lote, alvo_, musica_yt.cfg_do_corte(cfg_i, alvo_, plano),
                                             pasta(lote) / "trabalho" / c["id"], tmp_, prog_, curta=curta)
                    gerado_ = tmp_
                else:
                    alvo_ = versao_curta.para_vertical(versao_curta.item_curto(c, c.get("versao_curta") or {})) \
                        if curta else c
                    if curta:                        # 16:9 vira 9:16 na versão curta (Prontos mostra no formato certo)
                        c["formato_curto"] = alvo_.get("formato") or c.get("formato")
                    alvo_.pop("arquivo_gerado", None)  # o da longa (copiado para a curta) não é o desta geração
                    d_ = rend.renderizar_corte(alvo_, videos, trs, musica_yt.cfg_do_corte(cfg_i, alvo_, plano),
                                               pasta(lote) / "trabalho" / c["id"], tmp_, prog_)
                    gerado_ = Path(alvo_.pop("arquivo_gerado", None) or tmp_)
                    if curta and destino == "curto":  # o que o render anotou vale para o item (menos os capítulos)
                        for k_ in ("relatorio_render", "efeitos_usados", "placas_borradas", "modos_usados"):
                            if k_ in alvo_:
                                c[k_] = alvo_[k_]
                final_, aviso_ = _instalar_pronto(gerado_, saida_)
                if aviso_:
                    avisos_troca.append(aviso_)
                    log(lote, f"{c['id']}: {aviso_}")
                finais[saida_] = final_
                if not (curta and destino == "os_dois"):
                    c["arquivo_gerado"] = str(final_)
                return d_
            dur = c["duracao_final"] if so_esta else _um(destino == "curto", saida, prog)
            if destino == "os_dois":
                try:
                    c["duracao_curta"] = _um(True, saida_curta, lambda p_, m_, i=i: status(
                        lote, "renderizando", (i + 0.9 + p_ * 0.05) / len(itens), f"Versão curta: {m_}"))
                    curta_final = finais.get(saida_curta, saida_curta)
                    c["arquivo_curto"] = str(curta_final)
                    if not _capa_edicao(c, videos, curta_final.with_suffix(".jpg"), curta=True, cfg=cfg):
                        _miniatura(curta_final, curta_final.with_suffix(".jpg"), 1.0)
                except Exception as e_c:   # noqa: BLE001
                    if so_esta:
                        raise              # só a curta foi pedida: o tratamento de baixo cuida
                    # 1.6.3 (A2): a longa já saiu (talvez depois de horas): fica pronta; só a curta fica com erro.
                    # A curta de antes (se existe) continua no item e na pasta
                    _apagar_tmp(saida_curta)
                    for k_ in CHAVES_CURTA:
                        c.pop(k_, None)
                    if curta_antiga.get("arquivo_curto") and Path(curta_antiga["arquivo_curto"]).is_file():
                        c.update(curta_antiga)
                        velho_curto = ""
                    motivo_c = _motivo_falha(c, videos, e_c)
                    c["erro_curta"] = motivo_c
                    sem_curta.append((c["id"], motivo_c))
                    log(lote, f"Versão curta de {c['id']} não foi gerada (a longa ficou pronta): {motivo_c} "
                              f"({type(e_c).__name__}: {str(e_c)[-300:]})")
        except Exception as e:   # noqa: BLE001  (um corte com problema não impede os outros)
            motivo = _motivo_falha(c, videos, e)
            # 1.6.3: o que falhou fica só no temporário; o pronto de antes (longa e curta) continua como estava
            _apagar_tmp(saida)
            if destino == "os_dois":
                _apagar_tmp(saida_curta)
            curta_ok = bool(curta_antiga.get("arquivo_curto")) and Path(curta_antiga["arquivo_curto"]).is_file()
            if so_esta:      # só a curta falhou: a longa continua pronta e o lote também (não conta como vídeo perdido)
                sem_curta.append((c["id"], motivo))
                log(lote, f"Versão curta de {c['id']} não foi gerada: {motivo} ({type(e).__name__}: {str(e)[-300:]})")
                with config.trava(pasta(lote) / "plano.json"):
                    atual = ler(lote, "plano.json")
                    alvo = _item(atual, c["id"])
                    if alvo is not None:
                        alvo["arquivo"] = c["arquivo"]
                        for k in CHAVES_CURTA:
                            if curta_ok and k in curta_antiga:
                                alvo[k] = curta_antiga[k]      # 1.6.3: a curta de antes continua pronta
                            else:
                                alvo.pop(k, None)
                        alvo["erro_curta"] = motivo      # o cartão da versão curta mostra e oferece tentar de novo
                        gravar(lote, "plano.json", atual)
                feitos.append(c["id"])
                continue
            falhas.append((c["id"], motivo))
            log(lote, f"Corte {c['id']} não foi gerado: {motivo} ({type(e).__name__}: {str(e)[-300:]})")
            with config.trava(pasta(lote) / "plano.json"):
                atual = ler(lote, "plano.json")
                alvo = _item(atual, c["id"])
                if alvo is not None:
                    # 1.6.3: havia um vídeo pronto (de uma geração anterior, talvez no modo seguro)? Ele continua:
                    # arquivo, duração, qualidade, descrição, relatorio_render e a curta ficam como estavam, e o
                    # erro_render vem com erro_render_mantido=True ("o vídeo de antes continua; a nova tentativa
                    # falhou"). Sem vídeo de antes: o item fica sem arquivo, como sempre (falho nunca parece pronto)
                    antigo = str(alvo.get("arquivo") or "").strip()
                    if antigo and Path(antigo).is_file():
                        mantidos.add(c["id"])
                        alvo["erro_render_mantido"] = True
                        alvo["erro_render_em"] = time.time()
                    else:
                        for k in ("arquivo", "duracao_final", "qualidade_final", "descricao_final") + CHAVES_CURTA:
                            alvo.pop(k, None)
                        alvo.pop("erro_render_mantido", None)
                        alvo.pop("erro_render_em", None)
                    alvo["erro_render"] = motivo
                    gravar(lote, "plano.json", atual)
            continue
        # 1.6.3: a nova versão deu certo: agora sim sai a de antes com outro nome (e a curta que não vale mais)
        if anterior:
            _apagar_versao_anterior(prontos, Path(anterior), Path(c.get("arquivo_gerado") or saida))
        if velho_curto:
            _apagar_pronto(prontos, Path(velho_curto),
                           manter=manter_curta | {Path(c.get("arquivo_curto") or saida)})
        if avisos_troca and isinstance(c.get("relatorio_render"), dict):
            rel_ = c["relatorio_render"]
            rel_["avisos"] = list(rel_.get("avisos") or []) + [a for a in avisos_troca
                                                                 if a not in (rel_.get("avisos") or [])]
        if so_esta:              # só a curta: a longa (e a qualidade, a descrição e os capítulos dela) ficam como estão
            with config.trava(pasta(lote) / "plano.json"):
                atual = ler(lote, "plano.json")
                alvo = _item(atual, c["id"])
                if alvo is not None:
                    alvo["arquivo"] = c["arquivo"]
                    for k in CHAVES_CURTA:
                        if k in c:
                            alvo[k] = c[k]
                    alvo.pop("erro_render", None)
                    alvo.pop("erro_render_mantido", None)
                    alvo.pop("erro_render_em", None)
                    alvo.pop("erro_curta", None)
                    gravar(lote, "plano.json", atual)
            feitos.append(c["id"])
            continue
        saida = Path(c.pop("arquivo_gerado", str(saida)))
        c["arquivo"], c["duracao_final"] = str(saida), dur
        rel = c.get("relatorio_render") or {}
        if rel:     # encoder, queda da placa e tempo de cada etapa (a tela mostra rel["linha"])
            log(lote, f"Corte {c['id']}: {rel.get('linha', '')} | encoder={rel.get('encoder')} "
                      f"queda={rel.get('queda') or '-'} etapas={rel.get('etapas')} "
                      f"volume={rel.get('lufs')} LUFS / {rel.get('pico_dbtp')} dBTP")
            for aviso in rel.get("avisos") or []:      # o que precisou ser refeito (meme estragado etc.)
                log(lote, f"Corte {c['id']}: {aviso}")
        if not (edicao and _capa_edicao(c, videos, saida.with_suffix(".jpg"), curta=destino == "curto", cfg=cfg)):
            _miniatura(saida, saida.with_suffix(".jpg"), 1.0)

        status(lote, "renderizando", (i + 0.95) / len(itens),
               f"Vídeo {i + 1} de {len(itens)}: conferindo a qualidade")
        c["qualidade_final"] = critico.avaliar(str(saida), cfg, dur,
                                               ignorar_final=rend.DUR_TELA_FINAL if usar_tela else 0.0)
        if not edicao and c.get("longo") and dur < 65:
            c["qualidade_final"]["tecnico"].append(f"Ficou com {dur:.0f} s: abaixo dos 65 s para monetizar no TikTok.")

        descricao = c.get("descricao", "")
        if edicao and destino != "curto":   # capítulos para a descrição do YouTube (a versão curta não tem)
            descricao = _com_capitulos(c, descricao, trs, cfg, dur)   # 1.6.2 (R2): regras do YouTube
            _thumbnail(c, videos, prontos / f"{nome}_miniatura.jpg", saida)
        from .voz_clone import descricao_com_aviso   # voz clonada no lote: aviso de IA na descrição (1.6)
        c["descricao_final"] = descricao_com_aviso(descricao, lote)
        with config.trava(pasta(lote) / "plano.json"):   # grava só o resultado (não desfaz edições paralelas)
            atual = ler(lote, "plano.json")
            alvo = _item(atual, c["id"])
            if alvo is not None:
                for k in ("arquivo", "duracao_final", "qualidade_final", "descricao_final", "modos_usados",
                          "inicios_trechos", "capitulos_aviso", "relatorio_render", "efeitos_usados", "placas_borradas") + CHAVES_CURTA:
                    if k in c:
                        alvo[k] = c[k]
                    elif k in CHAVES_CURTA or (k == "inicios_trechos" and destino == "curto"):
                        alvo.pop(k, None)     # 1.6.1: sem "os dois" não fica versão curta velha no plano
                if c.get("erro_curta"):
                    alvo["erro_curta"] = c["erro_curta"]      # 1.6.3: a longa saiu, a curta não
                else:
                    alvo.pop("erro_curta", None)
                alvo.pop("erro_render", None)
                alvo.pop("erro_render_mantido", None)
                alvo.pop("erro_render_em", None)
                alvo.pop("previa_travou", None)       # 1.6.3: saiu; o aviso da prévia não vale mais
                alvo.pop("previa_falha", None)
                gravar(lote, "plano.json", atual)
        feitos.append(c["id"])

    _agenda(lote, cfg)
    shutil.rmtree(pasta(lote) / "trabalho", ignore_errors=True)
    try:                                   # 1.6.1 (L2): as cópias leves deste lote já serviram
        from . import copia_leve
        copia_leve.limpar(list(videos.values()))
    except Exception:  # noqa: BLE001
        pass
    # 1.6.3: a nova tentativa que falhou num item com vídeo de antes não deixa o lote em erro: ele continua pronto
    aviso_mantido = ""
    if mantidos:
        aviso_mantido = (" A nova tentativa não deu certo em " + ("1 vídeo" if len(mantidos) == 1 else
                         f"{len(mantidos)} vídeos") + "; o de antes continua valendo.")
        falhas = [f for f in falhas if f[0] not in mantidos]
    ok = len(itens) - len(falhas)
    aviso_curta = " ".join(f"A versão curta não saiu: {_frase(m)}" for _cid, m in sem_curta)
    if not falhas:
        if mantidos and ok == len(mantidos):
            msg = (("O vídeo anterior continua valendo: a nova tentativa não deu certo." if len(mantidos) == 1 else
                    f"Os {len(mantidos)} vídeos anteriores continuam valendo: a nova tentativa não deu certo.")
                   + (f" {aviso_curta}" if aviso_curta else ""))
        elif aviso_curta:
            msg = aviso_curta + " O vídeo longo continua pronto." + aviso_mantido
        else:
            msg = f"{ok} vídeo(s) pronto(s) em {prontos}" + (f".{aviso_mantido}" if aviso_mantido else "")
        status(lote, "pronto", 1.0, msg[:900])
        return
    # 1.6.3: sem id interno (C1, E1) na tela: o corte pelo horário ("o corte das 18:00") ou "o vídeo"
    por_id = {c["id"]: c for c in itens}
    detalhe = " ".join(f"Faltou {nome_item(por_id.get(cid, {'id': cid}), edicao)}: {_frase(m, minuscula=True)}"
                       for cid, m in falhas)
    if ok == 0:          # o main() marca o lote com erro e mostra esta mensagem
        raise RuntimeError((f"O vídeo não foi gerado: {_frase(falhas[0][1])}" if edicao and len(falhas) == 1
                            else f"Nenhum vídeo foi gerado. {detalhe}")[:900])
    # 1.6.3 (A2): os que saíram ficam em Prontos; a mensagem diz quantos ficaram prontos e quais faltaram
    prontos_txt = f"{ok} de {len(itens)} vídeos prontos"
    status(lote, "pronto", 1.0, (f"{prontos_txt}. {detalhe}" + (f" {aviso_curta}" if aviso_curta else "")
                                 + aviso_mantido)[:900])


def _frase(motivo: str, minuscula: bool = False) -> str:
    """Motivo da falha para a mensagem do lote: sem a parte técnica entre parênteses e com ponto final."""
    import re as _re
    t = str(motivo or "").strip()
    m = _re.match(r"^(.+?)\s*\((.+)\)\s*$", t, _re.S)
    if m and len(m.group(1)) > 6:
        t = m.group(1).strip()
    t = (t[:1].lower() if minuscula else t[:1].upper()) + t[1:]
    return t if t.endswith((".", "!", "?", "…")) else t + "."


def _marcar_modo_seguro(lote: str, seguro: bool) -> None:
    """1.6.3: grava no lote.json se a geração atual (ou a última) foi no modo seguro. A API devolve como
    `modo_seguro` (boolean) no resumo e no detalhe do lote. Nunca derruba o render."""
    try:
        with config.trava(pasta(lote) / "lote.json"):
            dados = ler(lote, "lote.json", {}) or {}
            if bool(dados.get("modo_seguro")) != bool(seguro):
                dados["modo_seguro"] = bool(seguro)
                gravar(lote, "lote.json", dados)
    except OSError:
        pass


def _com_capitulos(c: dict, descricao: str, trs: dict, cfg: dict, dur: float) -> str:
    """1.6.2 (R2): capítulos automáticos no fim da descrição (0:00 primeiro, 3+, 10 s cada; senão nenhum)."""
    from . import capitulos
    try:
        r = capitulos.montar(c, trs, cfg, duracao=dur)
        c["capitulos_aviso"] = r["aviso"] if r["ligado"] else None
        return capitulos.descricao_com_capitulos(descricao, r["validos"])
    except Exception:  # noqa: BLE001  (capítulo é extra: a descrição sai sem eles)
        return descricao


def _motivo_falha(c: dict, videos: dict, e: Exception) -> str:
    """Mensagem curta, em português simples, de por que o corte não saiu (qual trecho e por quê)."""
    for n, t in enumerate(c.get("trechos") or [], 1):
        vid = t.get("video")
        if vid not in videos or not Path(videos[vid]).exists():
            return f"trecho {n} usa o vídeo {vid}, que não foi encontrado"
        try:
            ini, fim = float(t["inicio"]), float(t["fim"])
            dur = midia.info(videos[vid]).duracao
        except Exception:   # noqa: BLE001
            return f"trecho {n} do {vid} não pôde ser lido (arquivo danificado ou tempos inválidos)"
        if dur and ini >= dur - 0.05:
            return f"trecho {n} do {vid} começa depois do fim do vídeo"
        if min(fim, dur or fim) - ini < 0.3:
            curto = f"{max(min(fim, dur or fim) - ini, 0):.2f}".replace(".", ",")
            return f"trecho {n} do {vid} fica fora do vídeo ou tem só {curto} s"
    texto = texto_falha(e)
    if "trav" in texto.lower():
        return texto
    return f"erro na montagem do vídeo ({texto[:160]})"


def _agenda(lote: str, cfg: dict) -> list:
    """agenda.csv/json com todos os vídeos prontos do lote (para a automação de postagem)."""
    plano = ler(lote, "plano.json")
    prontos = pasta(lote) / "prontos"
    itens = [plano["edicao"]] if plano.get("modo") == "edicao" else plano.get("cortes", [])
    agenda = []
    for c in sorted(itens, key=lambda c: c.get("horario") or "99"):
        if c.get("descartado"):
            continue
        arq = Path(c.get("arquivo") or "")
        if not c.get("arquivo") or not arq.exists():
            continue
        from .voz_clone import descricao_com_aviso
        descricao = descricao_com_aviso(c.get("descricao_final", c.get("descricao", "")), lote)
        from . import heuristica
        hashtags = c.get("hashtags", heuristica.hashtags_do_canal(cfg))     # as do canal do lote
        agenda.append({"horario": c.get("horario", ""), "arquivo": arq.name, "duracao_s": c.get("duracao_final"),
                       "titulo": c.get("titulo", c.get("titulo_gancho", "")), "descricao": descricao,
                       "hashtags": hashtags, "legenda_completa": f"{descricao}\n\n{hashtags}".strip(),
                       "postado": bool(c.get("postado")),
                       "postado_em": ",".join(k for k, v in (c.get("postado_em") or {}).items() if v)})
    campos = ["horario", "arquivo", "duracao_s", "titulo", "descricao", "hashtags", "legenda_completa", "postado",
              "postado_em"]
    with open(prontos / "agenda.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        w.writeheader()
        w.writerows(agenda)
    config.gravar_atomico(prontos / "agenda.json", json.dumps(agenda, ensure_ascii=False, indent=2))
    return agenda


def _miniatura(video: Path, saida: Path, t: float) -> None:
    try:
        midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video),
                     "-frames:v", "1", *midia.vf_com_sdr(video, "scale=540:-2"), "-q:v", "4", str(saida)])
    except RuntimeError:
        pass


def _capa_edicao(c: dict, videos: dict, saida: Path, curta: bool = False, cfg: dict | None = None) -> bool:
    """1.6.2: capa (.jpg) da edição num quadro forte do ORIGINAL (rosto, nítido, momento animado), sem legenda e com
    a cor SDR. curta=True: só os trechos que ficam na versão curta, recorte em pé. False = não deu (usa o de antes)."""
    try:
        from . import capa, versao_curta
        alvo = versao_curta.item_curto(c, c.get("versao_curta") or {}) if curta else c
        esc = capa.escolher(alvo, videos, cfg=cfg)
        if not esc:
            return False
        if not curta:
            c["_capa_escolhida"] = esc                 # a miniatura do YouTube usa o mesmo momento
        vertical = curta or c.get("formato") == "vertical"
        return capa.gravar(videos[esc["video"]], esc["t"], saida, vertical, esc.get("cx"))
    except Exception:  # noqa: BLE001  (capa é extra)
        return False


def _thumbnail(c: dict, videos: dict, saida: Path, pronto: Path | None = None) -> None:
    """Miniatura do YouTube em resolução cheia. 1.6.2: do ORIGINAL só o momento que a capa.escolher deu como seguro
    (fora das placas, dos desfoques e sem passageiro); senão um quadro do vídeo PRONTO (já borrado). Nunca mais o
    momento_thumbnail cru do original (podia mostrar placa ou rosto de passageiro sem o desfoque)."""
    esc = c.pop("_capa_escolhida", None)
    if esc and esc.get("video") in videos:
        try:
            from . import capa
            if capa.gravar(videos[esc["video"]], esc["t"], saida, c.get("formato") == "vertical", esc.get("cx"),
                           largura=None):
                return
        except Exception:  # noqa: BLE001
            pass
    if pronto is not None and Path(pronto).is_file():
        try:
            dur = float(c.get("duracao_final") or 0) or midia.info_duracao(str(pronto))
            midia.rodar([midia.FFMPEG, "-v", "error", "-y", "-ss", f"{max(min(dur / 3, dur - 0.5), 0):.2f}",
                         "-i", str(pronto), "-frames:v", "1", *midia.vf_com_sdr(pronto), "-q:v", "2", str(saida)],
                        timeout=90)
        except Exception:  # noqa: BLE001
            pass


def main():
    etapa, lote, extra = sys.argv[1], sys.argv[2], sys.argv[3:]
    import tempfile                       # Regra 0: temporários do processo de fundo na pasta do app (D:)
    _tmp = config.DADOS / "tmp"
    _tmp.mkdir(parents=True, exist_ok=True)
    for _v in ("TMP", "TEMP", "TMPDIR"):
        os.environ[_v] = str(_tmp)
    tempfile.tempdir = str(_tmp)
    from . import leve, midia
    acordado = midia.manter_acordado()       # o Windows não dorme no meio da análise/render (liberado no fim)
    if leve.baixar_prioridade():             # 1.6.1 (L3): modo PC leve
        log(lote, "Modo PC leve: prioridade baixa e metade dos núcleos")
    try:                                     # 1.6.1 (L2): cópias leves esquecidas (mais de 2 dias sem uso)
        from . import copia_leve
        copia_leve.limpar()
    except Exception:  # noqa: BLE001
        pass
    try:
        log(lote, f"Iniciando etapa {etapa} {' '.join(extra)}" + (" (PC não vai dormir até terminar)" if acordado else ""))
        etapa_st = "renderizando" if etapa == "renderizar" else "na_fila"
        if etapa == "renderizar":
            status(lote, "renderizando", 0.0, "Começando a renderização…")
        elif etapa == "analisar":
            status(lote, "na_fila", 0.01, "Começando…")
        pesada = etapa in ("analisar", "renderizar")
        # modo PC leve: uma tarefa pesada por vez (a outra espera aqui, com o processo vivo e o status explicando)
        with (leve.vez(lambda: status(lote, etapa_st, 0.0, MSG_ESPERA_LEVE)) if pesada
              else contextlib.nullcontext(False)) as esperou:
            if esperou:
                log(lote, "Modo PC leve: esperou a outra tarefa terminar")
                st = ler(lote, "status.json", {}) or {}
                if st:                       # o tempo esperando não entra na estimativa do que falta
                    st["inicio"] = st["desde"] = time.time()
                    gravar(lote, "status.json", st)
                status(lote, etapa_st, 0.01, "Começando…")
            if etapa == "analisar":
                analisar(lote)
            elif etapa == "renderizar":
                renderizar(lote, extra or None)
            elif etapa == "previa":
                _previa_e_marcar(lote, extra[0])
        log(lote, f"Etapa {etapa} concluída")
    except Exception as e:
        log(lote, traceback.format_exc())
        if etapa == "previa":
            with config.trava(pasta(lote) / "plano.json"):
                plano = ler(lote, "plano.json")
                alvo = _item(plano, extra[0]) if plano and extra else None
                if alvo is not None:
                    alvo["previa_estado"] = "erro"
                    gravar(lote, "plano.json", plano)
        else:
            status(lote, "erro", 0, f"Erro na etapa {etapa}", str(e))
        sys.exit(1)
    finally:
        midia.liberar_sono()


if __name__ == "__main__":
    main()
