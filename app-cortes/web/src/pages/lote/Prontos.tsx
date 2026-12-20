import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, ChevronRight, Clock, Cpu, EyeOff, Split, History, RotateCcw, Send, ShieldCheck, SlidersHorizontal, Undo2 } from 'lucide-react'
import { api } from '../../api/client'
import { useToast } from '../../components/Toast'
import { BotaoAbrirPasta, caminhoNoLote } from '../../components/AbrirPasta'
import { Link } from 'react-router-dom'
import type { Lote, Pronto } from '../../api/types'
import { BotaoMp3 } from '../../components/Musica'
import { Botao, BotaoCopiar, Cartao, Interruptor, Selo, corNota } from '../../components/ui'
import { Video } from '../../components/Midia'
import { ChecksRedes, redesDe, resumoPostagem, useMarcarRede } from '../../components/Postagem'
import { useApp } from '../../lib/contexto'
import { agoraHHMM, cx, diaDePostar, diaISO, mmss, semIdsInternos, situacaoHorario, textoHorario } from '../../lib/formato'
import { linkPublicar } from '../../lib/publicar'
import { AvisoCurtaFalhou, BotaoTentarCurta } from './VersaoCurta'
import { SeloAprovadoPeloApp } from '../../components/FilaNoite'
import { DICA_MODO_SEGURO, FORA_NO_SEGURO, LINHA_MODO_SEGURO, falhaDeTrava, seguroAjuda } from './modoSeguro'

const DICA: [string, string][] = [
  ['Tela preta', 'Confira o trecho; se for transição da câmera, encurte o fim.'],
  ['Silêncio longo', 'Ligue “Tirar pausas” nos ajustes do corte e gere de novo.'],
  ['Duração', 'Confira se o corte não ficou curto demais.'],
  ['Rosto cortado', 'Troque o enquadramento para “Vídeo inteiro com fundo desfocado”.'],
]
const dicaDe = (p: string) => DICA.find(([k]) => p.startsWith(k))?.[1]

/** Ordem de postagem (por horário) e qual é o próximo a postar. */
export function ordemDePostagem(lote: Lote, redesPadrao: (p: Pronto) => string[]) {
  const lista = [...lote.prontos].sort((a, b) => (a.horario || '99').localeCompare(b.horario || '99'))
  const falta = (p: Pronto) => {
    const redes = redesPadrao(p)
    const em = p.postado_em ?? {}
    return p.postado || p.descartado ? false : redes.some((r) => !em[r])
  }
  const pendentes = lista.filter(falta)
  const hoje = diaDePostar(lote) === diaISO()
  const agora = agoraHHMM()
  const proximo = (hoje ? pendentes.find((p) => (p.horario || '99') >= agora) : undefined) ?? pendentes[0]
  return { lista, proximo, pendentes }
}

