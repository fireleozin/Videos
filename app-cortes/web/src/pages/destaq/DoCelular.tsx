// "Trazer do celular": a pessoa aponta a câmera para o código e manda os vídeos pela rede Wi-Fi. O recebimento só existe
// enquanto esta parte está aberta; o que já chegou inteiro continua valendo depois.
import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, Loader2, RotateCcw, ShieldAlert, Smartphone, Wifi, XCircle } from 'lucide-react'
import { ErroApi } from '../../api/client'
import { apiDestaq } from '../../api/destaq'
import type { ArquivoCelular, ArquivoEscolhido, CelularAberto } from '../../api/tiposDestaq'
import { Aviso, Barra, Botao, BotaoCopiar } from '../../components/ui'
import { cx } from '../../lib/formato'
import { duracao } from './nomes'
import { ehSom } from './sonsCelular'

const DE_QUANTO_EM_QUANTO = 2000
const faltaChegar = (a: ArquivoCelular) => !a.caminho && !a.erro
const fracao = (a: ArquivoCelular) => (a.caminho ? 1 : a.tamanho > 0 ? Math.min(1 - 0.01, a.recebido / a.tamanho) : 0)

export type Celular = ReturnType<typeof useCelular>
/** `ativo`: a parte do celular está aberta. Fica em quem guarda a lista, para não cair quando o primeiro vídeo entra nela. */
export function useCelular(ativo: boolean, chegou: (a: ArquivoEscolhido[]) => void, somChegou: (a: ArquivoEscolhido[]) => void) {
  const [sessao, setSessao] = useState<CelularAberto | null>(null)
  const [arquivos, setArquivos] = useState<ArquivoCelular[]>([])
  const [erro, setErro] = useState('')
  const [vencido, setVencido] = useState(false)
  const [semResposta, setSemResposta] = useState(false)
  /** null = o app não disse, ou nenhum celular entrou ainda */
  const [ligado, setLigado] = useState<boolean | null>(null)
  const [resta, setResta] = useState(0)
  const [vez, setVez] = useState(0)
  const entregar = useRef({ chegou, somChegou })
  entregar.current = { chegou, somChegou }

  useEffect(() => {
    if (!ativo) return
    let vivo = true, id: string | null = null, espera: ReturnType<typeof setTimeout> | undefined, segundos: ReturnType<typeof setInterval> | undefined
    const entregues = new Set<string>()
    const parar = () => { clearTimeout(espera); clearInterval(segundos) }
    const fechar = () => { if (id) void apiDestaq.celular.fechar(id).catch(() => { /* vence sozinho */ }); id = null }
    let ate = 0
    const ver = async () => {
      try {
        const r = await apiDestaq.celular.ver(id!)
        if (!vivo) return
        setSemResposta(false)
        setArquivos(r.arquivos)
        // só depois que o celular entrou uma vez é que ele pode "voltar"
        setLigado((antes) => (r.conectado ? true : r.conectado === false && (antes !== null || r.arquivos.length > 0) ? false : null))
        if (typeof r.expira_em === 'number') ate = Date.now() + r.expira_em * 1000
        const novos = r.arquivos.filter((a) => a.caminho && !entregues.has(a.caminho))
        novos.forEach((a) => entregues.add(a.caminho!))
        const l = novos.map((a): ArquivoEscolhido => ({ caminho: a.caminho!, nome: a.nome, tamanho: a.tamanho, gravado_em: a.gravado_em ?? null })), videos = l.filter((a) => !ehSom(a.nome)), sons = l.filter((a) => ehSom(a.nome))
        if (videos.length) entregar.current.chegou(videos)
        if (sons.length) entregar.current.somChegou(sons)
        // "parado" é o código fechado ou vencido; celular que saiu da rede é `conectado: false`, e o código continua valendo
        if (r.estado === 'parado' || (Date.now() > ate && !r.arquivos.some(faltaChegar))) { parar(); setVencido(true); return }
      } catch (e) {
        if (!vivo) return
        if (e instanceof ErroApi && e.status === 404) { parar(); setVencido(true); return }
        setSemResposta(true)
      }
      espera = setTimeout(() => void ver(), DE_QUANTO_EM_QUANTO)
    }
    setSessao(null); setArquivos([]); setErro(''); setVencido(false); setSemResposta(false); setLigado(null)
    apiDestaq.celular.abrir().then((s) => {
      id = s.id
      if (!vivo) { fechar(); return }
      ate = Date.now() + s.expira_em * 1000
      const contar = () => setResta(Math.max(0, Math.round((ate - Date.now()) / 1000)))
      contar()
      setSessao(s)
      segundos = setInterval(contar, 1000)
      espera = setTimeout(() => void ver(), DE_QUANTO_EM_QUANTO)
    }).catch((e) => { if (vivo) setErro(e instanceof Error ? e.message : String(e)) })
    window.addEventListener('pagehide', fechar)
    return () => { vivo = false; parar(); window.removeEventListener('pagehide', fechar); fechar() }
  }, [ativo, vez])

  const vindo = ativo && !vencido ? arquivos.filter(faltaChegar) : []
  return {
    sessao, arquivos, erro, vencido, semResposta, ligado, resta, outro: useCallback(() => setVez((x) => x + 1), []),
    /** o que ainda não chegou inteiro, e quanto já veio */
    recebendo: vindo.length ? { n: vindo.length, comSom: vindo.some((a) => ehSom(a.nome)), pct: Math.floor((vindo.reduce((t, a) => t + fracao(a), 0) / vindo.length) * 100) } : null,
  }
}

