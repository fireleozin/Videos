import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, ChevronDown, Loader2, ShieldCheck, Smartphone } from 'lucide-react'
import { apiDia } from '../api/diaADia'
import type { ItemCelularDia, LinkCelular, LinkCelularDia } from '../api/diaADia'
import { api, ehErroDeRede } from '../api/client'
import type { CorteBiblioteca } from '../api/types'
import { agoraHHMM, cx, diaISO } from '../lib/formato'
import { useToast } from './Toast'
import { Aviso, Botao, BotaoCopiar, Modal, Segmentado } from './ui'

/** H3: botão "Mandar para o celular" + janela com o QR. O link só vale enquanto a janela está aberta. */
export function BotaoCelular({ lote, item, titulo, tam = 'sm', variante = 'secundario', className, compacto }:
  { lote: string; item: string; titulo: string; tam?: 'sm' | 'md'; variante?: 'secundario' | 'fantasma'; className?: string; compacto?: boolean }) {
  const [aberto, setAberto] = useState(false)
  return (
    <>
      {compacto ? (
        <button type="button" onClick={() => setAberto(true)} title="Mandar para o celular (QR, pelo Wi-Fi de casa)" aria-label="Mandar para o celular"
          className={className}><Smartphone className="h-4 w-4" /></button>
      ) : (
        <Botao tam={tam} variante={variante} icone={Smartphone} className={className} onClick={() => setAberto(true)}
          title="Mostra um QR para baixar o vídeo no celular pelo Wi-Fi de casa">Mandar para o celular</Botao>
      )}
      {aberto && <JanelaQR lote={lote} item={item} titulo={titulo} fechar={() => setAberto(false)} />}
    </>
  )
}