function LinhaPronto({ lote, p, proximo, aoMudar, aoRefazer, refazendo, aoTentar, aoSeguro }: {
  lote: Lote; p: Pronto; proximo: boolean; aoMudar: (p: Pronto) => void
  /** 1.6.3: gera de novo só este item, do jeito normal (com memes e efeitos) */
  aoRefazer?: (id: string) => void
  /** id do item sendo pedido agora ("seguro:<id>" no modo seguro) */
  refazendo?: string | null
  /** 1.6.3: a nova tentativa falhou e o vídeo de antes ficou: "Tentar de novo" e "Gerar no modo seguro" só deste item */
  aoTentar?: (id: string) => void
  aoSeguro?: (id: string) => void
}) {
  const { config } = useApp()
  const toast = useToast()
  const [descartando, setDescartando] = useState(false)
  async function descartar(v: boolean) {
    setDescartando(true)
    aoMudar({ ...p, descartado: v })
    try {
      await api.editarCorte(lote.id, p.item_id, { descartado: v, ...(p.versao === 'curta' ? { versao: 'curta' as const } : {}) })
      if (v) toast.info('Tirado da fila de postagem.')
    } catch (e) {
      aoMudar({ ...p, descartado: !v })
      toast.erro(e)
    } finally {
      setDescartando(false)
    }
  }
  const { marcar, salvando } = useMarcarRede()
  const horizontal = (p.formato ?? lote.formato) === 'horizontal'
  const avisos = [...(p.qualidade.tecnico ?? []), ...(p.qualidade.visual?.problemas ?? [])]
  const nota = p.qualidade.visual?.nota
  const redes = redesDe(p.postado_em, lote.modo, config)
  const em = p.postado_em ?? Object.fromEntries(redes.map((r) => [r, p.postado]))
  const { feitas, total } = resumoPostagem(redes, em)
  // hashtags do próprio corte (o modo sem IA gera por corte); sem elas, as do canal
  const tags = p.hashtags?.trim() || config?.hashtags || ''
  const legenda = p.legenda_completa || [p.titulo, p.descricao, tags].filter(Boolean).join('\n\n')
  const situacao = feitas === total || p.descartado ? 'futuro' : situacaoHorario(diaDePostar(lote), p.horario)
  // 1.4.0: "Feito com a placa de vídeo (AMD) · 4 min" (o motor guarda no corte do plano)
  const item = lote.plano?.modo === 'cortes' ? lote.plano.cortes.find((c) => c.id === p.item_id) : lote.plano?.modo === 'edicao' ? lote.plano.edicao : undefined
  const linhaRender = item?.relatorio_render?.linha
  // 1.6.3: feito no modo seguro: diz o que ficou de fora e oferece refazer com tudo (a versão curta é do mesmo item)
  const feitoSeguro = !!item?.relatorio_render?.seguro && p.versao !== 'curta'
  // 1.6.3: a nova tentativa não deu certo e este é o vídeo de antes (continua valendo). A curta tem o seu próprio erro.
  const motivoMantido = p.versao === 'curta'
    ? (item && 'erro_curta' in item ? item.erro_curta : undefined)
    : item?.erro_render_mantido ? item.erro_render : undefined

  return (
    <Cartao id={p.versao === 'curta' ? `pronto-${p.item_id}-curta` : `pronto-${p.item_id}`} className={cx('flex scroll-mt-20 items-start gap-5 p-4', proximo && 'border-primario-borda/70 shadow-[0_0_0_1px_rgb(var(--primario-borda)/.35)]')}>
      {/* "não vou postar": só o vídeo fica apagado; o texto continua legível */}
      <div className={cx('shrink-0 overflow-hidden rounded-xl bg-black', horizontal ? 'w-[300px] xl:w-[340px]' : 'w-[132px] xl:w-[140px]', p.descartado && 'opacity-50')}>
        <Video src={p.url} poster={p.miniatura_url} controls preload="none"
          className={cx('w-full', horizontal ? 'aspect-video' : 'aspect-[9/16]')} textoSem="" />
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex flex-wrap items-center gap-2 text-[13px] text-texto2">
          {p.descartado ? <Selo>Não vai ser postado</Selo> : p.horario && (
            <span className={cx('flex items-center gap-1.5 rounded-lg px-2 py-1 font-semibold',
              proximo && situacao === 'futuro' ? 'bg-info/10 text-info' : situacao !== 'futuro' ? 'bg-painel2 text-texto2' : 'bg-painel2 text-texto')}>
              {situacao === 'futuro' ? <Clock className="h-3.5 w-3.5" /> : <History className="h-3.5 w-3.5" />}
              {proximo && situacao === 'futuro' ? `Próximo: ${p.horario}` : textoHorario(diaDePostar(lote), p.horario)}
            </span>
          )}
          <span className="num">{mmss(p.duracao)}</span>
          {p.aprovado_pelo_app && <SeloAprovadoPeloApp />}
          {p.versao && <Selo cor={p.versao === 'curta' ? 'verde' : 'cinza'}>{p.versao === 'curta' ? 'Versão curta · Reels, TikTok e Shorts' : 'Versão longa · YouTube'}</Selo>}
          {nota != null && (
            <span className="num flex items-center gap-1 whitespace-nowrap" title={`Qualidade visual ${nota}/100 (o revisor confere os quadros do vídeo final)`}>
              <span className="h-2 w-2 rounded-full" style={{ background: corNota(nota) }} />qualidade {nota}
            </span>
          )}
          {item && 'parte' in item && item.parte && (
            <Selo cor="violeta" icone={Split} titulo={`O vídeo mostra “PARTE ${item.parte.n}” no começo. Poste a Parte 1 antes da Parte 2.`}>Parte {item.parte.n}/{item.parte.de}</Selo>
          )}
          {/* no modo seguro a faixa abaixo já diz como foi feito */}
          {linhaRender && !feitoSeguro && (
            <span className="flex items-center gap-1 whitespace-nowrap text-texto3" title="Como o vídeo foi feito neste PC">
              <Cpu className="h-3.5 w-3.5" aria-hidden />{linhaRender}
            </span>
          )}
          <span className="ml-auto">
            {feitas === total ? <Selo cor="verde">Postado em todas</Selo>
              : feitas > 0 ? <Selo icone={Send}>Postado em {feitas} de {total}</Selo> : null}
          </span>
        </div>

        <h3 className="mt-2 text-[16px] font-semibold leading-6">{p.titulo}</h3>

        <div className="mt-2 max-w-[720px] rounded-lg border border-linha bg-painel2/60 px-3 py-2 text-[13px] leading-5 text-texto2">
          {p.descricao.trim()
            ? <p className="line-clamp-3 whitespace-pre-line">{p.descricao}</p>
            : <p className="flex flex-wrap items-center gap-x-2 text-atencao"><AlertTriangle className="h-3.5 w-3.5" />Falta descrição.
                <Link to={linkPublicar({ lote: lote.id, item_id: p.item_id, versao: p.versao })} className="-my-1.5 inline-flex h-8 items-center rounded-md px-1 text-primario-claro hover:bg-painel3 hover:underline">Escrever em Publicar</Link></p>}
          {tags && <p className="mt-1 truncate text-texto2">{tags}</p>}
        </div>

        {feitoSeguro && (
          <div className="mt-2 flex max-w-[720px] flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg border border-info/25 bg-info/[0.06] py-1 pl-2.5 pr-1 text-[13px] leading-5">
            <span className="flex min-w-0 flex-1 items-center gap-1.5 text-texto">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-info" aria-hidden />
              Feito no modo seguro: {FORA_NO_SEGURO}.
            </span>
            {aoRefazer && !lote.originais_apagados && (
              <Botao tam="sm" variante="fantasma" icone={RotateCcw} className="shrink-0 text-texto" carregando={refazendo === p.item_id}
                disabled={!!refazendo && refazendo !== p.item_id}
                title="Gera este vídeo de novo do jeito normal, com memes e efeitos."
                onClick={() => aoRefazer(p.item_id)}>Gerar de novo com tudo</Botao>
            )}
          </div>
        )}

        {motivoMantido && (
          <AvisoMantido lote={lote} id={p.item_id} motivo={motivoMantido} curta={p.versao === 'curta'}
            // no modo seguro a faixa de cima já oferece "Gerar de novo com tudo": aqui não repete botões
            semAcoes={feitoSeguro && !!aoRefazer} aoTentar={aoTentar} aoSeguro={aoSeguro} tentando={refazendo} />
        )}

        {avisos.length > 0 && (
          <ul className="mt-2 max-w-[720px] space-y-1.5">
            {avisos.map((a) => (
              <li key={a} className="rounded-lg border border-atencao/25 bg-atencao/[0.06] px-2.5 py-1.5 text-[12px] leading-[18px]">
                <span className="flex gap-1.5 text-atencao"><AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />{a}</span>
                {dicaDe(a) && <span className="mt-0.5 block pl-[18px] text-texto2">{dicaDe(a)}</span>}
              </li>
            ))}
          </ul>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <BotaoCopiar tam="md" variante={proximo ? 'primario' : 'secundario'} texto={legenda} rotulo="Copiar tudo" />
          <BotaoCopiar tam="md" texto={p.titulo} rotulo="Título" />
          <BotaoCopiar tam="md" texto={[p.descricao, tags].filter(Boolean).join('\n\n')} rotulo="Descrição" />
          <span className="ml-auto flex items-center gap-1">
            <Link to={linkPublicar({ lote: lote.id, item_id: p.item_id, versao: p.versao })}
              className="flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto"><Send className="h-4 w-4" />Publicar</Link>
            {p.url && <BotaoAbrirPasta alvo="arquivo" lote={lote.id} caminho={caminhoNoLote(p.url, p.arquivo)} variante="fantasma" tam="md" />}
            <BotaoMp3 lote={lote.id} item={p.item_id} />
            {feitas < total && (
              <Botao variante="fantasma" tam="md" icone={p.descartado ? Undo2 : EyeOff} carregando={descartando} onClick={() => descartar(!p.descartado)}
                title={p.descartado ? 'Volta para a fila de postagem' : 'Tira este vídeo da fila de postagem (o arquivo continua na pasta)'}>
                {p.descartado ? 'Voltar para a fila' : 'Não vou postar'}
              </Botao>
            )}
          </span>
        </div>

        <div className="pt-3">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-linha pt-3">
            <span className="text-[13px] text-texto2">Já postei no:</span>
            <ChecksRedes redes={redes} postadoEm={em} salvando={salvando}
              mudar={(r, v) => marcar(lote.id, p.item_id, em, r, v, (novo) =>
                aoMudar({ ...p, postado_em: novo, postado: redes.every((x) => novo[x]) }))} />
          </div>
        </div>
      </div>
    </Cartao>
  )
}

export function Prontos({ lote, aoMudar, aoRefazer, refazendo, aoTentar, aoSeguro }: {
  lote: Lote; aoMudar: (lista: Pronto[]) => void
  /** 1.6.3: "Gerar de novo com tudo" nos vídeos feitos no modo seguro (gera só aquele item, do jeito normal) */
  aoRefazer?: (id: string) => void
  refazendo?: string | null
  /** 1.6.3: vídeo de antes mantido (a nova tentativa falhou): tentar de novo / modo seguro só deste item */
  aoTentar?: (id: string) => void
  aoSeguro?: (id: string) => void
}) {
  const { config } = useApp()
  const { lista, proximo } = ordemDePostagem(lote, (p) => redesDe(p.postado_em, lote.modo, config))
  const [verDescartados, setVerDescartados] = useState(false)
  const nDescartados = lista.filter((p) => p.descartado).length
  const visiveis = lista.filter((p) => verDescartados || !p.descartado)
  // abre já no próximo a postar (pelo relógio), quando ele não é o primeiro da lista
  const rolou = useRef(false)
  useEffect(() => {
    if (rolou.current || !proximo || lote.modo !== 'cortes' || proximo.item_id === lista[0]?.item_id) return
    rolou.current = true
    setTimeout(() => document.getElementById(`pronto-${proximo.item_id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 300)
  }, [proximo?.item_id]) // eslint-disable-line react-hooks/exhaustive-deps
  // 1.6.3: com uma versão curta de antes em Prontos, o aviso vai no cartão dela ("continua valendo"), não aqui em cima
  const erroCurta = lote.plano?.modo === 'edicao' && !curtaMantida(lote) ? lote.plano.edicao.erro_curta : undefined
  return (
    <div className="space-y-3">
      {erroCurta && <AvisoCurtaFalhou loteId={lote.id} motivo={erroCurta} />}
      {nDescartados > 0 && (
        <div className="flex justify-end">
          <label className="flex cursor-pointer items-center gap-2 text-[13px] text-texto2">
            <Interruptor ligado={verDescartados} mudar={setVerDescartados} ariaLabel={`Mostrar descartados (${nDescartados})`} />Mostrar descartados ({nDescartados})
          </label>
        </div>
      )}
      {visiveis.map((p) => (
        <LinhaPronto key={`${p.item_id}${p.versao ?? ''}`} lote={lote} p={p} proximo={!!proximo && p.item_id === proximo.item_id && lote.modo === 'cortes'}
          aoRefazer={aoRefazer} refazendo={refazendo} aoTentar={aoTentar} aoSeguro={aoSeguro}
          aoMudar={(novo) => aoMudar(lote.prontos.map((x) => (x.item_id === novo.item_id && x.versao === novo.versao ? novo : x)))} />
      ))}
    </div>
  )
}

/** Lista compacta dos vídeos que já ficaram prontos durante a renderização. */
export function ProntosChegando({ lote }: { lote: Lote }) {
  if (!lote.prontos.length) return null
  const lista = [...lote.prontos].sort((a, b) => (a.horario || '99').localeCompare(b.horario || '99'))
  return (
    <div className="mx-auto mt-5 max-w-3xl">
      <div className="mb-2 flex items-center gap-2 text-[13px] font-medium text-texto2">
        Já prontos <span className="num text-texto3">{lista.length}</span>
        <span className="font-normal text-texto3">· pode assistir enquanto os outros terminam</span>
      </div>
      <div className="flex flex-wrap gap-3">
        {lista.map((p) => (
          <div key={`${p.item_id}${p.versao ?? ''}`} className={cx('overflow-hidden rounded-xl border border-linha bg-painel', (p.formato ?? lote.formato) === 'horizontal' ? 'w-[320px]' : 'w-[140px]')}>
            <Video src={p.url} poster={p.miniatura_url} controls preload="none"
              className={cx('w-full bg-black', (p.formato ?? lote.formato) === 'horizontal' ? 'aspect-video' : 'aspect-[9/16]')} textoSem="" />
            <div className="px-2.5 py-2">
              <div className="flex items-center gap-1 text-[12px] text-texto2">{p.horario && <><Clock className="h-3 w-3" />{p.horario} · </>}<span className="num">{mmss(p.duracao)}</span></div>
              <div className="mt-0.5 line-clamp-2 text-[12px] font-medium leading-4">{p.titulo}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ cortes que falharam ao gerar
export interface FalhaRender { id: string; titulo: string; horario: string; motivo: string }

/** Itens marcados que a última geração não conseguiu fazer (o motor grava `erro_render` e o corte fica sem arquivo).
 *  1.6.3: não entra o que ficou com o vídeo de antes (`erro_render_mantido`): ele continua em Prontos, com um aviso. */
export function falhasDeRender(lote: Lote): FalhaRender[] {
  const p = lote.plano
  if (!p) return []
  const feitos = new Set(lote.prontos.map((x) => x.item_id))
  const itens = p.modo === 'cortes'
    ? p.cortes.filter((c) => c.aprovado && !c.erro_render_mantido).map((c) => ({ id: c.id, titulo: c.titulo_gancho, horario: c.horario, motivo: c.erro_render }))
    : p.edicao.erro_render_mantido ? [] : [{ id: p.edicao.id, titulo: p.edicao.titulo, horario: '', motivo: p.edicao.erro_render }]
  return itens.filter((i): i is FalhaRender => !!i.motivo && !feitos.has(i.id))
    .sort((a, b) => (a.horario || '99').localeCompare(b.horario || '99'))
}

/** 1.6.3: a versão curta nova não saiu, mas a de antes está em Prontos (continua valendo). */
export function curtaMantida(lote: Lote): boolean {
  const p = lote.plano
  return p?.modo === 'edicao' && !!p.edicao.erro_curta && lote.prontos.some((x) => x.item_id === p.edicao.id && x.versao === 'curta')
}

/** 1.6.3: itens em que a nova tentativa falhou e o vídeo de antes ficou (em Prontos). Contam como prontos, não como falha. */
export function mantidosDeRender(lote: Lote): { id: string; motivo: string; em?: number; curta?: boolean }[] {
  const p = lote.plano
  if (!p) return []
  const feitos = new Set(lote.prontos.map((x) => x.item_id))
  const itens = p.modo === 'cortes' ? p.cortes.filter((c) => c.aprovado) : [p.edicao]
  const r: { id: string; motivo: string; em?: number; curta?: boolean }[] = itens.filter((c) => c.erro_render_mantido && c.erro_render && feitos.has(c.id))
    .map((c) => ({ id: c.id, motivo: c.erro_render as string, em: c.erro_render_em }))
  if (p.modo === 'edicao' && curtaMantida(lote) && !r.length) r.push({ id: p.edicao.id, motivo: p.edicao.erro_curta as string, curta: true })
  return r
}

/** 1.6.3: uma nova tentativa que falhou em todos os itens pedidos deixa o lote "com erro" no motor, mas os vídeos de
 *  antes continuam: a tela mostra o lote como pronto (com o aviso no cartão), não o painel de erro. */
export function comVideosMantidos(lote: Lote): Lote {
  return lote.etapa === 'erro' && lote.prontos.length > 0 && mantidosDeRender(lote).length > 0 ? { ...lote, etapa: 'pronto' } : lote
}

/** Motivo da falha numa frase curta, para caber entre parênteses ("a montagem do vídeo travou"). */
export function motivoCurto(motivo: string): string {
  const { frase } = explicar(motivo)
  let t = (frase.split(/(?<=[.!?…])\s+/)[0] ?? frase).replace(/\s*\([^()]*\)/g, '').replace(/[.!?…]+$/, '').trim()
  if (t.length > 90) t = `${t.slice(0, 88).replace(/[\s,;:]+\S*$/, '')}…`
  // "A montagem…" → "a montagem…" (cabe no meio da frase); sigla no começo ("FFmpeg", "GPU") fica como está
  return /^[A-ZÀ-Ú](?![A-ZÀ-Ú0-9])/.test(t) ? t[0].toLowerCase() + t.slice(1) : t
}

/** 1.6.3: faixa discreta no cartão de um vídeo que continua valendo porque a nova tentativa não deu certo. */
function AvisoMantido({ lote, id, motivo, curta, semAcoes, aoTentar, aoSeguro, tentando }: {
  lote: Lote; id: string; motivo: string; curta?: boolean; semAcoes?: boolean
  aoTentar?: (id: string) => void; aoSeguro?: (id: string) => void; tentando?: string | null
}) {
  const podeTentar = !semAcoes && !lote.originais_apagados
  const comSeguro = podeTentar && !curta && !!aoSeguro && seguroAjuda(motivo)
  const seguroPrincipal = comSeguro && falhaDeTrava(motivo)
  const tentar = podeTentar && !curta && aoTentar && (
    <Botao key="tentar" tam="sm" variante={seguroPrincipal ? 'fantasma' : 'secundario'} icone={RotateCcw} carregando={tentando === id}
      disabled={!!tentando && tentando !== id} onClick={() => aoTentar(id)}>Tentar de novo</Botao>
  )
  const seguro = comSeguro && (
    <Botao key="seguro" tam="sm" variante={seguroPrincipal ? 'secundario' : 'fantasma'} icone={ShieldCheck} title={DICA_MODO_SEGURO}
      carregando={tentando === `seguro:${id}`} disabled={!!tentando && tentando !== `seguro:${id}`} onClick={() => aoSeguro!(id)}>Gerar no modo seguro</Botao>
  )
  const acoes = (curta ? [podeTentar && <BotaoTentarCurta key="curta" loteId={lote.id} />] : seguroPrincipal ? [seguro, tentar] : [tentar, seguro]).filter(Boolean)
  return (
    <div className="mt-2 flex max-w-[720px] flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg border border-atencao/25 bg-atencao/[0.06] py-1.5 pl-2.5 pr-1.5 text-[13px] leading-5"
      title={semIdsInternos(motivo)}>
      <span className="flex min-w-[260px] flex-1 items-start gap-1.5 text-texto">
        <History className="mt-[3px] h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
        <span>
          {curta
            ? <>A nova tentativa da versão curta não deu certo ({motivoCurto(motivo)}). Esta é a versão curta anterior, que continua valendo.</>
            : <>A nova tentativa não deu certo ({motivoCurto(motivo)}). Este é o vídeo anterior, que continua valendo.</>}
        </span>
      </span>
      {acoes.length > 0 && <span className="flex shrink-0 flex-wrap items-center gap-1.5">{acoes}</span>}
    </div>
  )
}

/** "trecho 2 do V1 começa depois do fim do vídeo" → frase simples (com "vídeo 1") e, à parte, o texto técnico. */
function explicar(motivo: string): { frase: string; tecnico?: string; dica: string } {
  let t = semIdsInternos(motivo.trim())
  let tecnico: string | undefined
  const m = t.match(/^(.+?)\s*\(([\s\S]+)\)\s*$/)
  if (m && m[1].trim().length > 6) { t = m[1].trim(); tecnico = m[2].trim() }
  t = t.replace(/v[ií]deo V(\d+)/g, 'vídeo $1').replace(/\bV(\d+)\b/g, 'vídeo $1')
  const frase = `${t[0]?.toUpperCase() ?? ''}${t.slice(1)}${/[.!?…]$/.test(t) ? '' : '.'}`
  // 1.6.3: a mensagem de trava do motor já traz o que fazer ("…ou use “Gerar no modo seguro”"): não repete
  const dica = /modo seguro|reinicie/i.test(t) ? ''
    : /trecho/i.test(t) ? 'Ajuste o trecho na revisão e gere de novo.'
    : /trav|tempo esgotado/i.test(t) ? 'Use “Gerar no modo seguro” ou feche programas pesados e tente de novo.'
    : 'Tente de novo. Se falhar outra vez, use “Gerar no modo seguro” ou ajuste o trecho na revisão.'
  return { frase, tecnico, dica }
}

export function NaoGerados({ lote, falhas, aoTentar, aoSeguro, tentando, aoAjustar, className }: {
  lote: Lote
  falhas: FalhaRender[]
  /** Gera de novo só este corte (POST /renderizar com o id). */
  aoTentar?: (id: string) => void
  /** 1.6.3: gera de novo só este corte no modo seguro (POST /renderizar com o id e "+seguro"). */
  aoSeguro?: (id: string) => void
  /** id do corte que está sendo pedido agora ("seguro:<id>" quando for no modo seguro) */
  tentando?: string | null
  /** Abre a revisão para ajustar os trechos. */
  aoAjustar?: () => void
  className?: string
}) {
  if (!falhas.length) return null
  const podeTentar = !!aoTentar && !lote.originais_apagados
  return (
    <div className={cx('space-y-3', className)}>
      {falhas.map((f) => {
        const { frase, tecnico, dica } = explicar(f.motivo)
        return (
          <Cartao key={f.id} id={`falha-${f.id}`} className="flex items-start gap-4 border-erro/30 p-4">
            <div className={cx('flex shrink-0 items-center justify-center rounded-xl border border-dashed border-erro/30 bg-erro/[0.05] text-erro',
              lote.formato === 'horizontal' ? 'aspect-video w-[160px]' : 'aspect-[9/16] w-[72px]')}>
              <AlertTriangle className="h-5 w-5" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2 text-[13px] text-texto2">
                <Selo cor="vermelho">Não foi gerado</Selo>
                {f.horario && <span className="flex items-center gap-1"><Clock className="h-3.5 w-3.5" />{f.horario}</span>}
              </div>
              <h3 className="mt-1.5 truncate text-[15px] font-semibold leading-6" title={f.titulo}>{f.titulo || 'Sem título'}</h3>
              <p className="mt-1 text-[13px] leading-5 text-texto">{frase}</p>
              {(lote.originais_apagados || dica) && <p className="text-[13px] leading-5 text-texto2">{lote.originais_apagados ? 'Os vídeos originais deste lote já foram apagados: para refazer, crie um lote novo com os vídeos.' : dica}</p>}
              {tecnico && (
                <details className="group mt-0.5">
                  <summary className="-ml-1.5 flex h-8 w-fit cursor-pointer list-none items-center gap-1 rounded-md px-1.5 text-[12px] text-texto3 hover:bg-painel2 hover:text-texto2 [&::-webkit-details-marker]:hidden">
                    <ChevronRight className="h-3.5 w-3.5 transition-transform group-open:rotate-90" />Detalhes técnicos
                  </summary>
                  <p className="mt-1 break-words rounded-lg border border-linha bg-fundo/60 px-2.5 py-1.5 font-mono text-[12px] leading-[18px] text-texto3">{tecnico}</p>
                </details>
              )}
              {(podeTentar || aoAjustar) && (() => {
                const oQue = lote.modo === 'edicao' ? 'vídeo' : 'corte'
                const comSeguro = podeTentar && !!aoSeguro && seguroAjuda(f.motivo)
                // travou ou ficou lento: tentar igual tende a travar de novo; o modo seguro vira o botão principal
                const seguroPrincipal = comSeguro && falhaDeTrava(f.motivo)
                const tentar = podeTentar && (
                  <Botao key="tentar" icone={RotateCcw} carregando={tentando === f.id}
                    disabled={!!tentando && tentando !== f.id} onClick={() => aoTentar!(f.id)}>Tentar de novo só este {oQue}</Botao>
                )
                const seguro = comSeguro && (
                  <span key="seguro" className="flex flex-col items-start">
                    <Botao variante={seguroPrincipal ? 'primario' : 'secundario'} icone={ShieldCheck} title={DICA_MODO_SEGURO} carregando={tentando === `seguro:${f.id}`}
                      disabled={!!tentando && tentando !== `seguro:${f.id}`} onClick={() => aoSeguro!(f.id)}>Gerar no modo seguro</Botao>
                    <span className="mt-1 pl-1 text-[12px] leading-4 text-texto3">{LINHA_MODO_SEGURO}</span>
                  </span>
                )
                return (
                  <div className="mt-3 flex flex-wrap items-start gap-2">
                    {seguroPrincipal ? [seguro, tentar] : [tentar, seguro]}
                    {aoAjustar && !lote.originais_apagados && <Botao variante="fantasma" icone={SlidersHorizontal} onClick={aoAjustar}>Ajustar na revisão</Botao>}
                  </div>
                )
              })()}
            </div>
          </Cartao>
        )
      })}
    </div>
  )
}
