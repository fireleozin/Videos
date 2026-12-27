import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, BarChart3, Bell, BellOff, CalendarClock, CalendarPlus, ExternalLink, HardDrive, Layers3, Send, Trash2 } from 'lucide-react'
import { apiDia, textoDias } from '../api/diaADia'
import type { Estoque, PendenteResultado, ResumoDisco } from '../api/diaADia'
import type { CorteBiblioteca } from '../api/types'
import { cx, gb, plural, rotuloDia } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { linkPublicar } from '../lib/publicar'
import { Miniatura } from './Midia'
import { ResultadoDoPost } from './PosPostagem'
import { useToast } from './Toast'
import { Botao, BotaoCopiar, Cartao, Modal, useConfirmar } from './ui'

const lerLocal = (k: string) => { try { return localStorage.getItem(k) } catch { return null } }
const gravarLocal = (k: string, v: string) => { try { localStorage.setItem(k, v) } catch { /* sem armazenamento */ } }
const minutos = (hhmm: string) => { const [h, m] = hhmm.split(':').map(Number); return h * 60 + (m || 0) }

// ------------------------------------------------------------------ H7: lembrete na hora de cada post
const EVENTO_AVISO = 'estudio:aviso-postagem'
const avisoLigado = () => lerLocal('avisar_postagem') === '1' && typeof Notification !== 'undefined' && Notification.permission === 'granted'

/** Liga/desliga o aviso do Windows na hora de cada post (fica no cabeçalho de "O que postar hoje"). */
export function BotaoAvisoPostagem() {
  const [avisar, setAvisar] = useState(avisoLigado)
  useEffect(() => {
    const f = () => setAvisar(avisoLigado())
    window.addEventListener(EVENTO_AVISO, f)
    return () => window.removeEventListener(EVENTO_AVISO, f)
  }, [])
  if (typeof Notification === 'undefined') return null
  const mudar = async (ligar: boolean) => {
    const ok = ligar && (Notification.permission === 'granted' || (await Notification.requestPermission()) === 'granted')
    gravarLocal('avisar_postagem', ok ? '1' : '0')
    setAvisar(ok)
    window.dispatchEvent(new Event(EVENTO_AVISO))
  }
  return (
    <button type="button" onClick={() => mudar(!avisar)} aria-pressed={avisar}
      title={avisar ? 'O Windows avisa na hora de cada post (com o app aberto). Clique para desligar.' : 'O Windows avisa na hora de cada post (com o app aberto)'}
      className={cx('inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] font-medium hover:bg-painel2', avisar ? 'text-texto' : 'text-texto2 hover:text-texto')}>
      {avisar ? <><Bell className="h-3.5 w-3.5 text-sucesso" />Aviso na hora: ligado</> : <><BellOff className="h-3.5 w-3.5" />Avisar na hora</>}
    </button>
  )
}

