// Revisão da edição completa (1.4.1): tipo do vídeo e, quando tem narração por cima, o encaixe das falas nas cenas
// ("Fala X encaixada na cena Y", com empurrão de ±0,5 s), o volume do som original e a legenda "só letra branca".
// Cada ajuste refaz o plano no app só com o que já foi ouvido (nada é transcrito de novo).
import { useEffect, useRef, useState } from 'react'
import { AudioLines, ChevronLeft, ChevronRight, Loader2, Mic, Plus, Sparkles, Trash2 } from 'lucide-react'
import { apiNarracao, NOMES_TIPO, TEXTO_TIPO, TIPOS_NARRACAO } from '../../api/narracao'
import type { AncoraNarracao, EstadoNarracao, MudancaNarracao, TipoVideo } from '../../api/narracao'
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

export function PainelNarracao({ loteId, aoMudarPlano }: { loteId: string; aoMudarPlano: () => void }) {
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

  async function mexer(m: MudancaNarracao) {
    setOcupado(true)
    try {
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
  const tiposPossiveis: TipoVideo[] = est.tem_narracao ? ['montado', 'bruto', 'hibrido', 'conversa', 'vlog'] : ['conversa', 'vlog']
  const r = est.resumo
  const lim = est.limites
  const sug = est.sugestao

  return (
    <Cartao className="mt-6 p-5">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 text-[15px] font-semibold"><AudioLines className="h-4 w-4 text-primario-claro" />Áudio e tipo do vídeo</h3>
          <p className="mt-0.5 max-w-[72ch] text-[13px] leading-5 text-texto2">{TEXTO_TIPO[tipo]}</p>
        </div>
        <span className="flex items-center gap-2">
          {ocupado && <Loader2 className="h-4 w-4 animate-spin text-texto3" aria-label="Refazendo o plano" />}
          <label className="sr-only" htmlFor="tipo-video">Tipo do vídeo</label>
          <Selecao id="tipo-video" className="w-[380px] max-w-full" value={tipo} disabled={ocupado} onChange={(ev) => void mexer({ tipo: ev.target.value as TipoVideo })}>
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
              <Deslizante rotulo="Som original do vídeo (por baixo da narração)" sufixo=" dB" min={lim?.volume_min ?? -24} max={lim?.volume_max ?? 0} passo={1}
                valor={volume ?? est.volume_original_db ?? -8} mudar={mudarVolume} />
              <p className="text-[12px] leading-[18px] text-texto3">Nunca some: o mais baixo é {lim?.volume_min ?? -24} dB. Padrão −8 dB.</p>
            </div>
            <div className="divide-y divide-linha">
              <Interruptor compacto ligado={!!est.abafar} mudar={(v) => void mexer({ abafar: v })} rotulo="Abaixar mais o som do vídeo quando a narração fala"
                descricao={tipo === 'hibrido' ? 'Quando você fala na câmera, o som volta ao volume cheio.' : undefined} />
              <Interruptor compacto ligado={!!est.legenda_narracao} mudar={(v) => void mexer({ legenda_narracao: v })} rotulo="Legenda da narração (só letra branca, sem tarja)"
                descricao="Palavrão aparece com * só na legenda; o áudio fica como foi falado." />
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
                O vídeo não tem fala que apareça também na narração. A narração foi alinhada {tipo === 'montado' ? 'do começo' : 'pela posição'}; ponha uma âncora à mão se alguma cena estiver fora do lugar.
              </p>
            )}
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[13px]">
              <span className="text-texto2">Âncora à mão: a narração em</span>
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
