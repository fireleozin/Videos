// 1.8.4: "Postar pelo Destaq" na linha do Instagram (tela Publicar): conectar, conferir e aprovar, acompanhar.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, Clock, ExternalLink, Instagram, Loader2, Send } from 'lucide-react'
import { apiRedes, NA_FILA } from '../api/redes'
import type { ContaRede, EstadoRedes, PostRede } from '../api/redes'
import type { CorteBiblioteca } from '../api/types'
import { diaISO, rotuloDia } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { Miniatura } from './Midia'
import { useToast } from './Toast'
import { Aviso, Botao, BotaoCopiar, Modal, useConfirmar } from './ui'

const ANDANDO = ['enviando', 'processando', 'publicando']
export { NA_FILA }

/** `ligado`: a função está ligada neste app (config postar_instagram). Desligada, a tela nem pergunta. */
export function useRedes(ligado: boolean) {
  return useDados<EstadoRedes>(() => (ligado ? apiRedes.estado() : Promise.resolve({ contas: {}, postagens: [] })), [ligado], (d) => !ligado ? 0 : (d?.postagens.some((p) => ANDANDO.includes(p.estado)) ? 3000 : 20000))
}

/** O post vivo (ou já publicado) deste vídeo; cancelado não conta. */
export const postDoVideo = (e: EstadoRedes | undefined, c: CorteBiblioteca): PostRede | undefined =>
  e?.postagens.filter((p) => p.lote === c.lote && p.item_id === c.item_id && p.versao === (c.versao === 'curta' ? 'curta' : 'unica') && p.estado !== 'cancelado').slice(-1)[0]

export const quandoSai = (p: PostRede) => {
  const d = new Date(p.quando * 1000)
  return `${rotuloDia(diaISO(d)).toLowerCase()} às ${d.toTimeString().slice(0, 5)}`
}

/** A situação do post, em uma frase. */
export function SituacaoPost({ p }: { p: PostRede }) {
  if (p.estado === 'publicado') return <span className="flex items-center gap-1.5 text-sucesso"><CheckCircle2 className="h-3.5 w-3.5 shrink-0" />Postado em @{p.usuario}</span>
  if (p.estado === 'duvida') return <span className="flex items-start gap-1.5 text-atencao"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />Não deu para saber se este vídeo saiu. Olhe o perfil: ele apareceu lá?</span>
  if (p.estado === 'parado') return <span className="flex items-start gap-1.5 text-erro"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />{p.erro ?? 'O post parou.'}</span>
  if (ANDANDO.includes(p.estado)) {
    return <span className="flex items-center gap-1.5 text-texto2"><Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" />
      {p.erro ?? (p.estado === 'enviando' ? `Enviando para o Instagram${p.progresso ? ` ${Math.round(p.progresso * 100)}%` : '…'}` : p.estado === 'processando' ? 'O Instagram está preparando o vídeo…' : 'Publicando…')}</span>
  }
  return <span className="flex items-start gap-1.5 text-texto2"><Clock className="mt-0.5 h-3.5 w-3.5 shrink-0" />
    <span>{p.quando * 1000 > Date.now() ? <>Agendado em @{p.usuario} para <b className="text-texto">{quandoSai(p)}</b>. Deixe o PC ligado e o Destaq aberto.</> : 'Saindo em instantes…'}{p.erro ? ` ${p.erro}` : ''}</span></span>
}