function JanelaQR({ lote, item, titulo, fechar }: { lote: string; item: string; titulo: string; fechar: () => void }) {
  const [link, setLink] = useState<LinkCelular | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [baixou, setBaixou] = useState(false)
  const [expirou, setExpirou] = useState(false)
  const [agora, setAgora] = useState(Date.now())
  const token = useRef<string | null>(null)

  useEffect(() => {
    let vivo = true
    apiDia.abrirCelular(lote, item)
      .then((l) => { if (!vivo) { void apiDia.fecharCelular(l.token).catch(() => {}); return } token.current = l.token; setLink(l) })
      .catch((e) => vivo && setErro(ehErroDeRede(e) ? 'O app está fechado.' : String(e?.message ?? e)))
    return () => {
      vivo = false
      if (token.current) void apiDia.fecharCelular(token.current).catch(() => {})   // fechou a janela: o link morre
    }
  }, [lote, item])

  // "ainda aberta" a cada 15 s (sem esse sinal o app derruba o link em 45 s)
  useEffect(() => {
    if (!link) return
    const t = setInterval(async () => {
      setAgora(Date.now())
      try {
        const r = await apiDia.manterCelular(link.token)
        if (r.baixou) setBaixou(true)
      } catch { setExpirou(true) }
    }, 15000)
    const r = setInterval(() => setAgora(Date.now()), 1000)
    return () => { clearInterval(t); clearInterval(r) }
  }, [link])

  const resta = link ? Math.max(0, Math.round(link.expira_em - agora / 1000)) : 0
  const acabou = expirou || (link != null && resta <= 0)
  const src = link?.qr_svg && link.qr_svg.trimStart().startsWith('<svg') ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(link.qr_svg)}` : null

  return (
    <Modal aberto fechar={fechar} titulo="Mandar para o celular" largura="max-w-[480px]">
      <p className="-mt-1 truncate text-[13px] text-texto2" title={titulo}>{titulo}</p>
      {!link && !erro && <div className="flex h-[260px] items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-texto3" /></div>}
      {erro && <Aviso tipo="erro" className="mt-4" titulo="Não deu para abrir o link">{erro}</Aviso>}
      {link && (
        <div className="mt-4 grid grid-cols-[200px_minmax(0,1fr)] items-start gap-5">
          <div className={cx('relative overflow-hidden rounded-xl border border-linha2 bg-white p-2', acabou && 'opacity-25')}>
            {src ? <img src={src} alt="QR code do link do vídeo" className="aspect-square w-full [image-rendering:pixelated]" />
              : <div className="flex aspect-square items-center justify-center text-center text-[12px] text-black">QR indisponível: digite o endereço ao lado</div>}
          </div>
          <ol className="space-y-2.5 text-[13px] leading-5 text-texto2">
            <li className="flex gap-2"><span className="num mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-painel3 text-[11px] font-semibold text-texto">1</span><span>Celular no <span className="font-medium text-texto">mesmo Wi-Fi</span> do PC.</span></li>
            <li className="flex gap-2"><span className="num mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-painel3 text-[11px] font-semibold text-texto">2</span><span>Abra a câmera do celular e aponte para o QR.</span></li>
            <li className="flex gap-2"><span className="num mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-painel3 text-[11px] font-semibold text-texto">3</span><span>Toque em <span className="font-medium text-texto">Baixar o vídeo</span>. No iPhone: segure o vídeo › Salvar.</span></li>
            <li className="break-all rounded-lg bg-painel2 px-2.5 py-1.5 font-mono text-[12px] text-texto2" title="Ou digite este endereço no navegador do celular">{link.url}</li>
          </ol>
        </div>
      )}
      {link && (
        <div className="mt-4 flex items-center gap-2 text-[13px]">
          {baixou ? <span className="flex items-center gap-1.5 font-medium text-sucesso"><CheckCircle2 className="h-4 w-4" />O celular já abriu o vídeo.</span>
            : acabou ? <span className="font-medium text-atencao">O link expirou. Feche e abra de novo.</span>
            : <span className="num text-texto2">O link vale enquanto esta janela estiver aberta (no máximo mais {Math.max(1, Math.ceil(resta / 60))} min).</span>}
        </div>
      )}
      <details className="mt-4 rounded-xl border border-linha bg-painel2 text-[13px] leading-5 text-texto2">
        <summary className="cursor-pointer select-none px-3.5 py-2.5 font-medium text-texto">Não abriu no celular?</summary>
        <div className="space-y-2 border-t border-linha px-3.5 py-3">
          <p>Na 1ª vez, o <span className="font-medium text-texto">Firewall do Windows</span> pergunta se o app pode usar a rede. Marque só <span className="font-medium text-texto">Redes privadas</span> e clique em Permitir. Se clicou em Cancelar: Iniciar › “Permitir um aplicativo pelo Firewall” › Python › marque Privada.</p>
          <p>Confira se o celular não está nos dados móveis (4G/5G) nem num Wi-Fi de visitantes, e se a rede do PC está como “Rede privada” no Windows.</p>
        </div>
      </details>
      <p className="mt-3 flex items-start gap-1.5 text-[12px] leading-4 text-texto3">
        <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />
        Só aparelhos da sua rede de casa conseguem abrir, com um código que muda a cada vez. Fechou a janela, o link para de funcionar.
      </p>
      <div className="mt-5 flex justify-end"><Botao variante="primario" onClick={fechar}>Fechar</Botao></div>
    </Modal>
  )
}

// ------------------------------------------------------------------ 1.4.1: o dia inteiro num QR só
/** Abre o link do dia, avisa a cada 15 s que a janela continua aberta e fecha o link ao sair. */
function useLinkDia(data: string) {
  const [link, setLink] = useState<LinkCelularDia | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [baixou, setBaixou] = useState(false)
  const [expirou, setExpirou] = useState(false)
  const [agora, setAgora] = useState(Date.now())
  const token = useRef<string | null>(null)
  useEffect(() => {
    let vivo = true
    apiDia.abrirCelularDia(data)
      .then((l) => { if (!vivo) { void apiDia.fecharCelular(l.token).catch(() => {}); return } token.current = l.token; setLink(l) })
      .catch((e) => vivo && setErro(ehErroDeRede(e) ? 'O app está fechado.' : String(e?.message ?? e)))
    return () => {
      vivo = false
      if (token.current) void apiDia.fecharCelular(token.current).catch(() => {})
    }
  }, [data])
  useEffect(() => {
    if (!link) return
    const t = setInterval(async () => {
      try { const r = await apiDia.manterCelular(link.token); if (r.baixou) setBaixou(true) } catch { setExpirou(true) }
    }, 15000)
    const r = setInterval(() => setAgora(Date.now()), 1000)
    return () => { clearInterval(t); clearInterval(r) }
  }, [link])
  const fim = link ? (link.expira_em ?? link.expira ?? 0) : 0
  const resta = link ? Math.max(0, Math.round(fim - agora / 1000)) : 0
  return { link, erro, baixou, acabou: expirou || (link != null && resta <= 0), resta }
}

const amanhaISO = () => diaISO(new Date(Date.now() + 864e5))
/** À noite os horários de hoje já passaram: a janela abre em amanhã. `dias`: quais dos dois têm vídeo pronto. */
const passouDeHoje = (ultimo: string) => agoraHHMM() >= (ultimo || '21:00')

/** "Mandar o dia para o celular": um QR com os vídeos prontos de hoje ou de amanhã e os textos de cada post para copiar. */
export function BotaoCelularDia({ cortes, tam = 'sm', variante = 'secundario', className }:
  { cortes: CorteBiblioteca[]; tam?: 'sm' | 'md'; variante?: 'secundario' | 'fantasma'; className?: string }) {
  const [aberto, setAberto] = useState(false)
  const doDia = (dia: string) => cortes.filter((c) => (c.dia ?? diaISO(new Date(c.criado * 1000))) === dia && !c.descartado && !c.postado)
  const hoje = doDia(diaISO()), amanha = doDia(amanhaISO())
  if (!hoje.length && !amanha.length && !aberto) return null
  const ultimo = hoje.map((c) => c.horario).filter(Boolean).sort().slice(-1)[0] ?? ''
  return (
    <>
      <Botao tam={tam} variante={variante} icone={Smartphone} className={className} onClick={() => setAberto(true)}
        title="Um QR só com todos os vídeos prontos do dia, cada um com os textos para copiar no celular">
        Mandar o dia para o celular
      </Botao>
      {aberto && <JanelaDia comeca={amanha.length && (!hoje.length || passouDeHoje(ultimo)) ? 'amanhã' : 'hoje'} fechar={() => setAberto(false)} />}
    </>
  )
}

function JanelaDia({ comeca, fechar }: { comeca: 'hoje' | 'amanhã'; fechar: () => void }) {
  const [dia, setDia] = useState(comeca)
  return (
    <Modal aberto fechar={fechar} titulo="Mandar o dia para o celular" largura="max-w-[720px]">
      <Segmentado<'hoje' | 'amanhã'> valor={dia} mudar={setDia} opcoes={[{ valor: 'hoje', rotulo: 'Hoje' }, { valor: 'amanhã', rotulo: 'Amanhã' }]} />
      <ConteudoDia key={dia} data={dia === 'hoje' ? diaISO() : amanhaISO()} rotuloDia={dia} fechar={fechar} />
    </Modal>
  )
}

/** "Já programei no Instagram": marca os vídeos deste dia de uma vez (senão a tela Hoje cobra de novo). */
function JaProgramei({ itens }: { itens: ItemCelularDia[] }) {
  const toast = useToast()
  const [feitas, setFeitas] = useState<string[]>([])
  const [salvando, setSalvando] = useState<string | null>(null)
  const redes = ['reels', 'tiktok'].filter((r) => itens.some((i) => i.falta?.includes(r)))
  if (!redes.length) return null
  async function marcar(r: string) {
    setSalvando(r)
    try {
      for (const i of itens) if (i.falta?.includes(r) && i.lote && i.item_id) await api.editarCorte(i.lote, i.item_id, { postado_em: { [r]: true } })
      setFeitas((f) => [...f, r])
      toast.ok(`Marcados como postados no ${r === 'reels' ? 'Instagram' : 'TikTok'}.`)
    } catch (e) { toast.erro(e) } finally { setSalvando(null) }
  }
  return (
    <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-linha bg-painel2/40 px-3 py-2.5 text-[13px] text-texto2">
      <span className="min-w-[180px] flex-1">Terminou de programar no celular? Marque aqui, para a tela Hoje não cobrar de novo.</span>
      {redes.map((r) => <Botao key={r} tam="sm" icone={CheckCircle2} carregando={salvando === r} disabled={!!salvando || feitas.includes(r)} onClick={() => void marcar(r)}>
        {feitas.includes(r) ? 'Marcado' : 'Programei todos'} no {r === 'reels' ? 'Instagram' : 'TikTok'}</Botao>)}
    </div>
  )
}

function ConteudoDia({ data, rotuloDia, fechar }: { data: string; rotuloDia: string; fechar: () => void }) {
  const { link, erro, baixou, acabou, resta } = useLinkDia(data)
  const [abertoItem, setAbertoItem] = useState<number | null>(0)
  const src = link?.qr_svg && link.qr_svg.trimStart().startsWith('<svg') ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(link.qr_svg)}` : null
  const itens = link?.itens ?? []
  return (
    <>
      <p className="mt-3 text-[13px] leading-5 text-texto2">
        Um QR só, com os vídeos prontos de {rotuloDia}. No celular, cada vídeo tem “Baixar” e “Copiar tudo”, e o passo a passo para deixar programado no Instagram.
      </p>
      {!link && !erro && <div className="flex h-[260px] items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-texto3" /></div>}
      {erro && <Aviso tipo="erro" className="mt-4" titulo="Não deu para abrir o link">{erro}</Aviso>}
      {link && (
        <div className="mt-4 grid grid-cols-1 items-start gap-5 sm:grid-cols-[200px_minmax(0,1fr)]">
          <div>
            <div className={cx('relative mx-auto w-[200px] overflow-hidden rounded-xl border border-linha2 bg-white p-2', acabou && 'opacity-25')}>
              {src ? <img src={src} alt="QR code do link com os vídeos do dia" className="aspect-square w-full [image-rendering:pixelated]" />
                : <div className="flex aspect-square items-center justify-center text-center text-[12px] text-black">QR indisponível: digite o endereço abaixo</div>}
            </div>
            <ol className="mt-3 space-y-2 text-[13px] leading-5 text-texto2">
              <li className="flex gap-2"><span className="num mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-painel3 text-[11px] font-semibold text-texto">1</span><span>Celular no <span className="font-medium text-texto">mesmo Wi-Fi</span> do PC.</span></li>
              <li className="flex gap-2"><span className="num mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-painel3 text-[11px] font-semibold text-texto">2</span><span>Aponte a câmera do celular para o QR.</span></li>
            </ol>
            <p className="mt-2 break-all rounded-lg bg-painel2 px-2.5 py-1.5 font-mono text-[12px] text-texto2" title="Ou digite este endereço no navegador do celular">{link.url}</p>
          </div>
          <div className="min-w-0">
            <div className="mb-1.5 flex items-baseline justify-between gap-2">
              <span className="text-[13px] font-medium text-texto">{itens.length} {itens.length === 1 ? 'vídeo' : 'vídeos'} de {rotuloDia}</span>
              <span className="text-[12px] text-texto3">os mesmos textos aparecem no celular</span>
            </div>
            {!itens.length && <p className="rounded-lg border border-linha px-3 py-4 text-center text-[13px] text-texto2">Nenhum vídeo pronto neste dia.</p>}
            <ul className="space-y-1.5">
              {itens.map((it, i) => {
                const ab = abertoItem === i
                const textos: [string, string][] = ([['Título', it.titulo], ['Descrição', it.descricao], ['Hashtags', it.hashtags], ['Comentário para fixar', it.comentario]] as [string, string][]).filter(([, v]) => v?.trim())
                return (
                  <li key={i} className="rounded-xl border border-linha bg-painel2/40">
                    <button type="button" onClick={() => setAbertoItem(ab ? null : i)} aria-expanded={ab}
                      className="flex min-h-11 w-full items-center gap-2.5 px-3 py-2 text-left">
                      <span className="num w-11 shrink-0 text-[13px] font-semibold text-texto2">{it.horario || '—'}</span>
                      <span className="min-w-0 flex-1 truncate text-[13px] text-texto" title={it.titulo}>{it.titulo || 'Sem título'}{it.versao === 'longa' ? ' (vídeo longo)' : it.versao === 'curta' ? ' (versão curta)' : ''}</span>
                      <ChevronDown className={cx('h-4 w-4 shrink-0 text-texto3 transition-transform', ab && 'rotate-180')} aria-hidden />
                    </button>
                    {ab && (
                      <div className="space-y-2 border-t border-linha px-3 py-2.5">
                        {textos.map(([rot, v]) => (
                          <div key={rot} className="flex items-start gap-2">
                            <div className="min-w-0 flex-1">
                              <div className="text-[12px] text-texto3">{rot}</div>
                              <p className="whitespace-pre-line break-words text-[13px] leading-5 text-texto">{v}</p>
                            </div>
                            <BotaoCopiar texto={v} rotulo="Copiar" variante="fantasma" />
                          </div>
                        ))}
                      </div>
                    )}
                  </li>
                )
              })}
            </ul>
          </div>
        </div>
      )}
      {link && (
        <div className="mt-4 flex items-center gap-2 text-[13px]">
          {baixou ? <span className="flex items-center gap-1.5 font-medium text-sucesso"><CheckCircle2 className="h-4 w-4" />O celular já abriu a lista.</span>
            : acabou ? <span className="font-medium text-atencao">O link expirou. Feche e abra de novo.</span>
            : <span className="num text-texto2">O link vale enquanto esta janela estiver aberta (no máximo mais {Math.max(1, Math.ceil(resta / 60))} min).</span>}
        </div>
      )}
      {link && <JaProgramei itens={itens} />}
      <p className="mt-3 flex items-start gap-1.5 text-[12px] leading-4 text-texto3">
        <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />
        Só aparelhos da sua rede de casa conseguem abrir, com um código que muda a cada vez. Fechou a janela, o link para de funcionar.
      </p>
      <div className="mt-5 flex justify-end"><Botao variante="primario" onClick={fechar}>Fechar</Botao></div>
    </>
  )
}