export function DoCelular({ c }: { c: Celular }) {
  const { sessao, arquivos, erro, vencido, semResposta, ligado, resta, outro } = c
  const endereco = sessao?.url.replace(/^https?:\/\//, '').replace(/\/$/, '') ?? ''
  // abriu embaixo da dobra: traz o código para a vista
  const caixa = useRef<HTMLDivElement>(null), sem = !arquivos.length
  useEffect(() => { if (sem) caixa.current?.scrollIntoView({ block: 'nearest' }) }, [!!sessao]) // eslint-disable-line react-hooks/exhaustive-deps
  if (erro) {
    return (
      <>
        <Aviso tipo="erro" titulo="Não consegui abrir o recebimento">{erro}</Aviso>
        <p className="mt-3 text-[13px] leading-5 text-texto2">Dá para trazer pelo cabo: ligue o celular no PC, copie os vídeos para uma pasta e use "Escolher vídeos".</p>
        <Botao icone={RotateCcw} className="mt-3 max-[999px]:h-11" onClick={outro}>Tentar de novo</Botao>
      </>
    )
  }
  return (
    <div ref={caixa} data-celular className="scroll-mb-28 scroll-mt-16">
      <div className="flex flex-col items-center gap-4 min-[560px]:flex-row min-[560px]:items-start">
        {/* o código precisa do fundo branco para a câmera ler, em qualquer tema */}
        <div className="relative h-[168px] w-[168px] shrink-0 overflow-hidden rounded-xl border border-linha2 bg-white p-2">
          {sessao ? <img src={sessao.qr} alt={vencido ? 'Código vencido' : 'Código para apontar a câmera do celular'} className={cx('h-full w-full object-contain [image-rendering:pixelated]', vencido && 'opacity-10')} />
            : <span className="flex h-full items-center justify-center" role="status" aria-label="Preparando o código"><Loader2 className="h-6 w-6 text-black/50 motion-safe:animate-spin" aria-hidden /></span>}
          {vencido && <span className="absolute inset-0 flex items-center justify-center bg-painel/85 px-3 text-center text-[13px] font-medium leading-5 text-texto">Este código venceu</span>}
        </div>
        <div className="min-w-0 max-w-full flex-1 max-[559px]:w-full">
          {/* quem já está no celular não tem como apontar a câmera dele para a própria tela */}
          <p className="mb-2.5 hidden rounded-lg border border-linha2 bg-painel2 px-3 py-2 text-[13px] leading-5 text-texto [@media(pointer:coarse)]:block min-[1000px]:!hidden">Os vídeos deste aparelho entram por <b className="font-semibold">Escolher vídeos</b>. O código é para trazer de outro celular.</p>
          <h3 className="text-[14px] font-semibold text-texto">Aponte a câmera do <span className="hidden [@media(pointer:coarse)]:inline min-[1000px]:!hidden">outro </span>celular para o código</h3>
          <p className="mt-1 text-[13px] leading-5 text-texto2">Abra o que aparecer e escolha os vídeos. Eles entram na lista sozinhos.</p>
          <ul className="mt-2.5 space-y-1.5 text-[13px] leading-5 text-texto2">
            <li className="flex gap-2"><Wifi className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /><span>O celular e o PC precisam estar na mesma rede <span className="whitespace-nowrap">Wi-Fi</span>.</span></li>
            <li className="flex gap-2"><ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /><span>Na primeira vez o Windows pergunta do Firewall: marque <b className="font-medium text-texto">Redes privadas</b>.</span></li>
          </ul>
          {vencido ? <Botao variante="primario" icone={RotateCcw} className="mt-3 max-[999px]:h-11" onClick={outro}>Gerar outro código</Botao> : sessao && (
            <>
              <p className="mt-2.5 text-[12px] leading-[18px] text-texto2">A câmera não leu? Digite no navegador do celular:</p>
              <div className="mt-1 flex flex-wrap items-center gap-2">
                <span className="num min-w-0 max-w-full select-all break-all text-[14px] font-medium leading-5 text-texto">{endereco}</span>
                <BotaoCopiar texto={sessao.url} rotulo="Copiar" className="max-[999px]:!h-11" />
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
                <span className="num text-[12px] leading-[18px] text-texto2">{resta > 0 ? `O código vale por mais ${resta < 60 ? duracao(resta) : `${Math.ceil(resta / 60)} min`}.` : 'O código vence quando estes vídeos chegarem.'}</span>
                <Botao tam="sm" variante="fantasma" icone={RotateCcw} disabled={!!c.recebendo} className="max-[999px]:h-11" onClick={outro}>Gerar outro código</Botao>
              </div>
            </>
          )}
        </div>
      </div>
      {semResposta && <Aviso tipo="alerta" className="mt-3">O app não respondeu. Estou tentando de novo.</Aviso>}
      {sessao && !vencido && !semResposta && ligado !== null && (
        <div role="status" className="mt-3 border-t border-linha pt-3 text-[13px] leading-5">
          <p className="flex items-center gap-2 text-texto">{ligado ? <Smartphone className="h-4 w-4 shrink-0 text-sucesso" aria-hidden /> : <Loader2 className="h-4 w-4 shrink-0 text-texto2 motion-safe:animate-spin" aria-hidden />}{ligado ? 'Celular ligado' : 'Esperando o celular voltar'}</p>
          {!ligado && c.recebendo && <p className="mt-0.5 pl-6 text-texto2">Abra de novo a página no celular: o envio continua de onde parou.</p>}
        </div>
      )}
      {arquivos.length > 0 ? (
        <ul aria-label="Vindos do celular" className="mt-3 divide-y divide-linha border-t border-linha">
          {arquivos.map((a, k) => (
            <li key={`${a.nome}:${k}`} className="flex min-h-11 items-center gap-2.5 py-1.5">
              {a.erro ? <XCircle className="h-4 w-4 shrink-0 text-erro" aria-hidden /> : a.caminho ? <CheckCircle2 className="h-4 w-4 shrink-0 text-sucesso" aria-hidden /> : <Smartphone className="h-4 w-4 shrink-0 text-texto2" aria-hidden />}
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] leading-5 text-texto" title={a.nome}>{a.nome}</p>
                {a.erro ? <p className="text-[12px] leading-4 text-erro">Não chegou: {a.erro}</p> : !a.caminho && <Barra valor={fracao(a)} className="mt-1" />}
              </div>
              {!a.erro && <span className="num shrink-0 text-[12px] text-texto2">{a.caminho ? (ehSom(a.nome) ? 'Som. Chegou' : 'Chegou') : vencido ? 'Parou' : `${Math.floor(fracao(a) * 100)}%`}</span>}
            </li>
          ))}
        </ul>
      ) : sessao && !vencido && !semResposta && ligado === null && <p className="mt-3 flex items-center gap-2 border-t border-linha pt-3 text-[13px] text-texto2" role="status"><Loader2 className="h-4 w-4 shrink-0 motion-safe:animate-spin" aria-hidden />Esperando o celular.</p>}
    </div>
  )
}