/** Faixa "Hora de postar" (10 min antes até 1 h depois do horário) com o texto pronto, e aviso do Windows opcional. */
export function LembreteDaHora({ hoje, agora, horarios, porHorario, completo }:
  { hoje: string; agora: string; horarios: string[]; porHorario: Map<string, CorteBiblioteca[]>; completo: (c: CorteBiblioteca) => boolean }) {
  const [avisar, setAvisar] = useState(avisoLigado)
  useEffect(() => {
    const f = () => setAvisar(avisoLigado())
    window.addEventListener(EVENTO_AVISO, f)
    return () => window.removeEventListener(EVENTO_AVISO, f)
  }, [])
  const ag = minutos(agora)
  const slot = horarios.find((h) => ag >= minutos(h) - 10 && ag <= minutos(h) + 60 && (porHorario.get(h) ?? []).some((c) => !completo(c)))
  const item = slot ? (porHorario.get(slot) ?? []).find((c) => !completo(c)) : undefined

  // aviso do Windows (notificação do navegador) uma vez por horário
  useEffect(() => {
    if (!avisar || !slot || !item || typeof Notification === 'undefined' || Notification.permission !== 'granted') return
    if (ag < minutos(slot)) return
    const chave = `avisou_${hoje}_${slot}`
    if (lerLocal(chave)) return
    gravarLocal(chave, '1')
    try { new Notification(`Hora de postar (${slot})`, { body: item.titulo, tag: chave }) } catch { /* sem suporte */ }
  }, [avisar, slot, item, ag, hoje])

  if (!slot || !item) return null
  const texto = [item.titulo, item.legenda_completa].filter(Boolean).join('\n\n')
  const antes = ag < minutos(slot)
  return (
    <div role="status" className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-card border border-primario-borda bg-primario-fundo px-4 py-3">
      <Miniatura src={item.miniatura_url} className="h-14 w-8 shrink-0 rounded-md" vertical />
      <div className="min-w-0 flex-1">
        <div className="text-[13px] font-semibold text-primario-claro">{antes ? `Daqui a pouco: ${slot}` : `Hora de postar · ${slot}`}</div>
        <div className="truncate text-[14px] font-medium text-texto">{item.titulo}</div>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <BotaoCopiar texto={texto} rotulo="Copiar o texto" variante="primario" />
        <Link to={linkPublicar(item)}
          className="inline-flex h-8 items-center gap-1.5 rounded-[10px] border border-linha2 bg-painel px-2.5 text-[13px] font-medium text-texto hover:bg-painel2"><Send className="h-3.5 w-3.5" />Publicar</Link>
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ H7: guia de agendar o dia (ferramentas grátis)
const GUIA = [
  { rede: 'TikTok', onde: 'TikTok Studio no computador (tiktok.com/tiktokstudio/upload)', como: 'Suba o vídeo, cole o texto, ligue “Agendar” e escolha o horário (até 10 dias à frente).', url: 'https://www.tiktok.com/tiktokstudio/upload' },
  { rede: 'Instagram', onde: 'No próprio Instagram, pelo celular (conta profissional, sem Facebook)', como: 'Mande o dia para o celular (botão “Mandar o dia para o celular”, na tela Hoje) e baixe os vídeos. No Instagram: novo Reel › cole o texto › Configurações avançadas › “Programar” › escolha o horário (até 75 dias à frente).', url: 'https://help.instagram.com/439971288310029' },
  { rede: 'Facebook', onde: 'Meta Business Suite (business.facebook.com), grátis', como: 'Criar Reel › suba o vídeo › cole o texto › “Programar” no horário.', url: 'https://business.facebook.com/latest/reels_composer' },
  { rede: 'YouTube Shorts', onde: 'YouTube Studio (studio.youtube.com)', como: 'Criar › Enviar vídeos › cole título e descrição › Visibilidade › “Programar”.', url: 'https://studio.youtube.com' },
]

export function GuiaAgendar({ className }: { className?: string }) {
  const [aberto, setAberto] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setAberto(true)}
        className={cx('flex w-full items-center gap-3 rounded-card border border-linha bg-painel p-4 text-left hover:border-linha2 hover:bg-painel2', className)}>
        <CalendarPlus className="h-5 w-5 shrink-0 text-texto2" />
        <span className="min-w-0 flex-1 text-[13px] leading-5">
          <span className="block font-medium text-texto">Agendar o dia inteiro de uma vez</span>
          <span className="text-texto2">Guia rápido das ferramentas grátis de cada rede (TikTok, Instagram, Facebook e YouTube).</span>
        </span>
        <ArrowRight className="h-4 w-4 shrink-0 text-texto3" />
      </button>
      <Modal aberto={aberto} fechar={() => setAberto(false)} titulo="Agendar o dia nas redes" largura="max-w-lg">
        <p className="-mt-1 text-[13px] leading-5 text-texto2">Em uns 15 minutos dá para deixar os cortes de amanhã programados: eles saem na hora certa com o PC desligado. Para cada vídeo: abra a ferramenta, suba o arquivo (Meus cortes › Mostrar no Explorador), use “Copiar tudo” em Publicar e escolha o horário sugerido.</p>
        <ol className="mt-4 space-y-3">
          {GUIA.map((g, i) => (
            <li key={g.rede} className="flex gap-3 rounded-xl border border-linha bg-painel2 px-3.5 py-3">
              <span className="num flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-painel3 text-[12px] font-semibold">{i + 1}</span>
              <div className="min-w-0 flex-1 text-[13px] leading-5">
                <div className="font-medium text-texto">{g.rede}</div>
                <div className="text-texto2">{g.onde}</div>
                <div className="mt-1 text-texto2">{g.como}</div>
              </div>
              <a href={g.url} target="_blank" rel="noreferrer" className="inline-flex h-8 shrink-0 items-center gap-1 self-center rounded-lg px-2 text-[13px] text-texto2 hover:bg-painel3 hover:text-texto"><ExternalLink className="h-3.5 w-3.5" />Abrir</a>
            </li>
          ))}
        </ol>
        <p className="mt-4 text-[12px] leading-4 text-texto3">Depois de programar, marque “Já postei” em cada rede no app: assim a tela Hoje não avisa de novo. Com o app aberto, a faixa “Hora de postar” lembra na hora certa.</p>
        <div className="mt-5 flex justify-end"><Botao variante="primario" onClick={() => setAberto(false)}>Entendi</Botao></div>
      </Modal>
    </>
  )
}

