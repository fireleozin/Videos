// 1.6.1 (D1): destino da edição completa (YouTube, Reels/TikTok/Shorts ou os dois) e a revisão da versão curta até 2:59.
// O app escolhe o que sai (os trechos mais fracos); aqui a pessoa vê a lista e devolve ou tira de novo, com o total ao vivo.
import { useEffect, useState } from 'react'
import { ChevronDown, RotateCcw, Scissors, Smartphone } from 'lucide-react'
import { apiCurta, DESTINOS } from '../../api/curta'
import type { Destino, EstadoCurta, MudancaCurta } from '../../api/curta'
import { Aviso, Botao, Cartao, Segmentado, Selo } from '../../components/ui'
import { useToast } from '../../components/Toast'
import { cx, mmss } from '../../lib/formato'

/** 1.6.1: só a versão curta não saiu. A longa continua pronta; "Tentar de novo" gera só a curta. */
export function AvisoCurtaFalhou({ loteId, motivo, className, aoTentar, mantida }:
  { loteId: string; motivo: string; className?: string; aoTentar?: () => void
    /** 1.6.3: já havia uma versão curta, e ela continua valendo (só a nova tentativa falhou) */
    mantida?: boolean }) {
  return (
    <Aviso tipo={mantida ? 'info' : 'alerta'} className={className} titulo={mantida ? 'A nova versão curta não saiu' : 'A versão curta não saiu'}
      acao={<BotaoTentarCurta loteId={loteId} aoTentar={aoTentar} />}>
      {motivo.replace(/[.!?…]+\s*$/, '')}. {mantida ? 'A versão curta anterior continua valendo, e o vídeo longo também.' : 'O vídeo longo continua pronto.'}
    </Aviso>
  )
}

/** "Tentar de novo a versão curta" (gera só a curta; o vídeo longo fica como está). */
export function BotaoTentarCurta({ loteId, aoTentar }: { loteId: string; aoTentar?: () => void }) {
  const toast = useToast()
  const [estado, setEstado] = useState<'parado' | 'pedindo' | 'pedido'>('parado')
  async function tentar() {
    setEstado('pedindo')
    try {
      await apiCurta.gerar(loteId)
      setEstado('pedido')
      toast.ok('Gerando de novo só a versão curta. O vídeo longo continua pronto.')
      aoTentar?.()
    } catch (err) {
      setEstado('parado')
      toast.erro(err)
    }
  }
  return estado === 'pedido' ? <span className="px-1 text-[13px] text-texto2">Gerando…</span>
    : <Botao tam="sm" icone={RotateCcw} carregando={estado === 'pedindo'} onClick={tentar}>Tentar de novo a versão curta</Botao>
}

