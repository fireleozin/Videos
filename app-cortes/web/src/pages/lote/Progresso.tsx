import { AlertOctagon, AlertTriangle, Check, CheckCircle2, Clapperboard, Loader2, RotateCcw, ShieldCheck, X } from 'lucide-react'
import type { Etapa, Lote } from '../../api/types'
import { Aviso, Barra, Botao, BotaoCopiar, BotaoIcone, Cartao, Selo } from '../../components/ui'
import { useState } from 'react'
import { useApp } from '../../lib/contexto'
import { cx, faltam, linhaMensagem, semIdsInternos } from '../../lib/formato'
import { DICA_MODO_SEGURO, LINHA_MODO_SEGURO } from './modoSeguro'

const ETAPAS: { id: Etapa; nome: string; texto: string }[] = [
  { id: 'baixando', nome: 'Preparando os vídeos', texto: 'Conferindo e organizando os arquivos' },
  { id: 'transcrevendo', nome: 'Ouvindo os vídeos', texto: 'Anotando tudo o que foi falado' },
  { id: 'escolhendo', nome: 'Escolhendo momentos', texto: 'Procurando as melhores histórias' },
  { id: 'criticando', nome: 'Revisor conferindo', texto: 'Segunda opinião sobre cada sugestão' },
  { id: 'previas', nome: 'Gerando prévias', texto: 'Montando uma prévia de cada corte' },
]

function DetalhesTecnicos({ texto }: { texto: string }) {
  const linhas = texto.split('\n').filter(Boolean)
  if (linhas.length < 2) return null
  return (
    <details className="mt-4 text-left">
      <summary className="cursor-pointer text-[12px] text-texto3 hover:text-texto2">Detalhes técnicos</summary>
      <div className="mt-2 max-h-40 overflow-auto rounded-lg border border-linha bg-fundo/60 p-3 font-mono text-[12px] leading-[18px] text-texto3">
        {linhas.slice(-12).map((l, i) => <div key={i} className="truncate">{l}</div>)}
      </div>
    </details>
  )
}

/** "Transcrevendo GH010150.MP4 — 21%" → { texto: "Transcrevendo GH010150.MP4", pct: 0.21 } */
function separarPct(msg: string): { texto: string; pct: number | null } {
  const linha = msg.split('\n')[0] ?? ''
  // "… — 21%" ou "… (40%)" no fim da mensagem
  const m = linha.match(/\s*(?:[—–-]\s*(\d{1,3})\s*%|\((\d{1,3})\s*%\))\s*$/)
  return m ? { texto: linha.slice(0, m.index).trim(), pct: Math.min(100, Number(m[1] ?? m[2])) / 100 } : { texto: linha.trim(), pct: null }
}

/** Avisos do cartão de memória: "Não tire o cartão ainda" (copiando) e "Já pode tirar" (cópia concluída). */
export function AvisoCartao({ lote, fechavel, className }: { lote: Lote; fechavel?: boolean; className?: string }) {
  const chave = `cartao-ok:${lote.id}`
  const [fechado, setFechado] = useState(() => { try { return sessionStorage.getItem(chave) === '1' } catch { return false } })
  if (/^Copiando do cartão/i.test(lote.mensagem)) {
    return (
      <Aviso tipo="alerta" icone={AlertTriangle} titulo="Não tire o cartão ainda" className={className}>
        Copiando os vídeos para o disco do app. Isso evita perder a prévia se o cartão sair.
      </Aviso>
    )
  }
  if (!lote.copiado_do_cartao || lote.etapa === 'erro' || (fechavel && fechado)) return null
  if (fechavel) {
    // faixa fina (na revisão o espaço vale ouro): uma linha e o X para fechar
    return (
      <div role="status" className={cx('flex h-9 items-center gap-2 rounded-lg border border-sucesso/25 bg-sucesso/[0.06] pl-3 pr-0.5 text-[13px] text-texto2', className)}>
        <CheckCircle2 className="h-4 w-4 shrink-0 text-sucesso" />
        <span className="min-w-0 flex-1 truncate">Cópia do cartão concluída: já pode tirar o cartão.</span>
        <BotaoIcone icone={X} rotulo="Fechar aviso" onClick={() => { setFechado(true); try { sessionStorage.setItem(chave, '1') } catch { /* sem armazenamento */ } }} />
      </div>
    )
  }
  return (
    <Aviso tipo="ok" icone={CheckCircle2} className={className}>
      Cópia do cartão concluída: já pode tirar o cartão.
    </Aviso>
  )
}

function BarraPct({ valor, grossa }: { valor: number; grossa?: boolean }) {
  return (
    <div className="grid grid-cols-[1fr_48px] items-center gap-3">
      <Barra valor={valor} className={grossa ? 'h-2' : 'h-1'} />
      <span className={cx('num text-right', grossa ? 'text-[14px] font-medium text-texto' : 'text-[12px] text-texto3')}>{Math.round(valor * 100)}%</span>
    </div>
  )
}