export function BotoesPost({ p, aoMudar, semConta }: { p: PostRede; aoMudar: () => void; semConta?: boolean }) {
  const toast = useToast()
  const [ocupado, setOcupado] = useState(false)
  const fazer = async (f: () => Promise<unknown>, ok?: string) => {
    setOcupado(true)
    try { await f(); if (ok) toast.info(ok) } catch (e) { toast.erro(e) } finally { setOcupado(false); aoMudar() }
  }
  if (p.estado === 'publicado') {
    return p.url ? <a href={p.url} target="_blank" rel="noreferrer" className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto"><ExternalLink className="h-3.5 w-3.5" />Ver no Instagram</a> : null
  }
  if (p.estado === 'duvida') {
    return <>
      <a href={`https://www.instagram.com/${p.usuario}/`} target="_blank" rel="noreferrer" className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto"><ExternalLink className="h-3.5 w-3.5" />Abrir o perfil</a>
      <Botao tam="sm" disabled={ocupado} onClick={() => fazer(() => apiRedes.responder(p.id, true))}>Sim, apareceu</Botao>
      <Botao tam="sm" disabled={ocupado} onClick={() => fazer(() => apiRedes.responder(p.id, false))}>Não apareceu</Botao>
    </>
  }
  return <>
    {p.estado === 'parado' && !semConta && <Botao tam="sm" variante="primario" carregando={ocupado} onClick={() => fazer(() => apiRedes.tentar(p.id))}>{p.quando * 1000 > Date.now() ? 'Voltar para a fila' : 'Postar agora'}</Botao>}
    {p.estado !== 'publicando' && <Botao tam="sm" variante="fantasma" disabled={ocupado} onClick={() => fazer(() => apiRedes.cancelar(p.id), 'Cancelado. Este vídeo não vai sair sozinho.')}>Cancelar</Botao>}
  </>
}

const PASSOS: [string, string, string?][] = [
  ['Instagram profissional', 'No celular: Configurações › Tipo de conta e ferramentas › Mudar para conta profissional. A conta precisa ser pública.'],
  ['Página do Facebook ligada a ele', 'Perfil pessoal não serve. Dentro da Página: Configurações › Contas vinculadas › Instagram.', 'https://www.facebook.com/pages/create'],
  ['Seu app na Meta', 'Crie um app, adicione as permissões instagram_basic, instagram_content_publish e pages_show_list (se a Página está num portfólio, também business_management) e clique em Publicar. Sem publicar o app, ninguém vê os posts.', 'https://developers.facebook.com/apps'],
  ['A chave', 'Escolha o seu app, marque as permissões e gere o token do usuário.', 'https://developers.facebook.com/tools/explorer/'],
  ['Fazer a chave durar', 'Cole o token, clique em Depurar e depois em “Estender token de acesso”. É a chave nova que vai no campo abaixo.', 'https://developers.facebook.com/tools/debug/accesstoken/'],
]

