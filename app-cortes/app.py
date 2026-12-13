"""Interface do app de cortes e edição automática. Rode com:  streamlit run app.py"""
import json
import os
import subprocess
from pathlib import Path

import streamlit as st

from cortes_app import config, midia, pipeline, referencias, telafinal

st.set_page_config(page_title="Estúdio de Cortes", page_icon="✂️", layout="wide")
config.garantir_pastas()
cfg = config.carregar()

ETAPAS = {
    "na_fila": "⏳ Na fila", "baixando": "⬇️ Baixando", "transcrevendo": "📝 Transcrevendo",
    "escolhendo": "🧠 Escolhendo momentos", "criticando": "🧐 Crítico revisando", "previas": "🎞️ Gerando prévias",
    "revisao": "👀 Aguardando sua revisão", "renderizando": "🎬 Renderizando", "pronto": "✅ Pronto", "erro": "❌ Erro",
}
ANDAMENTO = {"na_fila", "baixando", "transcrevendo", "escolhendo", "criticando", "previas", "renderizando"}
MODOS = {"auto": "Automático", "rosto": "Seguir rosto", "duplo": "Duas pessoas (empilhado)",
         "cinema": "Vídeo inteiro + fundo desfocado"}
VEREDITO = {"aprovar": "🟢 aprovado pelo crítico", "ajustar": "🟡 crítico ajustou os tempos",
            "rejeitar": "🔴 crítico sugere descartar"}


def abrir_pasta(p: Path):
    if os.name == "nt":
        os.startfile(p)  # noqa
    else:
        subprocess.Popen(["xdg-open", str(p)])


def lotes():
    return sorted((p.name for p in config.LOTES.iterdir() if p.is_dir()), reverse=True) if config.LOTES.exists() else []


def selo_nota(n):
    if n is None:
        return "–"
    return f"{'🟢' if n >= 75 else '🟡' if n >= 55 else '🔴'} {n}"