export function PainelProgresso({ lote }: { lote: Lote }) {
  const { sistema } = useApp()
  const pct = Math.round(lote.progresso * 100)
  const falta = faltam(lote.eta_s)
  // 1.6.3: no modo seguro tudo vai pelo processador (a placa não entra) e demora mais
  const seguro = !!lote.modo_seguro
  const placa = sistema?.encoder && sistema.encoder !== 'libx264' && !seguro
  const { texto: agoraBruto, pct: sub } = separarPct(lote.mensagem)
  const agora = semIdsInternos(agoraBruto)
  // tempo desde o começo da fase atual (análise ou geração); sem essa informação, não mostra
  const minutos = lote.etapa_desde ? Math.max(0, Math.floor((Date.now() / 1000 - lote.etapa_desde) / 60)) : null
  const rodando = minutos == null ? '' : `rodando há ${minutos < 1 ? 'menos de 1' : minutos} min`
  if (lote.etapa === 'renderizando') {
    return (
      <Cartao className="mx-auto max-w-2xl animate-entra p-8 text-center">
        <AvisoCartao lote={lote} className="mb-5 text-left" />
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-primario-fundo text-primario-claro"><Clapperboard className="h-7 w-7" /></div>
        <h2 className="flex items-center justify-center gap-2 text-[18px] font-semibold">
          {lote.modo === 'edicao' ? 'Gerando o vídeo' : 'Gerando os vídeos'}
          {seguro && <Selo cor="amarelo" icone={ShieldCheck} titulo={DICA_MODO_SEGURO}>Modo seguro</Selo>}
        </h2>
        <p className="mt-1 text-[14px] text-texto2">{agora || 'Preparando…'}</p>
        <div className="mx-auto mt-6 max-w-md"><BarraPct valor={lote.progresso} grossa /></div>
        {(falta || rodando || seguro) && (
          <p className="num mt-2 text-[13px] text-texto2">
            {[falta, rodando].filter(Boolean).join(' · ')}
            {seguro && <span className="text-atencao">{falta || rodando ? ' · ' : ''}pode demorar mais que o normal</span>}
          </p>
        )}
        <p className="mt-5 text-[13px] text-texto3">
          Pode usar o PC. Quando terminar, o Windows avisa.{placa ? ' A placa de vídeo faz a maior parte.' : ''}
          {seguro ? ' No modo seguro o vídeo sai sem memes e efeitos; música e legenda continuam.' : ''}
          {lote.modo === 'edicao' ? '' : ' Os vídeos aparecem abaixo conforme ficam prontos.'}
        </p>
        <DetalhesTecnicos texto={lote.mensagem} />
      </Cartao>
    )
  }
  const idx = ETAPAS.findIndex((e) => e.id === lote.etapa)
  // 1.6.3: "Baixando" só quando o lote tem links; só com arquivos do PC (ou do cartão) o 1º passo é preparar os vídeos
  const etapas = (lote.n_links ?? 0) > 0
    ? ETAPAS.map((e) => (e.id === 'baixando' ? { ...e, nome: 'Baixando', texto: 'Trazendo os vídeos dos links para o PC' } : e))
    : ETAPAS
  return (
    <div className="mx-auto max-w-4xl animate-entra">
    <AvisoCartao lote={lote} className="mb-4" />
    <Cartao className="grid grid-cols-[1fr_1.1fr] gap-0 overflow-hidden">
      <div className="border-r border-linha p-7">
        <h2 className="text-[18px] font-semibold">{lote.etapa === 'na_fila' ? 'Na fila' : 'Analisando os vídeos'}</h2>
        <p className="mt-1 text-[14px] text-texto2">
          {lote.etapa === 'na_fila' ? 'Começa assim que o trabalho anterior terminar.' : 'Leva alguns minutos. Pode usar o PC. Quando terminar, o Windows avisa.'}
        </p>
        <ol className="mt-6 space-y-1">
          {etapas.map((e, i) => {
            const feito = idx > i
            const agora = idx === i
            return (
              <li key={e.id} className={cx('flex items-start gap-3 rounded-lg px-2 py-2', agora && 'bg-primario-fundo')}>
                <span className={cx('mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full',
                  feito ? 'bg-sucesso/15 text-sucesso' : agora ? 'bg-primario text-primario-texto' : 'border border-linha2 text-texto3')}>
                  {feito ? <Check className="h-3.5 w-3.5" strokeWidth={3} /> : agora ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <span className="num text-[12px]">{i + 1}</span>}
                </span>
                <span>
                  <span className={cx('block text-[14px]', feito || agora ? 'text-texto' : 'text-texto3', agora && 'font-medium')}>{e.nome}</span>
                  <span className={cx('block text-[12px]', agora ? 'text-texto2' : 'text-texto3')}>{e.texto}</span>
                </span>
              </li>
            )
          })}
        </ol>
      </div>
      <div className="flex flex-col bg-painel2/30 p-7">
        <div className="flex items-baseline justify-between">
          <span className="text-[13px] font-medium text-texto2">Progresso geral</span>
          <span className="num text-[28px] font-semibold tracking-tight">{pct}%</span>
        </div>
        <Barra valor={lote.progresso} className="mt-2 h-2" />
        <div className="num mt-2 flex justify-between text-[13px] text-texto2">
          <span className="text-texto3">{lote.etapa === 'na_fila' ? '' : rodando}</span>
          <span>{falta}</span>
        </div>
        <div className="mt-6 text-[13px] font-medium text-texto2">Agora</div>
        <div className="mt-2 rounded-xl border border-linha bg-fundo/60 p-3.5 text-[14px] leading-5 text-texto">
          {agora || <span className="text-texto3">Esperando…</span>}
          {sub != null && <div className="mt-2.5"><BarraPct valor={sub} /></div>}
        </div>
        <div className="flex-1" />
        <DetalhesTecnicos texto={lote.mensagem} />
      </div>
    </Cartao>
    </div>
  )
}