// ------------------------------------------------------------------ P1: estoque de cortes entre dias
export function CartaoEstoque({ hoje, agora, aoMudar }: { hoje: string; agora: string; aoMudar: () => void }) {
  const toast = useToast()
  const { dados, recarregar } = useDados(() => apiDia.estoque(hoje, agora), [hoje, agora.slice(0, 2)], 120000)
  const [ver, setVer] = useState(false)
  const [aplicando, setAplicando] = useState(false)
  const e: Estoque | undefined = dados
  if (!e || (!e.sobras.length && !e.conflitos.length)) return null
  const n = e.mudancas.length

  async function aplicar() {
    if (!e) return
    setAplicando(true)
    try {
      const r = await apiDia.aplicarEstoque(e.mudancas)
      toast.ok(`${plural(r.movidos, 'vídeo reagendado', 'vídeos reagendados')}.`)
      setVer(false)
      recarregar()
      aoMudar()
    } catch (x) { toast.erro(x) } finally { setAplicando(false) }
  }
  return (
    <Cartao className="p-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Layers3 className="h-5 w-5 shrink-0 text-atencao" aria-hidden />
        <div className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
          {/* o número do cartão é o mesmo da lista da janela (sobras + os que saem dos horários com dois lotes) */}
          {n > 0 && <div className="font-medium text-texto">{plural(n, 'vídeo para reagendar', 'vídeos para reagendar')}</div>}
          {e.sobras.length > 0 && <div>{plural(e.sobras.length, 'sobrou', 'sobraram')} de horários que já passaram, sem postar.</div>}
          {e.conflitos.map((c) => (
            <div key={c.dia + c.horario}>Dois lotes no mesmo horário: {rotuloDia(c.dia) || c.dia} às <span className="num">{c.horario}</span> ({c.itens.length} vídeos).</div>
          ))}
        </div>
        {n > 0 && <Botao tam="sm" variante="primario" icone={CalendarClock} onClick={() => setVer(true)} title="Agendar as sobras para o próximo dia livre (e separar os lotes que caíram no mesmo horário)">Ver e reagendar ({n})</Botao>}
      </div>
      <Modal aberto={ver} fechar={() => setVer(false)} titulo="Agendar as sobras para o próximo dia livre" largura="max-w-lg">
        <p className="-mt-1 text-[13px] leading-5 text-texto2">Cada vídeo vai para o próximo horário vago (os mais fortes nos horários de pico). O dia do lote não muda.</p>
        <ul className="mt-3 max-h-[320px] divide-y divide-linha overflow-y-auto rounded-xl border border-linha">
          {e.mudancas.map((m) => (
            <li key={m.lote + m.item_id} className="flex items-center gap-3 px-3.5 py-2.5 text-[13px]">
              <span className="min-w-0 flex-1 truncate text-texto" title={m.titulo}>{m.titulo}</span>
              <span className="num shrink-0 text-texto3 line-through">{m.de.dia ? (rotuloDia(m.de.dia) || m.de.dia) : ''} {m.de.horario}</span>
              <ArrowRight className="h-3.5 w-3.5 shrink-0 text-texto3" />
              <span className="num shrink-0 font-medium text-texto">{rotuloDia(m.para.dia) || m.para.dia} {m.para.horario}</span>
            </li>
          ))}
        </ul>
        {e.sem_vaga > 0 && <p className="mt-2 text-[12px] text-atencao">{plural(e.sem_vaga, 'vídeo ficou', 'vídeos ficaram')} sem vaga nas próximas 3 semanas.</p>}
        <div className="mt-5 flex justify-end gap-2">
          <Botao variante="fantasma" onClick={() => setVer(false)}>Cancelar</Botao>
          <Botao variante="primario" carregando={aplicando} onClick={aplicar}>Reagendar {plural(n, 'vídeo', 'vídeos')}</Botao>
        </div>
      </Modal>
    </Cartao>
  )
}