export function VersaoCurta({ loteId, bloqueado, aoEstado, className }:
  { loteId: string; bloqueado?: boolean; aoEstado?: (e: EstadoCurta | null) => void; className?: string }) {
  const toast = useToast()
  const [est, setEst] = useState<EstadoCurta | null>(null)
  const [ocupado, setOcupado] = useState<string | null>(null)
  const [verLista, setVerLista] = useState(false)       // 1.6.2: "O que saiu" começa fechado
  useEffect(() => { aoEstado?.(est) }, [est]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let ativo = true
    apiCurta.ver(loteId).then((r) => { if (ativo) setEst(r) }).catch(() => { /* lote sem edição: não mostra */ })
    return () => { ativo = false }
  }, [loteId])

  async function mudar(m: MudancaCurta, chave: string) {
    setOcupado(chave)
    try {
      setEst(await apiCurta.mudar(loteId, m))
    } catch (err) {
      toast.erro(err)
    } finally {
      setOcupado(null)
    }
  }

  if (!est) return null
  const vc = est.destino !== 'youtube' ? est.versao_curta : null
  const tirou = vc ? vc.total_longo - vc.total_curto : 0
  const passou = !!vc && vc.total_curto > est.limite
  const ajuda = DESTINOS.find((d) => d.valor === est.destino)?.ajuda

  return (
    <Cartao className={cx('p-5', className)}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold"><Smartphone className="h-4 w-4 text-texto2" />Para onde vai este vídeo</h3>
          <p className="mt-0.5 text-[13px] text-texto2">{ajuda} O Instagram só recomenda para quem não segue vídeos de até 3 min.</p>
        </div>
        <div aria-disabled={bloqueado || undefined} title={bloqueado ? 'Espere o vídeo terminar de ser gerado para trocar.' : undefined}
          className={cx(bloqueado && 'pointer-events-none opacity-50', ocupado === 'destino' && 'opacity-70')}>
          <Segmentado tam="sm" valor={est.destino} mudar={(d: Destino) => { if (!bloqueado && !ocupado && d !== est.destino) void mudar({ destino: d }, 'destino') }}
            opcoes={DESTINOS.map((d) => ({ valor: d.valor, rotulo: d.rotulo }))} />
        </div>
      </div>

      {est.erro_curta && est.destino === 'os_dois' && <AvisoCurtaFalhou loteId={loteId} motivo={est.erro_curta} mantida={est.arquivo_curto} className="mt-4" />}
      {vc && (
        <div className="mt-4 border-t border-linha pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-[14px]">
              <Scissors className="h-4 w-4 text-texto2" />
              <span className="font-semibold tabular-nums">Versão curta: {mmss(vc.total_curto)}</span>
              <span className="tabular-nums text-texto2">(tirou {mmss(tirou)} de {mmss(vc.total_longo)})</span>
              <Selo cor={passou ? 'amarelo' : 'verde'}>{passou ? 'passa de 2:59' : 'cabe em 2:59'}</Selo>
            </div>
            <Botao tam="sm" variante="fantasma" icone={RotateCcw} carregando={ocupado === 'refazer'} disabled={bloqueado || !!ocupado}
              onClick={() => mudar({ refazer: true }, 'refazer')}>Deixar o app escolher de novo</Botao>
          </div>
          {vc.aviso && (
            <Aviso tipo="alerta" className="mt-3"
              acao={vc.sugestao ? <Botao tam="sm" disabled={bloqueado || !!ocupado} carregando={ocupado === `t${vc.sugestao.id}`}
                onClick={() => mudar({ tirar: vc.sugestao!.id }, `t${vc.sugestao!.id}`)}>Tirar este</Botao> : undefined}>
              {vc.aviso}
              {vc.sugestao && <span className="mt-1 block">Sugestão: tirar “{vc.sugestao.texto || 'silêncio'}” ({mmss(vc.sugestao.ini)}).</span>}
            </Aviso>
          )}
          {vc.removidos.length === 0
            ? <p className="mt-3 text-[13px] text-texto2">O vídeo já cabe em 2:59: nada precisou sair.</p>
            : (
              <>
                <button type="button" aria-expanded={verLista} aria-controls="vc-o-que-saiu" onClick={() => setVerLista((v) => !v)}
                  className="mt-3 flex h-8 items-center gap-1.5 rounded-lg px-1.5 -ml-1.5 text-[13px] font-medium text-texto2 hover:bg-painel2 hover:text-texto">
                  <ChevronDown className={cx('h-4 w-4 transition-transform', verLista && 'rotate-180')} aria-hidden />
                  {verLista ? 'Esconder o que saiu' : `Ver o que saiu (${vc.removidos.length} ${vc.removidos.length === 1 ? 'trecho' : 'trechos'})`}
                </button>
                {verLista && <>
                <p className="mt-1 text-[13px] text-texto2">O vídeo e a narração saem juntos; legendas, bipes, placas e música acompanham. Os tempos são do vídeo longo.</p>
                <ul id="vc-o-que-saiu" className="mt-2 max-h-72 divide-y divide-linha overflow-y-auto rounded-xl border border-linha">
                  {vc.removidos.map((r) => (
                    <li key={r.id} className={cx('flex items-center gap-3 px-3.5 py-2.5', r.devolvido && 'opacity-60')}>
                      <span className="w-[92px] shrink-0 font-mono text-[12px] tabular-nums text-texto2">{mmss(r.ini)}–{mmss(r.fim)}</span>
                      <div className="min-w-0 flex-1">
                        <div className={cx('truncate text-[13px]', r.devolvido && 'line-through')} title={r.texto}>{r.texto ? `“${r.texto}”` : 'Silêncio'}</div>
                        <div className="text-[12px] text-texto2">{r.devolvido ? 'devolvido: fica no vídeo' : `${r.motivo} · ${Math.round(r.fim - r.ini)} s`}</div>
                      </div>
                      <Botao tam="sm" variante="secundario" disabled={bloqueado || !!ocupado} carregando={ocupado === r.id}
                        onClick={() => mudar(r.devolvido ? { tirar: r.id } : { devolver: r.id }, r.id)}>
                        {r.devolvido ? 'Tirar de novo' : 'Devolver'}
                      </Botao>
                    </li>
                  ))}
                </ul>
                </>}
              </>
            )}
          <p className="mt-2 text-[12px] text-texto2">Nunca acelera a fala nem enche de silêncio. Arquivos: {est.destino === 'os_dois' ? '…_youtube.mp4 e …_reels.mp4' : '…_reels.mp4'}.</p>
        </div>
      )}
    </Cartao>
  )
}