function Conectar({ canal, fechar, pronto }: { canal: string; fechar: () => void; pronto: () => void }) {
  const toast = useToast()
  const [chave, setChave] = useState('')
  const [achadas, setAchadas] = useState<ContaRede[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [ocupado, setOcupado] = useState(false)
  async function escolher(c: ContaRede) {
    await apiRedes.escolher(canal, c.conta)
    toast.ok(`@${c.usuario} conectado para postar.`)
    pronto()
  }
  async function conferir() {
    setOcupado(true); setErro(null)
    try {
      const r = await apiRedes.chave(canal, chave.trim())
      setChave('')
      if (r.contas.length === 1) await escolher(r.contas[0])
      else setAchadas(r.contas)
    } catch (e) { setErro(e instanceof Error ? e.message : String(e)) } finally { setOcupado(false) }
  }
  return (
    <Modal aberto soNoBotao={!!chave} fechar={fechar} titulo="Conectar o Instagram para postar" largura="max-w-[640px]"
      rodape={achadas ? undefined : <><Botao variante="fantasma" onClick={fechar}>Agora não</Botao><Botao variante="primario" carregando={ocupado} disabled={!chave.trim()} onClick={conferir}>Conferir e conectar</Botao></>}>
      {achadas ? (
        <div className="space-y-2">
          <p className="text-[13px] text-texto2">Esta chave alcança mais de uma conta. Em qual este canal posta?</p>
          {achadas.map((c) => <button key={c.conta} type="button" onClick={() => void escolher(c).catch((e) => toast.erro(e))}
            className="flex w-full items-center gap-3 rounded-xl border border-linha bg-painel2 px-4 py-3 text-left hover:border-linha2"><Instagram className="h-4 w-4 text-texto2" />
            <span className="text-[14px] font-medium">@{c.usuario}</span><span className="text-[12px] text-texto3">Página: {c.nome_pagina}</span></button>)}
        </div>
      ) : (
        <>
          <p className="text-[13px] leading-5 text-texto2">Feito uma vez só, em uns 20 minutos. É diferente do login de baixar vídeos: para postar, o Instagram exige uma chave criada no site da Meta. É de graça e não precisa de análise para a sua própria conta.</p>
          <ol className="mt-4 space-y-3">
            {PASSOS.map(([t, d, url], i) => (
              <li key={t} className="flex gap-3 text-[13px] leading-5">
                <span className="num flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-painel3 text-[12px] font-semibold">{i + 1}</span>
                <span className="min-w-0"><b className="font-medium text-texto">{t}.</b> <span className="text-texto2">{d}</span>{' '}
                  {i === 2 && <BotaoCopiar tam="sm" texto="instagram_basic, instagram_content_publish, pages_show_list, business_management" rotulo="Copiar as permissões" className="mr-2" />}
                  {url && <a href={url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-primario-claro hover:underline">Abrir<ExternalLink className="h-3 w-3" /></a>}</span>
              </li>
            ))}
          </ol>
          <label className="rotulo mt-5" htmlFor="chave-ig">Chave</label>
          <input id="chave-ig" type="password" autoComplete="off" spellCheck={false} className="campo" placeholder="Cole aqui a chave estendida" value={chave}
            onChange={(e) => setChave(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && chave.trim() && !ocupado) void conferir() }} />
          <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Fica guardada só neste PC, protegida pelo Windows. Não mande por mensagem nem cole em outro lugar.</p>
          {erro && <Aviso tipo="erro" className="mt-3">{erro}</Aviso>}
        </>
      )}
    </Modal>
  )
}

function Aprovar({ c, conta, texto, dia, canal, fechar, pronto, trocar, desconectar }:
  { trocar: () => void; desconectar: () => void; c: CorteBiblioteca; conta: ContaRede; texto: string; dia: string; canal: string; fechar: () => void; pronto: () => void }) {
  const toast = useToast()
  const sugerido = c.horario ? `${dia}T${c.horario}` : ''
  const [quando, setQuando] = useState(sugerido && new Date(sugerido).getTime() > Date.now() + 10 * 60000 ? sugerido : '')
  const [ocupado, setOcupado] = useState<'agora' | 'agendar' | null>(null)
  const tags = (texto.match(/#/g) ?? []).length
  const problema = texto.length > 2200 ? `O texto tem ${texto.length} letras; o Instagram aceita 2.200.` : tags > 30 ? `São ${tags} hashtags; o Instagram aceita 30.` : null
  const passou = !!quando && new Date(quando).getTime() < Date.now()
  async function mandar(agendar: boolean) {
    setOcupado(agendar ? 'agendar' : 'agora')
    try {
      await apiRedes.aprovar({ lote: c.lote, item_id: c.item_id, versao: c.versao === 'curta' ? 'curta' : undefined, legenda: texto, conta: conta.conta, quando: agendar ? quando : undefined }, canal)
      toast.ok(agendar ? 'Agendado. Deixe o PC ligado e o Destaq aberto na hora.' : 'Enviando para o Instagram. Pode continuar usando o app.')
      pronto()
    } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  return (
    <Modal aberto fechar={fechar} titulo={`Postar em @${conta.usuario}`} largura="max-w-[600px]"
      rodape={<><Botao variante={quando ? 'secundario' : 'primario'} icone={Send} disabled={!!problema || !!ocupado} carregando={ocupado === 'agora'} onClick={() => mandar(false)}>Postar agora</Botao>
        <Botao variante={quando ? 'primario' : 'secundario'} icone={Clock} disabled={!quando || passou || !!problema || !!ocupado} carregando={ocupado === 'agendar'} onClick={() => mandar(true)}>Agendar</Botao></>}>
      <div className="flex gap-4">
        <div className="shrink-0 text-center"><Miniatura src={c.miniatura_url} className="h-[142px] w-20 rounded-lg" vertical={c.formato !== 'horizontal'} /><span className="mt-1 block text-[12px] text-texto3">Capa</span></div>
        <div className="min-w-0 flex-1">
          <span className="rotulo">O texto que vai sair</span>
          <p className="max-h-[142px] overflow-y-auto whitespace-pre-wrap break-words rounded-[10px] border border-linha bg-painel2 px-3 py-2 text-[13px] leading-5">{texto || <span className="text-atencao">Sem texto nenhum.</span>}</p>
          <p className="mt-1 text-[12px] text-texto3">Para mudar, feche e edite em “Textos da publicação”.</p>
        </div>
      </div>
      {problema && <Aviso tipo="erro" className="mt-4">{problema}</Aviso>}
      <label className="rotulo mt-4" htmlFor="quando-ig">Agendar para</label>
      <input id="quando-ig" type="datetime-local" className="campo w-[240px]" value={quando} onChange={(e) => setQuando(e.target.value)} />
      {passou && <p className="mt-1 text-[12px] text-erro">Esse horário já passou.</p>}
      <p className="mt-2 text-[13px] leading-5 text-texto2">Para agendar, o PC precisa estar <b className="text-texto">ligado e com o Destaq aberto</b> na hora. O app não deixa o Windows suspender sozinho nesse dia. Vai estar com o PC desligado?{' '}
        <a href="https://business.facebook.com/latest/reels_composer" target="_blank" rel="noreferrer" className="text-primario-claro hover:underline">Agende no site da Meta</a> e marque “Já postei” aqui.</p>
      <p className="mt-3 flex gap-4 border-t border-linha pt-3 text-[12px] text-texto3">Conta de postar: @{conta.usuario}
        <button type="button" className="text-texto2 hover:text-texto hover:underline" onClick={trocar}>Trocar</button>
        <button type="button" className="text-texto2 hover:text-texto hover:underline" onClick={desconectar}>Desconectar</button></p>
    </Modal>
  )
}

/** Entra embaixo da linha "Instagram Reels" da tela Publicar. */
export function PostarInstagram({ c, texto, dia, canal, redes, atualizar, antes, jaPostado, erro }:
  { erro?: string | null; c: CorteBiblioteca; jaPostado: boolean; texto: string; dia: string; canal: string; redes: EstadoRedes | undefined; atualizar: () => void; antes: () => Promise<unknown> }) {
  const [tela, setTela] = useState<'conectar' | 'aprovar' | null>(null)
  const confirmar = useConfirmar()
  const toast = useToast()
  if (erro) return <Aviso tipo="erro" className="w-full" titulo="Não consegui abrir a fila do Instagram">{erro} Enquanto isso, nada sai sozinho.</Aviso>
  if (!redes) return null
  const conta = redes.contas[canal]
  const p = postDoVideo(redes, c)
  if (jaPostado && (p?.estado !== 'publicado' || p.a_mao)) return null
  const semConta = p?.estado === 'parado' && (!conta || conta.recusada)
  const mudou = p && ['aguardando', 'pronto', 'processando'].includes(p.estado) && p.legenda.trim() !== texto.trim()
  return (
    <div className="mt-2.5 w-full border-t border-linha pt-2.5">
      {p ? (
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 text-[13px] leading-5" role="status">
          <span className="min-w-[200px] flex-1"><SituacaoPost p={p} /></span>
          <span className="flex flex-wrap items-center gap-1.5">{semConta && <Botao tam="sm" variante="primario" onClick={() => setTela('conectar')}>Conectar de novo</Botao>}
            <BotoesPost p={p} semConta={semConta} aoMudar={atualizar} /></span>
          {mudou && <Aviso tipo="alerta" className="w-full">Você mudou o texto depois de agendar. Vai sair o texto antigo; para trocar, cancele e agende de novo.</Aviso>}
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <Botao tam="sm" variante="primario" icone={Send} onClick={async () => { await antes(); setTela(conta && !conta.recusada ? 'aprovar' : 'conectar') }}>
            {conta?.recusada ? 'Conectar de novo' : 'Postar pelo Destaq'}</Botao>
          <span className="text-[12px] text-texto3">{conta?.recusada ? `O Instagram não aceita mais a chave de @${conta.usuario}.` : conta ? `Em @${conta.usuario}` : 'Sai sozinho, sem copiar nem subir arquivo.'}</span>
        </div>
      )}
      {tela === 'conectar' && <Conectar canal={canal} fechar={() => setTela(null)} pronto={() => { atualizar(); setTela(p ? null : 'aprovar') }} />}
      {tela === 'aprovar' && conta && <Aprovar c={c} conta={conta} texto={texto} dia={dia} canal={canal} fechar={() => setTela(null)} pronto={() => { setTela(null); atualizar() }}
        trocar={() => setTela('conectar')} desconectar={async () => {
          const n = redes.postagens.filter((x) => x.canal === canal && NA_FILA.includes(x.estado)).length
          if (!(await confirmar({ titulo: `Desconectar @${conta.usuario}?`, texto: n ? `${n === 1 ? 'O vídeo agendado não vai' : `Os ${n} vídeos agendados não vão`} sair sozinho${n === 1 ? '' : 's'}.` : 'O Destaq apaga a chave deste PC. Nada muda no Instagram.', confirmar: 'Desconectar', perigo: true }))) return
          try { await apiRedes.sair(canal); setTela(null) } catch (e) { toast.erro(e) } finally { atualizar() }
        }} />}

    </div>
  )
}

/** Tela Hoje: o que precisa da pessoa (parado ou em dúvida) e quantos saem sozinhos hoje. */
export function PostsDoInstagram({ redes, erro }: { redes: EstadoRedes | undefined; erro?: string | null }) {
  if (erro) return <Aviso tipo="erro" icone={Instagram} titulo="Não consegui abrir a fila do Instagram">{erro} Enquanto isso, nada sai sozinho.</Aviso>
  const vivos = redes?.postagens ?? []
  const pedem = vivos.filter((p) => p.estado === 'parado' || p.estado === 'duvida')
  const hoje = vivos.filter((p) => NA_FILA.includes(p.estado) && diaISO(new Date(p.quando * 1000)) === diaISO()).sort((a, b) => a.quando - b.quando)
  if (!pedem.length && !hoje.length) return null
  const link = (p: PostRede) => `/publicar?lote=${encodeURIComponent(p.lote)}&item=${encodeURIComponent(p.item_id)}${p.versao === 'curta' ? '&v=curta' : ''}`
  return (
    <div className="space-y-2" role="status">
      {pedem.map((p) => (
        <Aviso key={p.id} tipo={p.estado === 'duvida' ? 'alerta' : 'erro'} icone={Instagram} titulo={p.titulo || 'Post do Instagram'}
          acao={<Link to={link(p)} className="text-[13px] font-medium text-primario-claro hover:underline">Resolver</Link>}>
          {p.estado === 'duvida' ? 'Não deu para saber se este vídeo saiu no Instagram.' : p.erro}</Aviso>
      ))}
      {hoje.length > 0 && <Aviso tipo="info" icone={Instagram}>No Instagram, {hoje.length === 1 ? 'sai 1 vídeo sozinho' : `saem ${hoje.length} vídeos sozinhos`} hoje: {hoje.map((p) => new Date(p.quando * 1000).toTimeString().slice(0, 5)).join(', ')}. Deixe o PC ligado e o Destaq aberto.</Aviso>}
    </div>
  )
}
