"""Interface do Estúdio de Cortes. Rode com:  streamlit run app.py"""
import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st

from cortes_app import config, midia, pipeline, referencias, telafinal

st.set_page_config(page_title="Estúdio de Cortes", page_icon="✂️", layout="wide")
config.garantir_pastas()
cfg = config.carregar()

ETAPAS = {
    "na_fila": "⏳ Na fila", "baixando": "⬇️ Baixando", "transcrevendo": "📝 Transcrevendo",
    "escolhendo": "🧠 Escolhendo momentos", "criticando": "🧐 Crítico revisando", "previas": "🎞️ Gerando prévias",
    "revisao": "👀 Esperando você", "renderizando": "🎬 Renderizando", "pronto": "✅ Pronto", "erro": "❌ Erro",
}
ANDAMENTO = {"na_fila", "baixando", "transcrevendo", "escolhendo", "criticando", "previas", "renderizando"}
MODOS = {"auto": "Automático", "rosto": "Seguir rosto", "duplo": "Duas pessoas (empilhado)",
         "cinema": "Vídeo inteiro + fundo desfocado"}
VEREDITO = {"aprovar": ("🟢", "Crítico aprovou"), "ajustar": ("🟡", "Crítico ajustou os tempos"),
            "rejeitar": ("🔴", "Crítico sugere descartar")}
DICA_AVISO = {"Tela preta": "confira o trecho; se for transição da câmera/jogo, encurte o fim do trecho.",
              "Silêncio longo": "ligue “Tirar pausas” nos ajustes avançados e renderize de novo.",
              "Duração": "confira se o corte não ficou curto demais."}


# ---------------------------------------------------------------- utilidades
def abrir_pasta(p: Path):
    if os.name == "nt":
        os.startfile(p)  # noqa
    else:
        subprocess.Popen(["xdg-open", str(p)])


def todos_lotes():
    return sorted((p.name for p in config.LOTES.iterdir() if p.is_dir()), reverse=True) if config.LOTES.exists() else []


def quando(lote: str) -> str:
    try:
        dt = datetime.strptime(lote[:17], "%Y-%m-%d_%H%M%S")
    except ValueError:
        return lote
    hoje = datetime.now().date()
    dia = "Hoje" if dt.date() == hoje else "Ontem" if dt.date() == hoje - timedelta(days=1) else dt.strftime("%d/%m")
    return f"{dia} {dt:%H:%M}"


def info_lote(lote: str) -> dict:
    s = pipeline.ler(lote, "status.json", {}) or {}
    d = pipeline.ler(lote, "lote.json", {}) or {}
    nome = lote[18:].replace("_", " ") if len(lote) > 18 else ""
    return {"etapa": s.get("etapa"), "modo": d.get("modo", "cortes"), "nome": nome}


def rotulo_lote(lote: str) -> str:
    i = info_lote(lote)
    modo = "🎬 Edição" if i["modo"] == "edicao" else "✂️ Cortes"
    return f"{quando(lote)} · {modo} · {ETAPAS.get(i['etapa'], '?')}" + (f" · {i['nome']}" if i["nome"] else "")


def aguardando() -> int:
    return sum(1 for l in todos_lotes() if info_lote(l)["etapa"] == "revisao")


def mmss(s: float) -> str:
    return f"{int(s // 60)}:{int(s % 60):02d}"


