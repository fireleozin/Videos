// Revisão da edição completa (1.4.1): tipo do vídeo e, quando tem narração por cima, o encaixe das falas nas cenas
// ("Fala X encaixada na cena Y", com empurrão de ±0,5 s), o volume do som original e a legenda "só letra branca".
// Cada ajuste refaz o plano no app só com o que já foi ouvido (nada é transcrito de novo).
import { useEffect, useRef, useState } from 'react'
import { AudioLines, ChevronLeft, ChevronRight, Eye, Loader2, Mic, Plus, Sparkles, Trash2, X } from 'lucide-react'
import { apiNarracao, NOMES_TIPO, TEXTO_TIPO, TIPOS_NARRACAO } from '../../api/narracao'
import type { AncoraNarracao, CandidatoVisual, EstadoNarracao, MudancaNarracao, TipoVideo } from '../../api/narracao'
import { urlMiniatura } from '../../api/client'
import { Miniatura } from '../../components/Midia'
import { Aviso, BotaoIcone, Cartao, Deslizante, Interruptor, Selecao } from '../../components/ui'
import { useToast } from '../../components/Toast'
import { cx, mmss } from '../../lib/formato'
import { CampoTempo } from './CampoTempo'

const num = (x: number, casas = 1) => x.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas })
const comSinal = (x: number) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${num(Math.abs(x))} s`

function LinhaAncora({ a, mexer, ocupado, idx }: { a: AncoraNarracao; idx: number; ocupado: boolean; mexer: (m: MudancaNarracao) => void }) {
  const passo = 0.5
  const erroGrande = a.erro != null && Math.abs(a.erro) > 1
  return (
    <div className={cx('flex items-center gap-3 px-3.5 py-2.5', !a.ativa && 'opacity-55')}>
      <span className="num w-[26px] shrink-0 text-[12px] text-texto3">{idx}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-[13px] leading-5 text-texto">
          Fala <span className="font-medium">“{a.fala || `narração em ${mmss(a.n)}`}”</span> encaixada na cena
          {a.cena ? <> <span className="font-medium">“{a.cena}”</span></> : ''} <span className="num text-texto2">({mmss(a.v_local + a.ajuste)} do vídeo)</span>
        </span>
        <span className="mt-0.5 block text-[12px] text-texto3">
          {a.auto ? 'Achada pelo app (a mesma fala no vídeo e na narração)' : 'Posta à mão'} · narração em <span className="num">{mmss(a.n)}</span>
          {a.ajuste !== 0 && <> · empurrão <span className="num">{comSinal(a.ajuste)}</span></>}
          {erroGrande && <span className="text-atencao"> · ficou {num(Math.abs(a.erro!))} s fora: o vídeo não pode acelerar tanto aqui</span>}
        </span>
      </span>
      <span className="flex shrink-0 items-center gap-1" role="group" aria-label={`Empurrar a cena da âncora ${idx}`}>
        <BotaoIcone icone={ChevronLeft} rotulo="Cena 0,5 s mais cedo" disabled={ocupado || !a.ativa} onClick={() => mexer({ ancoras: [{ id: a.id, ajuste: Math.round((a.ajuste - passo) * 10) / 10 }] })} />
        <span className="num w-[52px] text-center text-[12px] text-texto2">{comSinal(a.ajuste)}</span>
        <BotaoIcone icone={ChevronRight} rotulo="Cena 0,5 s mais tarde" disabled={ocupado || !a.ativa} onClick={() => mexer({ ancoras: [{ id: a.id, ajuste: Math.round((a.ajuste + passo) * 10) / 10 }] })} />
      </span>
      <Interruptor compacto ligado={a.ativa} mudar={(v) => mexer({ ancoras: [{ id: a.id, ativa: v }] })} ariaLabel={`Usar a âncora ${idx}`} />
      {!a.auto && <BotaoIcone icone={Trash2} rotulo="Apagar âncora" disabled={ocupado} onClick={() => mexer({ apagar_ancora: a.id })} />}
    </div>
  )
}

/** "Fala X: escolher a cena": tira de quadros em volta de onde a fala cai hoje; um clique vira âncora. */
function LinhaVisual({ c, loteId, ocupado, mexer }: { c: CandidatoVisual; loteId: string; ocupado: boolean; mexer: (m: MudancaNarracao) => void }) {
  return (
    <div className="px-3.5 py-3">
      <div className="mb-2 flex items-start justify-between gap-3">
        <span className="text-[13px] leading-5 text-texto">
          Fala <span className="font-medium">“{c.fala}”</span>: escolher a cena de <span className="font-medium">{c.palavra}</span>
          <span className="block text-[12px] text-texto3">narração em <span className="num">{mmss(c.n)}</span> · clique no quadro em que {c.palavra} aparece</span>
        </span>
        <button type="button" disabled={ocupado} onClick={() => mexer({ dispensar_visual: c.n })}
          className="inline-flex shrink-0 items-center gap-1 text-[12px] text-texto3 hover:text-texto disabled:opacity-50"><X className="h-3.5 w-3.5" />Está certo assim</button>
      </div>
      <div className="flex gap-1.5 overflow-x-auto pb-1" role="group" aria-label={`Quadros para a fala ${c.fala}`}>
        {c.opcoes.map((o) => (
          <button key={o.v} type="button" disabled={ocupado} onClick={() => mexer({ nova_ancora: { n: c.n, v: o.v } })}
            title={`Usar o quadro de ${mmss(o.v_local)} do vídeo`}
            className={cx('group/q relative h-[96px] w-[54px] shrink-0 overflow-hidden rounded-md border bg-black transition-colors disabled:opacity-50',
              o.rel === 0 ? 'border-primario-borda' : 'border-linha hover:border-linha2')}>
            <Miniatura src={urlMiniatura(loteId, o.video, o.v_local) ?? undefined} className="h-full w-full" />
            <span className="num absolute inset-x-0 bottom-0 bg-black/60 text-center text-[11px] leading-4 text-white">
              {o.rel === 0 ? 'agora' : `${o.rel > 0 ? '+' : '−'}${Math.abs(o.rel)} s`}
            </span>
            <span className="absolute inset-0 bg-primario/0 transition-colors group-hover/q:bg-primario/15" />
          </button>
        ))}
      </div>
    </div>
  )
}

/** O volume vai em % para a pessoa (0% = o mais baixo permitido, 100% = cheio); o motor continua recebendo dB. */
function volumePct(db: number, min: number, max: number) {
  return Math.round(Math.min(100, Math.max(0, ((db - min) / (max - min || 1)) * 100)) / 5) * 5
}
function volumeDb(pct: number, min: number, max: number) {
  return Math.round(min + (pct / 100) * (max - min))
}

export function PainelNarracao({ loteId, antes, aoMudarPlano, aoEstado }: { loteId: string; /** salva o que falta na tela antes de mexer no plano */ antes?: () => Promise<boolean>; aoMudarPlano: () => void; aoEstado?: (e: EstadoNarracao | null) => void }) {
  const toast = useToast()
  const [est, setEst] = useState<EstadoNarracao | null>(null)
  const [erro, setErro] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [volume, setVolume] = useState<number | null>(null)
  const [nova, setNova] = useState({ n: 0, v: 0 })
  const timer = useRef<ReturnType<typeof setTimeout>>()

  useEffect(() => {
    let vivo = true
    apiNarracao.ver(loteId).then((r) => { if (vivo) setEst(r) }).catch(() => { if (vivo) setErro(true) })
    return () => { vivo = false }
  }, [loteId])
  useEffect(() => { aoEstado?.(est && est.edicao !== false ? est : null) }, [est]) // eslint-disable-line react-hooks/exhaustive-deps

  async function mexer(m: MudancaNarracao) {
    setOcupado(true)
    try {
      if (antes && !(await antes())) return
      const r = await apiNarracao.ajustar(loteId, m)
      setEst(r)
      setVolume(null)
      aoMudarPlano()
    } catch (e) {
      toast.erro(e)
    } finally {
      setOcupado(false)
    }
  }
  function mudarVolume(v: number) {
    setVolume(v)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => void mexer({ volume_original_db: v }), 600)
  }

  if (erro || !est || est.edicao === false) return null
  const tipo = est.tipo
  const comNarracao = TIPOS_NARRACAO.includes(tipo)
  const tiposPossiveis: TipoVideo[] = est.tem_narracao ? ['montado', 'bruto', 'hibrido', 'conversa', 'vlog', 'juntar'] : ['conversa', 'vlog', 'juntar']
  const r = est.resumo
  const lim = est.limites
  const sug = est.sugestao

  return (
    <Cartao className="mt-6 p-5">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-[260px] flex-1">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold"><AudioLines className="h-4 w-4 text-primario-claro" />Áudio e tipo do vídeo</h3>
          <p className="mt-0.5 max-w-[72ch] text-[13px] leading-5 text-texto2">{TEXTO_TIPO[tipo]}</p>
        </div>
        <span className="flex items-center gap-2">
          {ocupado && <Loader2 className="h-4 w-4 animate-spin text-texto3" aria-label="Refazendo o plano" />}
          <label className="sr-only" htmlFor="tipo-video">Tipo do vídeo</label>
          <Selecao id="tipo-video" className="w-[420px] max-w-full" value={tipo} disabled={ocupado} onChange={(ev) => void mexer({ tipo: ev.target.value as TipoVideo })}>
            {tiposPossiveis.map((t) => <option key={t} value={t}>{NOMES_TIPO[t]}{sug?.tipo === t ? ' (sugerido)' : ''}</option>)}
          </Selecao>
        </span>
      </div>
      {sug && (
        <p className="mb-3 flex items-start gap-1.5 text-[13px] leading-5 text-texto2">
          <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primario-claro" />
          <span>Sugestão do app: <b className="font-medium text-texto">{NOMES_TIPO[sug.tipo]}</b>. {sug.motivo}</span>
        </p>
      )}

      {comNarracao && (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg bg-painel2/50 px-3.5 py-2.5 text-[13px] text-texto2">
            <span className="flex items-center gap-1.5"><Mic className="h-3.5 w-3.5 text-primario-claro" /><span className="font-medium text-texto">{est.arquivo_nome}</span>{est.duracao_narracao != null && <span className="num">{mmss(est.duracao_narracao)}</span>}</span>
            {r?.duracao != null && <span>Vídeo final <span className="num font-medium text-texto">~{mmss(r.duracao)}</span></span>}
            {r?.vel_min != null && r.vel_max != null && (r.vel_min !== 1 || r.vel_max !== 1) && <span>Velocidade do vídeo <span className="num">{num(r.vel_min, 2)}× a {num(r.vel_max, 2)}×</span></span>}
            {!!r?.fala_camera_s && <span>Fala na câmera <span className="num">{mmss(r.fala_camera_s)}</span></span>}
            <span className="text-texto3">Mudou algo? Clique em “Atualizar prévia” lá em cima.</span>
          </div>
          {(r?.avisos ?? []).map((a) => <Aviso key={a} tipo="alerta" className="mb-3">{a}</Aviso>)}

          <div className="grid grid-cols-1 gap-x-8 gap-y-1 lg:grid-cols-2">
            <div>
              <Deslizante rotulo="Volume do som original (por baixo da narração)" sufixo="%" min={0} max={100} passo={5}
                valor={volumePct(volume ?? est.volume_original_db ?? -8, lim?.volume_min ?? -24, lim?.volume_max ?? 0)}
                mudar={(p) => mudarVolume(volumeDb(p, lim?.volume_min ?? -24, lim?.volume_max ?? 0))} />
              <p className="text-[12px] leading-[18px] text-texto3">Nunca some de todo: em 0% ainda dá para ouvir bem baixinho. Padrão {volumePct(-8, lim?.volume_min ?? -24, lim?.volume_max ?? 0)}%.</p>
            </div>
            <div className="divide-y divide-linha">
              <Interruptor compacto ligado={!!est.abafar} mudar={(v) => void mexer({ abafar: v })} rotulo="Abaixar mais o som do vídeo quando a narração fala"
                descricao={tipo === 'hibrido' ? 'Quando você fala na câmera, o som volta ao volume cheio.' : undefined} />
              <Interruptor compacto ligado={est.original_mais_baixo === true} mudar={(v) => void mexer({ original_mais_baixo: v })} rotulo="Som original mais baixo quando tem música"
                descricao="Só vale com música de fundo: o barulho do vídeo desce um pouco mais para a música e a narração aparecerem. Para ouvir antes, use “Atualizar prévia” lá em cima." />
              <Interruptor compacto ligado={!!est.legenda_narracao} mudar={(v) => void mexer({ legenda_narracao: v })} rotulo="Legenda da narração (só letra branca, sem tarja)"
                descricao="Letra grande, em caixa alta, do jeito que foi falado; cada palavra aparece quando é dita." />
              <Interruptor compacto ligado={est.bipe_palavrao !== false} mudar={(v) => void mexer({ bipe_palavrao: v })} rotulo="Bipe no palavrão"
                descricao="A voz some na palavra e entra o bipe; a legenda mostra C*RALHO." />
              <Interruptor compacto ligado={!!est.cartoes} mudar={(v) => void mexer({ cartoes: v })} rotulo="Cartão e plim no dinheiro"
                descricao="Quando a fala diz um valor, aparece “R$ 300” com um plim. O visual é o de Estilo dos vídeos › Memes e extras." />
              <Interruptor compacto ligado={est.encurtar_silencios !== false} mudar={(v) => void mexer({ encurtar_silencios: v })} rotulo="Encurtar silêncios longos"
                descricao="Pausa de mais de 3 s na narração vira ~1 s (parecia que o vídeo tinha cortado)." />
              {tipo !== 'hibrido' && (
                <Interruptor compacto ligado={est.abaixar_fala_antiga !== false} mudar={(v) => void mexer({ abaixar_fala_antiga: v })} rotulo="Calar a fala que já estava no vídeo"
                  descricao="Quando o vídeo já tem alguém falando (ex.: uma narração antiga), essa fala fica quase muda; o resto do som continua." />
              )}
              {tipo === 'hibrido' && (
                <>
                  <Interruptor compacto ligado={!!est.esticar} mudar={(v) => void mexer({ esticar: v })} rotulo="Esticar o B-roll (até 25% mais lento)" descricao="Para a narração caber nos vãos sem fala." />
                  <Interruptor compacto ligado={!!est.estender} mudar={(v) => void mexer({ estender: v })} rotulo="Aumentar os vãos" descricao="Usa também a imagem mais parada ou escura do vão." />
                </>
              )}
            </div>
          </div>

          {tipo === 'montado' && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[13px]">
              <span className="text-texto2">Adiantar/atrasar a narração inteira:</span>
              <BotaoIcone icone={ChevronLeft} rotulo="Narração 0,5 s mais cedo" disabled={ocupado} onClick={() => void mexer({ desloc: Math.round(((est.desloc ?? 0) - 0.5) * 10) / 10 })} />
              <span className="num w-[56px] text-center font-medium">{comSinal(est.desloc ?? 0)}</span>
              <BotaoIcone icone={ChevronRight} rotulo="Narração 0,5 s mais tarde" disabled={ocupado} onClick={() => void mexer({ desloc: Math.round(((est.desloc ?? 0) + 0.5) * 10) / 10 })} />
              <span className="text-[12px] text-texto3">Use quando a voz começa antes ou depois da hora certa no vídeo todo.</span>
            </div>
          )}

          {!!est.candidatos_visuais?.length && (
            <div className="mt-5">
              <div className="mb-2 flex items-baseline justify-between gap-3">
                <span className="flex items-center gap-1.5 text-[14px] font-medium"><Eye className="h-4 w-4 text-primario-claro" />Falas que citam algo na tela</span>
                <span className="text-[12px] text-texto3">Ex.: você diz “olha esse valor” e a fala deve cair quando o valor aparece. Um clique no quadro certo e pronto.</span>
              </div>
              <div className="divide-y divide-linha/70 rounded-xl border border-linha bg-painel2/30">
                {est.candidatos_visuais.map((c) => <LinhaVisual key={c.id} c={c} loteId={loteId} ocupado={ocupado} mexer={(m) => void mexer(m)} />)}
              </div>
            </div>
          )}

          <div className="mt-5">
            <div className="mb-2 flex items-baseline justify-between">
              <span className="text-[14px] font-medium">Encaixe das falas nas cenas</span>
              <span className="text-[12px] text-texto3">{est.ancoras.length ? 'As setas empurram a cena 0,5 s mais cedo ou mais tarde em relação à fala.' : ''}</span>
            </div>
            {est.ancoras.length ? (
              <div className="divide-y divide-linha/70 rounded-xl border border-linha bg-painel2/30">
                {est.ancoras.map((a, i) => <LinhaAncora key={a.id} a={a} idx={i + 1} ocupado={ocupado} mexer={(m) => void mexer(m)} />)}
              </div>
            ) : (
              <p className="rounded-xl border border-dashed border-linha px-3.5 py-3 text-[13px] text-texto2">
                O vídeo não tem fala que apareça também na narração. A narração foi alinhada {tipo === 'montado' ? 'do começo' : 'pela posição'}; use “Encaixar à mão” se alguma cena estiver fora do lugar.
              </p>
            )}
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[13px]">
              <span className="text-texto2">Encaixar à mão: a narração em</span>
              <CampoTempo rotulo="Tempo na narração" valor={nova.n} max={est.duracao_narracao} mudar={(s) => setNova((x) => ({ ...x, n: s }))} />
              <span className="text-texto2">cai na cena de</span>
              <CampoTempo rotulo="Tempo no vídeo" valor={nova.v} max={est.duracao_video} mudar={(s) => setNova((x) => ({ ...x, v: s }))} />
              <button type="button" disabled={ocupado} onClick={() => void mexer({ nova_ancora: nova })}
                className="inline-flex items-center gap-1 font-medium text-primario-claro hover:underline disabled:opacity-50"><Plus className="h-3.5 w-3.5" />Adicionar</button>
            </div>
          </div>
        </>
      )}
      {tipo === 'vlog' && <p className="text-[13px] text-texto2">As cenas sem fala aparecem na lista abaixo como “Cena sem fala”. Apague as que não quiser.</p>}
    </Cartao>
  )
}