pagina = st.sidebar.radio("Menu", ["➕ Novo lote", "📂 Lotes", "🎯 Referências", "⚙️ Configurações"])
st.sidebar.divider()
st.sidebar.caption(f"Canal: **{cfg.get('nome_canal')}** · {cfg.get('arroba')}")
if not (cfg.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY")):
    st.sidebar.warning("Configure a chave da API em ⚙️ Configurações (ou faça `ant auth login`).")

# ================================================================ NOVO LOTE
if pagina == "➕ Novo lote":
    st.title("➕ Novo lote")
    modo = st.radio("O que fazer com os vídeos?", ["cortes", "edicao"], horizontal=True,
                    format_func={"cortes": "✂️ Cortes (vídeos curtos para TikTok, Reels, Shorts)",
                                 "edicao": "🎬 Edição completa (vídeo longo para o YouTube)"}.get)
    formato = "vertical"
    if modo == "edicao":
        formato = st.radio("Formato do vídeo final", ["horizontal", "vertical"], horizontal=True,
                           format_func={"horizontal": "Deitado 16:9 (YouTube)", "vertical": "Em pé 9:16"}.get)
    st.write("Coloque os vídeos de **qualquer uma** das formas abaixo (pode misturar):")
    links = st.text_area("Links, um por linha: YouTube, TikTok, Instagram, Google Drive (arquivo ou pasta)",
                         height=100, placeholder="https://drive.google.com/drive/folders/…\nhttps://youtu.be/…")
    enviados = st.file_uploader("Ou arraste os arquivos aqui", type=["mp4", "mov", "mkv", "webm", "m4v"],
                                accept_multiple_files=True)
    pasta_pc = st.text_input("Ou o caminho de uma pasta/arquivo no PC (usa direto, sem copiar — melhor para a GoPro)",
                             placeholder=r"C:\Users\voce\Videos\gravacoes_hoje")
    refs = [r for r in referencias.listar() if r.get("guia")]
    escolhidas = st.multiselect("Referências de estilo para este lote", [r["id"] for r in refs],
                                default=[r["id"] for r in refs if r.get("ativa")],
                                format_func=lambda i: next(r["nome"] for r in refs if r["id"] == i),
                                help="Cadastre em 🎯 Referências.") if refs else []
    nome = st.text_input("Nome do lote (opcional)", placeholder="ex.: corridas_sexta")
    if st.button("🚀 Começar", type="primary"):
        lista_links = [l.strip() for l in links.splitlines() if l.strip()]
        arquivos = [pasta_pc.strip().strip('"')] if pasta_pc.strip() else []
        if arquivos and not Path(arquivos[0]).exists():
            st.error("Esse caminho não existe no PC.")
        elif not (lista_links or enviados or arquivos):
            st.error("Coloque pelo menos um link, arquivo ou pasta.")
        else:
            lote = pipeline.criar_lote(lista_links, arquivos, "".join(ch for ch in nome if ch.isalnum() or ch in "-_"),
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
            st.success(f"Lote **{lote}** iniciado! Acompanhe em 📂 Lotes. Pode fechar a janela que ele continua.")

# ================================================================ LOTES
elif pagina == "📂 Lotes":
    st.title("📂 Lotes")
    todos = lotes()
    if not todos:
        st.info("Nenhum lote ainda. Crie um em ➕ Novo lote.")
        st.stop()

    def rotulo(l):
        s = pipeline.ler(l, "status.json", {}) or {}
        d = pipeline.ler(l, "lote.json", {}) or {}
        return f"{l}  ·  {'🎬 edição' if d.get('modo') == 'edicao' else '✂️ cortes'}  ·  {ETAPAS.get(s.get('etapa'), '?')}"

    padrao = st.session_state.get("lote_aberto", todos[0])
    lote = st.selectbox("Lote", todos, index=todos.index(padrao) if padrao in todos else 0, format_func=rotulo)
    st.session_state["lote_aberto"] = lote

    @st.fragment(run_every=3)
    def painel_status():
        s = pipeline.ler(lote, "status.json", {}) or {}
        etapa = s.get("etapa", "?")
        st.subheader(ETAPAS.get(etapa, etapa))
        if etapa in ANDAMENTO:
            st.progress(min(max(s.get("progresso", 0), 0), 1), text=s.get("mensagem", ""))
        elif etapa == "erro":
            st.error(f"{s.get('mensagem')}\n\n{s.get('erro')}")
            with st.expander("Detalhes técnicos (log)"):
                lg = pipeline.pasta(lote) / "log.txt"
                st.code(lg.read_text(encoding="utf-8")[-4000:] if lg.exists() else "")
        else:
            st.caption(s.get("mensagem", ""))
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

    def editor_trechos(item, chave, com_capitulo=False):
        linhas = [{"vídeo": t["video"], "arquivo": nomes_videos.get(t["video"], ""), "início (s)": t["inicio"],
                   "fim (s)": t["fim"]} | ({"capítulo": t.get("capitulo", "")} if com_capitulo else {})
                  for t in item["trechos"]]
        ed = st.data_editor(linhas, key=chave, num_rows="dynamic", use_container_width=True, disabled=["arquivo"])
        item["trechos"] = [{"video": r["vídeo"], "inicio": float(r["início (s)"]), "fim": float(r["fim (s)"])}
                           | ({"capitulo": r.get("capítulo", "")} if com_capitulo else {})
                           for r in ed if r.get("vídeo") and r.get("fim (s)") is not None
                           and float(r["fim (s)"]) > float(r["início (s)"])]

    def opcoes_edicao(item, chave, cols):
        a, b, c = cols
        if item.get("formato", "vertical") == "vertical":
            item["modo"] = a.selectbox("Enquadramento", list(MODOS), index=list(MODOS).index(item.get("modo", "auto"))
                                       if item.get("modo") in MODOS else 0, format_func=MODOS.get, key=f"mo_{chave}")
        item["tirar_pausas"] = b.toggle("Tirar pausas", value=item.get("tirar_pausas", True), key=f"pa_{chave}")
        item["desfocar"] = c.toggle("Desfocar passageiros", value=item.get("desfocar", False), key=f"bl_{chave}",
                                    help="Desfoca os rostos de quem não é o Danilo (mantém o maior rosto).")

    # ---------- revisão: cortes
    if plano and plano.get("modo", "cortes") == "cortes" and etapa in ("revisao", "pronto", "erro"):
        st.divider()
        st.subheader("👀 Revisão dos cortes sugeridos")
        st.caption("Ajuste o que quiser, desligue os que não gostou e clique em **Renderizar aprovados**. "
                   "Tempos em segundos do vídeo original. Ordenados pelo horário de postagem.")
        for c in plano["cortes"]:
            dur = sum(t["fim"] - t["inicio"] for t in c["trechos"])
            longo = " · ⏱️ +1 min" if dur >= cfg.get("duracao_longa_min", 62) else ""
            cr = c.get("critica") or {}
            with st.expander(f"{'✅' if c.get('aprovado') else '⛔'} {c.get('horario', '')}  {c['titulo_gancho']}  "
                             f"({dur:.0f}s{longo} · nota {selo_nota(c.get('forca'))})", expanded=etapa == "revisao"):
                col_v, col_f = st.columns([1, 2])
                previa = pipeline.pasta(lote) / "previas" / f"{c['id']}.mp4"
                if previa.exists():
                    col_v.video(str(previa))
                col_v.caption(f"Gancho {c.get('nota_gancho', '–')} · Arco {c.get('nota_arco', '–')} · "
                              f"Emoção {c.get('nota_emocao', '–')} · Entende sozinho {c.get('nota_autonomia', '–')}")
                col_f.caption(f"💡 {c.get('motivo', '')}")
                if cr:
                    col_f.markdown(f"**{VEREDITO.get(cr.get('veredito'), '')}** (nota {selo_nota(cr.get('nota'))})"
                                   + "".join(f"\n- {p}" for p in cr.get("problemas", [])))
                c["aprovado"] = col_f.toggle("Aprovar este corte", value=c.get("aprovado", True), key=f"ap_{c['id']}")
                opcoes = [c["titulo_gancho"]] + [g for g in c.get("ganchos_alternativos", []) if g != c["titulo_gancho"]]
                escolha = col_f.radio("Gancho na tela", opcoes + ["✏️ escrever outro"], key=f"go_{c['id']}")
                c["titulo_gancho"] = (col_f.text_input("Seu gancho", c["titulo_gancho"], key=f"ti_{c['id']}")
                                      if escolha == "✏️ escrever outro" else escolha)
                c["descricao"] = col_f.text_area("Descrição do post", c["descricao"], key=f"de_{c['id']}", height=70)
                c["horario"] = col_f.text_input("Horário", c.get("horario", ""), key=f"ho_{c['id']}")
                opcoes_edicao(c, c["id"], col_f.columns(3))
                with col_f:
                    editor_trechos(c, f"tr_{c['id']}")

    # ---------- revisão: edição completa
    if plano and plano.get("modo") == "edicao" and etapa in ("revisao", "pronto", "erro"):
        e = plano["edicao"]
        st.divider()
        st.subheader("👀 Revisão do roteiro de edição")
        dur = sum(t["fim"] - t["inicio"] for t in e["trechos"])
        st.caption(f"{len(e['trechos'])} cenas · {dur / 60:.1f} min antes de tirar as pausas · formato {e['formato']}")
        tit = st.radio("Título", e["titulos"] + ["✏️ escrever outro"], key="ed_tit")
        e["titulo"] = st.text_input("Seu título", e.get("titulo", ""), key="ed_tit2") if tit.startswith("✏️") else tit
        e["descricao"] = st.text_area("Descrição (os capítulos entram sozinhos no fim)", e["descricao"], height=100)
        cols = st.columns(4)
        opcoes_edicao(e, "ed", cols[:3])
        e["legendas"] = cols[3].toggle("Legendas", value=e.get("legendas", True), key="ed_leg")
        editor_trechos(e, "ed_tr", com_capitulo=True)

    if plano and etapa in ("revisao", "pronto", "erro"):
        c1, c2 = st.columns(2)
        if c1.button("💾 Salvar alterações"):
            pipeline.gravar(lote, "plano.json", plano); st.success("Salvo.")
        if c2.button("🎬 Renderizar" + (" aprovados" if plano.get("modo", "cortes") == "cortes" else ""), type="primary"):
            pipeline.gravar(lote, "plano.json", plano)
            pipeline.status(lote, "renderizando", 0, "Iniciando renderização")
            pipeline.iniciar_em_segundo_plano("renderizar", lote)
            st.rerun()

    # ---------- prontos
    prontos = pipeline.pasta(lote) / "prontos"
    if etapa == "pronto" and prontos.exists():
        st.divider()
        st.subheader("✅ Prontos")
        if st.button("📁 Abrir pasta"):
            abrir_pasta(prontos)
        agenda_p = prontos / "agenda.json"
        agenda = json.loads(agenda_p.read_text(encoding="utf-8")) if agenda_p.exists() else []
        itens = [plano["edicao"]] if plano.get("modo") == "edicao" else [c for c in plano["cortes"] if c.get("aprovado")]
        qual = {Path(i.get("arquivo", "")).name: i.get("qualidade", {}) for i in itens}
        cols = st.columns(1 if plano.get("modo") == "edicao" else 3)
        for i, item in enumerate(agenda):
            with cols[i % len(cols)]:
                q = qual.get(item["arquivo"], {})
                vis = q.get("visual") or {}
                st.markdown(f"**{item['horario'] or item['titulo']}** · {item['duracao_s']:.0f}s · "
                            f"crítico visual {selo_nota(vis.get('nota'))}")
                st.video(str(prontos / item["arquivo"]))
                for p in (q.get("tecnico") or []) + (vis.get("problemas") or []):
                    st.warning(p)
                st.code(item["legenda_completa"], language=None)
                with open(prontos / item["arquivo"], "rb") as f:
                    st.download_button("⬇️ Baixar", f, file_name=item["arquivo"], key=f"dl_{i}")
        miniaturas = list(prontos.glob("*_miniatura.jpg"))
        if miniaturas:
            st.image(str(miniaturas[0]), caption="Sugestão de quadro para a miniatura", width=480)

# ================================================================ REFERÊNCIAS
elif pagina == "🎯 Referências":
    st.title("🎯 Referências de estilo")
    st.write("Cole canais ou vídeos que vocês querem usar como modelo. O app baixa uma amostra, mede o ritmo, "
             "olha os quadros e o Claude escreve um **guia de estilo** que passa a orientar os cortes, a edição "
             "e o crítico.")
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
        for r in referencias.listar():
            stt = r.get("status", {})
            with st.expander(f"{'🟢' if r.get('ativa') else '⚪'} {r['nome']} — {stt.get('mensagem', '')}"):
                if stt.get("etapa") == "erro":
                    st.error(stt.get("erro"))
                st.caption(r.get("resumo", ""))
                for v in r.get("videos", []):
                    st.caption(f"• {v['titulo'][:70]} — {v['duracao_total_s']}s · {v['cortes_por_minuto']} cortes/min · "
                               f"{v['palavras_por_minuto']} palavras/min")
                if r.get("guia"):
                    novo = st.text_area("Guia de estilo (pode editar)", r["guia"], height=300, key=f"g_{r['id']}")
                    c1, c2, c3 = st.columns(3)
                    ativa = c1.toggle("Usar por padrão nos lotes", value=r.get("ativa", True), key=f"at_{r['id']}")
                    if c2.button("💾 Salvar", key=f"sv_{r['id']}") or ativa != r.get("ativa"):
                        r["guia"], r["ativa"] = novo, ativa
                        referencias.salvar(r)
                    if c3.button("🔁 Analisar de novo", key=f"re_{r['id']}"):
                        referencias.iniciar_em_segundo_plano(r["id"])
    lista_refs()

# ================================================================ CONFIGURAÇÕES
else:
    st.title("⚙️ Configurações")
    with st.form("cfg"):
        st.subheader("Claude")
        cfg["anthropic_api_key"] = st.text_input(
            "Chave da API da Anthropic", cfg.get("anthropic_api_key", ""), type="password",
            help="Deixe vazio se já fez `ant auth login` ou definiu ANTHROPIC_API_KEY no Windows.")
        c1, c2, c3, c4 = st.columns(4)
        cfg["modelo_claude"] = c1.text_input("Modelo", cfg["modelo_claude"])
        cfg["esforco"] = c2.selectbox("Esforço (qualidade × custo)", ["low", "medium", "high", "xhigh"],
                                      index=["low", "medium", "high", "xhigh"].index(cfg.get("esforco", "high")))
        cfg["critico_editorial"] = c3.toggle("Crítico das sugestões", cfg.get("critico_editorial", True))
        cfg["critico_visual"] = c4.toggle("Crítico do vídeo final", cfg.get("critico_visual", True))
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
        c1, c2, c3, c4 = st.columns(4)
        cfg["tirar_pausas"] = c1.toggle("Tirar pausas (cortes secos)", cfg.get("tirar_pausas", True))
        cfg["limpar_audio"] = c2.toggle("Limpar áudio do carro", cfg.get("limpar_audio", True))
        cfg["desfocar_padrao"] = c3.toggle("Desfocar passageiros por padrão", cfg["desfocar_padrao"])
        cfg["usar_tela_final"] = c4.toggle("Tela final (curte + segue)", cfg["usar_tela_final"])
        c1, c2 = st.columns(2)
        cfg["whisper_modelo"] = c1.selectbox("Transcrição", ["large-v3-turbo", "small"],
                                             index=0 if cfg["whisper_modelo"] == "large-v3-turbo" else 1,
                                             format_func={"large-v3-turbo": "Precisa (recomendada)",
                                                          "small": "Rápida"}.get)
        enc_opcoes = ["auto", "h264_amf", "libx264"]
        cfg["encoder"] = c2.selectbox("Exportação", enc_opcoes, index=enc_opcoes.index(cfg.get("encoder", "auto")),
                                      format_func={"auto": "Automática (usa a placa de vídeo se der)",
                                                   "h264_amf": "Placa AMD (RX 6600)", "libx264": "Processador"}.get)
        if st.form_submit_button("💾 Salvar configurações", type="primary"):
            config.salvar(cfg)
            st.success("Configurações salvas.")
    st.caption(f"Exportação detectada neste PC: **{midia.escolher_encoder('auto')}**")

    st.subheader("Identidade visual")
    c1, c2 = st.columns(2)
    av = c1.file_uploader("Foto de perfil do canal (aparece na tela final)", type=["png", "jpg", "jpeg"])
    if av:
        (config.MARCA / "avatar.png").write_bytes(av.getvalue())
        c1.success("Foto salva.")
    tf = c2.file_uploader("Ou uma tela final pronta (PNG 1080x1920)", type=["png"])
    if tf:
        (config.MARCA / "tela_final.png").write_bytes(tf.getvalue())
        c2.success("Tela final salva.")
    if (config.MARCA / "tela_final.png").exists() and c2.button("Voltar para a tela final automática"):
        (config.MARCA / "tela_final.png").unlink()
    st.image(str(telafinal.caminho_tela_final(cfg)), caption="Tela final atual", width=270)

    st.subheader("Regras do canal (o Claude segue isto)")
    regras = config.REGRAS.read_text(encoding="utf-8") if config.REGRAS.exists() else ""
    novas = st.text_area("regras.md", regras, height=420)
    if st.button("💾 Salvar regras"):
        config.REGRAS.write_text(novas, encoding="utf-8")
        st.success("Regras salvas.")