# ================================================================ NOVO LOTE
def pagina_novo():
    st.title("➕ Novo lote")
    if not (cfg.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY")):
        st.info("Antes do primeiro lote, configure o acesso ao Claude em **⚙️ Configurações**.")
    modo = st.segmented_control("O que fazer com os vídeos?", ["cortes", "edicao"], default="cortes",
                                format_func={"cortes": "✂️ Cortes (TikTok, Reels, Shorts)",
                                             "edicao": "🎬 Edição completa (YouTube)"}.get) or "cortes"
    formato = "vertical"
    if modo == "edicao":
        formato = st.segmented_control("Formato do vídeo final", ["horizontal", "vertical"], default="horizontal",
                                       format_func={"horizontal": "Deitado 16:9", "vertical": "Em pé 9:16"}.get) \
            or "horizontal"
    st.markdown("##### Vídeos (pode misturar as formas)")
    pasta_pc = st.text_input("📁 Pasta ou arquivo no PC — o melhor para a GoPro (não copia nada)",
                             placeholder=r"C:\Users\voce\Videos\gravacoes_hoje")
    links = st.text_area("🔗 Links, um por linha (YouTube, TikTok, Instagram, Google Drive arquivo ou pasta)",
                         height=90, placeholder="https://drive.google.com/drive/folders/…")
    enviados = st.file_uploader("⬆️ Ou arraste os arquivos", type=["mp4", "mov", "mkv", "webm", "m4v"],
                                accept_multiple_files=True)
    refs = [r for r in referencias.listar() if r.get("guia")]
    if refs:
        escolhidas = st.multiselect("🎯 Referências de estilo", [r["id"] for r in refs],
                                    default=[r["id"] for r in refs if r.get("ativa")],
                                    format_func=lambda i: next(r["nome"] for r in refs if r["id"] == i))
    else:
        escolhidas = []
        st.caption("🎯 Nenhuma referência de estilo ainda — cadastre em **Referências** quando quiser.")
    nome = st.text_input("Nome do lote (opcional)", placeholder="ex.: corridas sexta")
    if st.button("🚀 Começar", type="primary", width="stretch"):
        lista_links = [l.strip() for l in links.splitlines() if l.strip()]
        arquivos = [pasta_pc.strip().strip('"')] if pasta_pc.strip() else []
        if arquivos and not Path(arquivos[0]).exists():
            st.error("Esse caminho não existe no PC.")
            return
        if not (lista_links or enviados or arquivos):
            st.error("Coloque pelo menos uma pasta, link ou arquivo.")
            return
        lote = pipeline.criar_lote(lista_links, arquivos,
                                   "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in nome.strip())[:30],
                                   modo=modo, formato=formato, refs=escolhidas)
        if enviados:
            dados = pipeline.ler(lote, "lote.json")
            for f in enviados:
                destino = pipeline.pasta(lote) / "entrada" / f.name
                with open(destino, "wb") as out:
                    for bloco in iter(lambda: f.read(8 * 1024 * 1024), b""):
                        out.write(bloco)
                dados["arquivos"].append(str(destino))
            pipeline.gravar(lote, "lote.json", dados)
        pipeline.iniciar_em_segundo_plano("analisar", lote)
        st.session_state["lote_aberto"] = lote
        st.switch_page(PAG_LOTES)


# ================================================================ LOTES
def resumo_cortes(plano: dict):
    cortes = plano["cortes"]
    aprov = [c for c in cortes if c.get("aprovado")]
    minimo = float(cfg.get("duracao_longa_min", 62))
    longos = [c for c in aprov if sum(t["fim"] - t["inicio"] for t in c["trechos"]) >= minimo]
    pedidos = int(cfg.get("cortes_longos", 2))
    usados = {c.get("horario") for c in aprov}
    livres = [h for h in cfg.get("horarios", []) if h not in usados]
    c1, c2, c3 = st.columns(3)
    c1.metric("Aprovados", f"{len(aprov)}/{len(cortes)}")
    c2.metric("Com mais de 1 min", f"{len(longos)}/{pedidos}", help="Regra de monetização do canal")
    c3.metric("Horários livres", ", ".join(livres) or "nenhum")
    if len(longos) < pedidos:
        st.warning(f"Faltam {pedidos - len(longos)} corte(s) com mais de 1 minuto para a regra de monetização.")
    b1, b2, _ = st.columns([1, 1, 2])
    if b1.button("✅ Aprovar todos"):
        for c in cortes:
            c["aprovado"] = True
            st.session_state[f"ap_{c['id']}"] = True
    if b2.button("🟢 Só os que o crítico aprovou"):
        for c in cortes:
            c["aprovado"] = (c.get("critica") or {}).get("veredito", "aprovar") != "rejeitar"
            st.session_state[f"ap_{c['id']}"] = c["aprovado"]


def cartao_corte(lote: str, c: dict, nomes_videos: dict):
    dur = sum(t["fim"] - t["inicio"] for t in c["trechos"])
    longo = " · ⏱️ +1 min" if dur >= cfg.get("duracao_longa_min", 62) else ""
    cr = c.get("critica") or {}
    cor, texto_cr = VEREDITO.get(cr.get("veredito"), ("⚪", "Sem crítica"))
    with st.container(border=True):
        col_v, col_f = st.columns([1, 2.4], gap="medium")
        previa = pipeline.pasta(lote) / "previas" / f"{c['id']}.mp4"
        with col_v:
            if previa.exists():
                st.video(str(previa))
            else:
                st.caption("Sem prévia.")
            if st.button("🔄 Atualizar prévia", key=f"pv_{c['id']}", width="stretch",
                         help="Gera de novo com o enquadramento e os tempos atuais (~15 s)."):
                with st.spinner("Gerando prévia…"):
                    pipeline.previa_real(lote, c)
                st.rerun()
        with col_f:
            topo1, topo2 = st.columns([3, 1])
            topo1.markdown(f"#### {c.get('horario', '')} · {c['titulo_gancho']}")
            st.session_state.setdefault(f"ap_{c['id']}", c.get("aprovado", True))
            c["aprovado"] = topo2.toggle("Aprovado", key=f"ap_{c['id']}")
            st.markdown(f"**Potencial: {c.get('forca', '–')}/100** · {mmss(dur)}{longo} · {cor} {texto_cr}",
                        help=f"Gancho {c.get('nota_gancho', '–')} · Arco {c.get('nota_arco', '–')} · "
                             f"Emoção {c.get('nota_emocao', '–')} · Entende sozinho {c.get('nota_autonomia', '–')}")
            st.caption(f"💡 {c.get('motivo', '')}" + "".join(f"  \n⚠️ {p}" for p in cr.get("problemas", [])
                                                             if p and "simula" not in p))
            opcoes = list(dict.fromkeys([c["titulo_gancho"]] + c.get("ganchos_alternativos", [])))
            escolhido = st.pills("Gancho na tela (escolha ou edite abaixo)", opcoes, default=c["titulo_gancho"],
                                 key=f"go_{c['id']}")
            if escolhido and escolhido != c["titulo_gancho"]:
                c["titulo_gancho"] = escolhido
                st.session_state[f"ti_{c['id']}"] = escolhido
            st.session_state.setdefault(f"ti_{c['id']}", c["titulo_gancho"])
            c["titulo_gancho"] = st.text_input("Texto do gancho", key=f"ti_{c['id']}", label_visibility="collapsed")
            c["descricao"] = st.text_area("Descrição do post", c["descricao"], key=f"de_{c['id']}", height=68)
            horarios = list(dict.fromkeys(cfg.get("horarios", []) + ([c.get("horario")] if c.get("horario") else [])))
            c["horario"] = st.selectbox("Horário de postagem", horarios,
                                        index=horarios.index(c["horario"]) if c.get("horario") in horarios else 0,
                                        key=f"ho_{c['id']}")
            with st.popover("⚙️ Ajustes avançados", width="stretch"):
                ajustes_avancados(c, c["id"], nomes_videos)


def ajustes_avancados(item: dict, chave: str, nomes_videos: dict, com_capitulo: bool = False):
    if item.get("formato", "vertical") == "vertical":
        item["modo"] = st.selectbox("Enquadramento", list(MODOS),
                                    index=list(MODOS).index(item["modo"]) if item.get("modo") in MODOS else 0,
                                    format_func=MODOS.get, key=f"mo_{chave}")
    item["tirar_pausas"] = st.toggle("Tirar pausas (cortes secos)", value=item.get("tirar_pausas", True),
                                     key=f"pa_{chave}")
    item["desfocar"] = st.toggle("Desfocar passageiros", value=item.get("desfocar", False), key=f"bl_{chave}",
                                 help="Desfoca todos os rostos menos o maior (o do Danilo). Desligue nas cenas encenadas.")
    st.caption("Trechos usados (tempos do vídeo original, em segundos). Adicione ou apague linhas se quiser.")
    linhas = [{"vídeo": t["video"], "arquivo": nomes_videos.get(t["video"], ""), "início": t["inicio"], "fim": t["fim"]}
              | ({"capítulo": t.get("capitulo", "")} if com_capitulo else {}) for t in item["trechos"]]
    ed = st.data_editor(linhas, key=f"tr_{chave}", num_rows="dynamic", width="stretch",
                        disabled=["arquivo"], column_config={"início": st.column_config.NumberColumn(format="%.2f s"),
                                                             "fim": st.column_config.NumberColumn(format="%.2f s")})
    item["trechos"] = [{"video": r["vídeo"], "inicio": float(r["início"]), "fim": float(r["fim"])}
                       | ({"capitulo": r.get("capítulo", "")} if com_capitulo else {})
                       for r in ed if r.get("vídeo") and r.get("fim") is not None and r.get("início") is not None
                       and float(r["fim"]) > float(r["início"])]


def revisao_edicao(lote: str, e: dict, nomes_videos: dict):
    dur = sum(t["fim"] - t["inicio"] for t in e["trechos"])
    with st.container(border=True):
        col_v, col_f = st.columns([1.3, 2], gap="medium")
        previa = pipeline.pasta(lote) / "previas" / f"{e['id']}.mp4"
        with col_v:
            if previa.exists():
                st.video(str(previa))
                st.caption("Prévia do primeiro minuto.")
            if st.button("🔄 Atualizar prévia", key="pv_ed", width="stretch"):
                with st.spinner("Gerando prévia…"):
                    pipeline.previa_real(lote, e, limite=60)
                st.rerun()
        with col_f:
            st.markdown(f"**{len(e['trechos'])} cenas · ~{dur / 60:.1f} min antes de tirar as pausas · "
                        f"{'deitado 16:9' if e.get('formato') == 'horizontal' else 'em pé 9:16'}**")
            opcoes = list(dict.fromkeys(e["titulos"]))
            esc = st.pills("Título (escolha ou edite abaixo)", opcoes, default=e.get("titulo"), key="ed_pills")
            if esc and esc != e.get("titulo"):
                e["titulo"] = esc
                st.session_state["ed_tit"] = esc
            st.session_state.setdefault("ed_tit", e.get("titulo", ""))
            e["titulo"] = st.text_input("Título", key="ed_tit", label_visibility="collapsed")
            e["descricao"] = st.text_area("Descrição (os capítulos entram sozinhos no fim)", e["descricao"], height=100)
            e["legendas"] = st.toggle("Legendas no vídeo", value=e.get("legendas", True), key="ed_leg")
            with st.popover("⚙️ Ajustes avançados e cenas", width="stretch"):
                ajustes_avancados(e, "ed", nomes_videos, com_capitulo=True)


def prontos(lote: str, plano: dict):
    pasta_p = pipeline.pasta(lote) / "prontos"
    agenda_p = pasta_p / "agenda.json"
    if not agenda_p.exists():
        return
    agenda = json.loads(agenda_p.read_text(encoding="utf-8"))
    edicao = plano.get("modo") == "edicao"
    itens = [plano["edicao"]] if edicao else [c for c in plano["cortes"] if c.get("aprovado")]
    por_arquivo = {Path(i.get("arquivo", "")).name: i for i in itens}
    topo1, topo2 = st.columns([3, 1])
    topo1.success(f"**{len(agenda)} vídeo(s) pronto(s).** "
                  + ("" if edicao else f"Poste o das {agenda[0]['horario']} primeiro. ")
                  + "A planilha `agenda.csv` com horários e legendas está na pasta.")
    if topo2.button("📁 Abrir pasta", width="stretch"):
        abrir_pasta(pasta_p)
    cols = st.columns(1 if edicao else 3)
    for i, a in enumerate(agenda):
        item = por_arquivo.get(a["arquivo"], {})
        q = item.get("qualidade", {}) or {}
        vis = q.get("visual") or {}
        with cols[i % len(cols)], st.container(border=True):
            nota = vis.get("nota")
            selo = "–" if nota is None else f"{'🟢' if nota >= 75 else '🟡' if nota >= 55 else '🔴'} {nota}"
            st.markdown(f"**{a['horario'] + ' · ' if a['horario'] else ''}{a['titulo']}**  \n"
                        f"{mmss(a['duracao_s'])} · qualidade visual {selo}")
            st.video(str(pasta_p / a["arquivo"]))
            for p in (q.get("tecnico") or []) + (vis.get("problemas") or []):
                dica = next((d for k, d in DICA_AVISO.items() if p.startswith(k)), "")
                st.warning(p + (f" → {dica}" if dica else ""))
            st.caption("Legenda do post (ícone de copiar no canto):")
            st.code(a["legenda_completa"], language=None, wrap_lines=True)
            if item:
                postado = st.checkbox("Já postei", value=item.get("postado", False), key=f"post_{lote}_{i}")
                if postado != item.get("postado", False):
                    item["postado"] = postado
                    pipeline.gravar(lote, "plano.json", plano)
            if edicao:
                mini = pasta_p / f"{Path(a['arquivo']).stem}_miniatura.jpg"
                if mini.exists():
                    st.image(str(mini), caption="Sugestão de quadro para a miniatura", width=420)


def pagina_lotes():
    st.title("📂 Lotes")
    lotes = todos_lotes()
    if not lotes:
        st.info("Nenhum lote ainda. Crie o primeiro em **➕ Novo lote**.")
        return
    ordem = sorted(lotes, key=lambda l: (info_lote(l)["etapa"] != "revisao", lotes.index(l)))
    padrao = st.session_state.get("lote_aberto", ordem[0])
    lote = st.selectbox("Lote", ordem, index=ordem.index(padrao) if padrao in ordem else 0, format_func=rotulo_lote)
    st.session_state["lote_aberto"] = lote

    @st.fragment(run_every=3)
    def painel_status():
        s = pipeline.ler(lote, "status.json", {}) or {}
        etapa = s.get("etapa", "?")
        if etapa in ANDAMENTO:
            st.subheader(ETAPAS.get(etapa, etapa))
            st.progress(min(max(s.get("progresso", 0), 0), 1), text=s.get("mensagem", ""))
            st.caption("Pode fechar esta janela: o trabalho continua no PC.")
        elif etapa == "erro":
            st.error(f"**{s.get('mensagem')}**\n\n{s.get('erro')}")
            with st.expander("Detalhes técnicos (log)"):
                lg = pipeline.pasta(lote) / "log.txt"
                st.code(lg.read_text(encoding="utf-8", errors="replace")[-4000:] if lg.exists() else "")
        chave = f"{lote}:{etapa}"
        if st.session_state.get("_etapa_vista") != chave:
            st.session_state["_etapa_vista"] = chave
            if etapa not in ANDAMENTO:
                st.rerun()

    painel_status()
    s = pipeline.ler(lote, "status.json", {}) or {}
    etapa = s.get("etapa")
    plano = pipeline.ler(lote, "plano.json")
    dados = pipeline.ler(lote, "lote.json", {}) or {}
    nomes_videos = {v["id"]: v["nome"] for v in dados.get("videos", [])}

    if etapa == "erro":
        c1, c2 = st.columns(2)
        if c1.button("🔁 Tentar a análise de novo"):
            pipeline.iniciar_em_segundo_plano("analisar", lote); st.rerun()
        if plano and c2.button("🔁 Tentar renderizar de novo"):
            pipeline.iniciar_em_segundo_plano("renderizar", lote); st.rerun()
    if not plano or etapa in ANDAMENTO:
        return

    if etapa == "pronto":
        prontos(lote, plano)
        area = st.expander("✏️ Ajustar e renderizar de novo")
    else:
        st.subheader("👀 Revise e aprove")
        area = st.container()

    with area:
        if plano.get("modo") == "edicao":
            revisao_edicao(lote, plano["edicao"], nomes_videos)
        else:
            resumo_cortes(plano)
            for c in plano["cortes"]:
                cartao_corte(lote, c, nomes_videos)
        # salvamento automático
        if json.dumps(plano, sort_keys=True) != json.dumps(pipeline.ler(lote, "plano.json"), sort_keys=True):
            pipeline.gravar(lote, "plano.json", plano)
            st.caption(f"💾 Salvo automaticamente às {datetime.now():%H:%M:%S}")
        confirmar = True
        if etapa == "pronto":
            confirmar = st.checkbox("Sim, quero substituir os vídeos prontos")
        rotulo = "🎬 Renderizar" + (" o vídeo" if plano.get("modo") == "edicao" else " os aprovados")
        if st.button(rotulo, type="primary", width="stretch", disabled=not confirmar):
            pipeline.gravar(lote, "plano.json", plano)
            pipeline.status(lote, "renderizando", 0, "Iniciando renderização")
            pipeline.iniciar_em_segundo_plano("renderizar", lote)
            st.rerun()


# ================================================================ REFERÊNCIAS
def pagina_referencias():
    st.title("🎯 Referências de estilo")
    st.write("Cole canais ou vídeos que vocês querem usar como modelo. O app baixa uma amostra, mede o ritmo, "
             "olha os quadros e o Claude escreve um **guia de estilo** que orienta os cortes, a edição e o crítico.")
    with st.form("nova_ref", clear_on_submit=True):
        nome_ref = st.text_input("Nome da referência", placeholder="ex.: Canal X de motorista")
        links_ref = st.text_area("Links (canal, perfil, playlist ou vídeos; um por linha)", height=90,
                                 placeholder="https://www.youtube.com/@canal\nhttps://www.tiktok.com/@perfil/video/…")
        if st.form_submit_button("🔍 Analisar referência", type="primary"):
            lista = [l.strip() for l in links_ref.splitlines() if l.strip()]
            if not (nome_ref and lista):
                st.error("Preencha o nome e pelo menos um link.")
            else:
                rid = referencias.criar(nome_ref, lista)
                referencias.iniciar_em_segundo_plano(rid)
                st.success("Análise iniciada. Leva alguns minutos.")

    @st.fragment(run_every=4)
    def lista_refs():
        refs = referencias.listar()
        if not refs:
            st.info("Nenhuma referência ainda. Cole o link de um canal que vocês admiram acima.")
        for r in refs:
            stt = r.get("status", {})
            with st.expander(f"{'🟢' if r.get('ativa') else '⚪'} {r['nome']} — {stt.get('mensagem', '')}"):
                if stt.get("etapa") == "erro":
                    st.error(stt.get("erro"))
                st.caption(r.get("resumo", ""))
                for v in r.get("videos", []):
                    st.caption(f"• {v['titulo'][:70]} — {mmss(v['duracao_total_s'] or 0)} · "
                               f"{v['cortes_por_minuto']} cortes/min · {v['palavras_por_minuto']} palavras/min")
                if r.get("guia"):
                    novo = st.text_area("Guia de estilo (pode editar)", r["guia"], height=300, key=f"g_{r['id']}")
                    c1, c2, c3 = st.columns(3)
                    ativa = c1.toggle("Usar por padrão nos lotes", value=r.get("ativa", True), key=f"at_{r['id']}")
                    if c2.button("💾 Salvar guia", key=f"sv_{r['id']}") or ativa != r.get("ativa"):
                        r["guia"], r["ativa"] = novo, ativa
                        referencias.salvar(r)
                    if c3.button("🔁 Analisar de novo", key=f"re_{r['id']}"):
                        referencias.iniciar_em_segundo_plano(r["id"])
    lista_refs()


# ================================================================ CONFIGURAÇÕES
def pagina_config():
    st.title("⚙️ Configurações")
    with st.form("cfg"):
        st.subheader("Acesso ao Claude")
        cfg["anthropic_api_key"] = st.text_input(
            "Chave da API da Anthropic (console.anthropic.com)", cfg.get("anthropic_api_key", ""), type="password",
            help="Deixe vazio se já fez `ant auth login` ou definiu ANTHROPIC_API_KEY no Windows.")
        c1, c2 = st.columns(2)
        cfg["critico_editorial"] = c1.toggle("Crítico revisa as sugestões", cfg.get("critico_editorial", True))
        cfg["critico_visual"] = c2.toggle("Crítico confere o vídeo final", cfg.get("critico_visual", True))

        st.subheader("Canal")
        c1, c2, c3 = st.columns(3)
        cfg["nome_canal"] = c1.text_input("Nome do canal", cfg["nome_canal"])
        cfg["arroba"] = c2.text_input("@ nas redes", cfg["arroba"])
        cfg["marca_dagua"] = c3.text_input("Marca d'água (vazio = sem)", cfg["marca_dagua"])
        cfg["hashtags"] = st.text_input("Hashtags padrão", cfg["hashtags"])
        cfg["cor_destaque"] = st.color_picker("Cor da palavra em destaque na legenda", cfg["cor_destaque"])

        st.subheader("Cortes")
        c1, c2, c3 = st.columns(3)
        cfg["cortes_por_lote"] = c1.number_input("Cortes por lote", 1, 20, int(cfg["cortes_por_lote"]))
        cfg["cortes_longos"] = c2.number_input("Quantos com mais de 1 min", 0, 20, int(cfg["cortes_longos"]))
        cfg["duracao_longa_min"] = c3.number_input("Conteúdo mínimo do corte longo (s)", 60.0, 180.0,
                                                   float(cfg["duracao_longa_min"]))
        cfg["horarios"] = [h.strip() for h in st.text_input("Horários de postagem (separados por vírgula)",
                                                            ", ".join(cfg["horarios"])).split(",") if h.strip()]
        st.subheader("Edição completa")
        c1, c2, c3 = st.columns(3)
        cfg["duracao_edicao_min"] = c1.number_input("Duração mínima (min)", 1, 120, int(cfg["duracao_edicao_min"]))
        cfg["duracao_edicao_max"] = c2.number_input("Duração máxima (min)", 1, 180, int(cfg["duracao_edicao_max"]))
        cfg["legendas_edicao"] = c3.toggle("Legendas no vídeo longo", cfg.get("legendas_edicao", True))

        st.subheader("Acabamento")
        c1, c2 = st.columns(2)
        cfg["tirar_pausas"] = c1.toggle("Tirar pausas (cortes secos)", cfg.get("tirar_pausas", True))
        cfg["limpar_audio"] = c2.toggle("Limpar o áudio do carro", cfg.get("limpar_audio", True))
        cfg["desfocar_padrao"] = c1.toggle("Desfocar passageiros por padrão", cfg["desfocar_padrao"])
        cfg["usar_tela_final"] = c2.toggle("Tela final (curte + segue)", cfg["usar_tela_final"])

        with st.expander("Avançado"):
            c1, c2 = st.columns(2)
            cfg["modelo_claude"] = c1.text_input("Modelo do Claude", cfg["modelo_claude"])
            niveis = ["low", "medium", "high", "xhigh"]
            cfg["esforco"] = c2.selectbox("Capricho da análise (mais = melhor e mais caro)", niveis,
                                          index=niveis.index(cfg.get("esforco", "high")),
                                          format_func={"low": "Econômico", "medium": "Equilibrado",
                                                       "high": "Caprichado (recomendado)", "xhigh": "Máximo"}.get)
            cfg["whisper_modelo"] = c1.selectbox("Transcrição", ["large-v3-turbo", "small"],
                                                 index=0 if cfg["whisper_modelo"] == "large-v3-turbo" else 1,
                                                 format_func={"large-v3-turbo": "Precisa (recomendada)",
                                                              "small": "Rápida"}.get)
            enc = ["auto", "h264_amf", "libx264"]
            cfg["encoder"] = c2.selectbox("Exportação", enc, index=enc.index(cfg.get("encoder", "auto")),
                                          format_func={"auto": "Automática (usa a placa de vídeo se der)",
                                                       "h264_amf": "Placa AMD (RX 6600)", "libx264": "Processador"}.get)
            st.caption(f"Exportação detectada neste PC: **{midia.escolher_encoder('auto')}**")
        if st.form_submit_button("💾 Salvar configurações", type="primary", width="stretch"):
            config.salvar(cfg)
            st.success("Configurações salvas.")

    st.subheader("Identidade visual")
    c1, c2, c3 = st.columns([1, 1, 1])
    av = c1.file_uploader("Foto de perfil (aparece na tela final)", type=["png", "jpg", "jpeg"])
    if av:
        (config.MARCA / "avatar.png").write_bytes(av.getvalue())
        c1.success("Foto salva.")
    tf = c2.file_uploader("Ou uma tela final pronta (PNG 1080x1920)", type=["png"])
    if tf:
        (config.MARCA / "tela_final.png").write_bytes(tf.getvalue())
        c2.success("Tela final salva.")
    if (config.MARCA / "tela_final.png").exists() and c2.button("Voltar para a tela final automática"):
        (config.MARCA / "tela_final.png").unlink()
    c3.image(str(telafinal.caminho_tela_final(cfg)), caption="Tela final atual", width=200)

    st.subheader("Regras do canal")
    st.caption("O Claude segue isto ao escolher, editar e criticar. Escreva como se explicasse para um editor.")
    regras = config.REGRAS.read_text(encoding="utf-8") if config.REGRAS.exists() else ""
    novas = st.text_area("Regras", regras, height=380, label_visibility="collapsed")
    if st.button("💾 Salvar regras"):
        config.REGRAS.write_text(novas, encoding="utf-8")
        st.success("Regras salvas.")


# ================================================================ NAVEGAÇÃO
n_rev = aguardando()
PAG_NOVO = st.Page(pagina_novo, title="Novo lote", icon="➕", default=True)
PAG_LOTES = st.Page(pagina_lotes, title=f"Lotes{f' ({n_rev} esperando você)' if n_rev else ''}", icon="📂",
                    url_path="lotes")
PAG_REFS = st.Page(pagina_referencias, title="Referências", icon="🎯", url_path="referencias")
PAG_CFG = st.Page(pagina_config, title="Configurações", icon="⚙️", url_path="configuracoes")
st.navigation([PAG_NOVO, PAG_LOTES, PAG_REFS, PAG_CFG], position="top").run()