/** seguro (1.6.3): gera de novo no modo seguro o que falhou (só quando a falha foi na montagem e o modo seguro ajuda).
 *  travou: a falha foi trava/lentidão: o modo seguro vira o botão principal (tentar igual tende a travar de novo).
 *  resumo: texto que troca o erro do motor quando cada item tem o seu cartão abaixo (cortes), para não repetir. */
export function PainelErro({ lote, tentar, tentando, seguro, travou, resumo }: {
  lote: Lote; tentar: () => void; tentando: boolean; seguro?: () => void; travou?: boolean; resumo?: string
}) {
  const { sistema } = useApp()
  // o título já diz "O processamento parou no meio": tira essa frase do começo do erro para não repetir
  const corpoErro = resumo ?? (() => {
    let t = semIdsInternos((lote.erro ?? '').trim()).replace(/^O processamento parou no meio\.?\s*/i, '')
    const m = t.match(/^\((.+?)\)\.?\s*(.*)$/)
    if (m) t = `${m[1][0].toUpperCase()}${m[1].slice(1)}. ${m[2]}`.trim()
    return t
  })()
  // "Erro na etapa renderizar" (nome interno da etapa) → em palavras simples
  const parouEm = linhaMensagem(lote.mensagem, lote.modo)
  const relatorio = `Estúdio de Cortes v${sistema?.versao ?? '?'}\nLote: ${lote.id}\nParou em: ${lote.mensagem}\nErro: ${lote.erro ?? ''}\n\n${lote.log_final ?? ''}`.trim()
  const seguroPrincipal = !!seguro && !!travou
  const botaoSeguro = seguro && (
    <span className="flex flex-col items-start">
      <Botao variante={seguroPrincipal ? 'primario' : 'secundario'} icone={ShieldCheck} title={DICA_MODO_SEGURO} disabled={tentando} onClick={seguro}>Gerar no modo seguro</Botao>
      <span className="mt-1 pl-1 text-[12px] leading-4 text-texto3">{LINHA_MODO_SEGURO}</span>
    </span>
  )
  const botaoTentar = <Botao variante={seguroPrincipal ? 'secundario' : 'primario'} icone={RotateCcw} carregando={tentando} onClick={tentar}>Tentar de novo</Botao>
  return (
    <Cartao className="mx-auto max-w-2xl border-erro/30 p-7">
      <div className="flex gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-erro/10 text-erro"><AlertOctagon className="h-6 w-6" /></div>
        <div className="min-w-0 flex-1">
          <h2 className="text-[17px] font-semibold">O processamento parou no meio</h2>
          {parouEm && <p className="mt-1 text-[13px] text-texto2">Parou em: {parouEm}</p>}
          {corpoErro && <p className="mt-2 text-[14px] leading-6 text-texto">{corpoErro}</p>}
          <div className="mt-5 flex flex-wrap items-start gap-2">
            {seguroPrincipal ? <>{botaoSeguro}{botaoTentar}</> : <>{botaoTentar}{botaoSeguro}</>}
            <BotaoCopiar tam="md" texto={relatorio} rotulo="Copiar detalhes" />
          </div>
          {lote.log_final && (
            <details className="mt-5">
              <summary className="cursor-pointer text-[13px] text-texto3 hover:text-texto2">Detalhes técnicos (para quem for ajudar)</summary>
              <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg border border-linha bg-fundo p-3 font-mono text-[12px] leading-5 text-texto2">{lote.log_final}</pre>
            </details>
          )}
        </div>
      </div>
    </Cartao>
  )
}