// ------------------------------------------------------------------ H2: lembrete do resultado
export function LembreteResultados() {
  const { dados, setDados } = useDados(apiDia.resultadosPendentes, [], 300000)
  const [aberto, setAberto] = useState<PendenteResultado | null>(null)
  const lista = useMemo(() => dados ?? [], [dados])
  if (!lista.length) return null
  return (
    <Cartao className="p-4">
      <div className="flex items-center gap-3">
        <BarChart3 className="h-5 w-5 shrink-0 text-info" aria-hidden />
        <div className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
          <span className="font-medium text-texto">Como foram os posts?</span> {plural(lista.length, 'vídeo postado há 2 dias ou mais', 'vídeos postados há 2 dias ou mais')} sem o resultado anotado.
        </div>
        <Botao tam="sm" onClick={() => setAberto(lista[0])}>Anotar</Botao>
      </div>
      <Modal aberto={!!aberto} fechar={() => setAberto(null)} titulo="Resultado do post" largura="max-w-md">
        {aberto && (
          <>
            <div className="-mt-1 flex items-center gap-3">
              <Miniatura src={aberto.miniatura_url} className="h-14 w-8 shrink-0 rounded-md" vertical />
              <div className="min-w-0 text-[13px]"><div className="line-clamp-2 font-medium text-texto">{aberto.titulo}</div>
                <div className="text-texto3">Postado há {aberto.postado_ha_dias} dias · soma de todas as redes</div></div>
            </div>
            <div className="mt-3">
              <ResultadoDoPost compacto lote={aberto.lote} item={aberto.item_id} resultado={null}
                aoSalvar={() => {
                  const resto = lista.filter((x) => !(x.lote === aberto.lote && x.item_id === aberto.item_id))
                  setDados(resto)
                  setAberto(resto[0] ?? null)
                }} />
            </div>
            <p className="mt-3 text-[12px] text-texto3">{lista.length > 1 ? `Depois deste, faltam ${lista.length - 1}.` : 'É o último.'} Dá para anotar depois em Meus cortes.</p>
          </>
        )}
      </Modal>
    </Cartao>
  )
}

// ------------------------------------------------------------------ P11: dias de disco e cópias de lotes postados
export function EspacoEmDias() {
  const toast = useToast()
  const confirmar = useConfirmar()
  const { dados, recarregar } = useDados(apiDia.disco, [], 600000)
  const [apagando, setApagando] = useState(false)
  const d: ResumoDisco | undefined = dados
  if (!d) return null
  const dias = textoDias(d.dias_restantes)
  async function apagar() {
    if (!d) return
    const ok = await confirmar({
      titulo: `Apagar ${gb(d.copias_gb)} de cópias?`,
      texto: <>Vão embora as cópias do cartão e as prévias de {plural(d.copias.length, 'lote já postado', 'lotes já postados')} ({d.copias.map((c) => c.nome).join(', ')}). Os <b>vídeos prontos ficam</b>. Se o cartão da câmera já foi formatado, essas cópias eram o único bruto: não dá para gerar de novo esses lotes.</>,
      confirmar: 'Apagar as cópias', perigo: true,
    })
    if (!ok) return
    setApagando(true)
    try {
      const r = await apiDia.apagarCopias(d.copias.map((c) => c.lote))
      toast.ok(`${gb(r.gb)} liberados.`)
      recarregar()
    } catch (e) { toast.erro(e) } finally { setApagando(false) }
  }
  return (
    <div className="mt-3 space-y-2 border-t border-linha pt-3 text-[12px] leading-[18px]">
      {dias && (
        <p className="flex items-center gap-1.5 text-texto2" title={d.gb_por_dia ? `Cada dia de gravação ocupou ~${gb(d.gb_por_dia)} (média de ${d.dias_medidos} dias), guardando 20 GB de folga.` : undefined}>
          <HardDrive className="h-3.5 w-3.5 shrink-0 text-texto3" aria-hidden /><span>{dias.antes}<span className={cx('font-medium', (d.dias_restantes ?? 1) <= 0 ? 'text-erro' : 'text-texto')}>{dias.destaque}</span>{dias.depois}</span>
        </p>
      )}
      {d.copias.length > 0 && (
        <div className="flex items-center gap-2 rounded-lg bg-painel2 px-2.5 py-2">
          <span className="min-w-0 flex-1 text-texto2"><span className="font-medium text-texto">{gb(d.copias_gb)}</span> em cópias de {plural(d.copias.length, 'lote já postado', 'lotes já postados')}.</span>
          <Botao tam="sm" variante="fantasma" icone={Trash2} carregando={apagando} onClick={apagar}>Apagar</Botao>
        </div>
      )}
    </div>
  )
}
