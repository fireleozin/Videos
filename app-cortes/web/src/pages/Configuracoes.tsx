import { useEffect, useId, useRef, useState } from 'react'
import { useContaMudanca } from '../lib/sairSemSalvar'
import type { ReactNode } from 'react'
import { ArrowDown, ArrowLeft, Bot, Check, ChevronDown, Download, ExternalLink, HardDrive, KeyRound, ListChecks, Loader2, LogIn, MapPin, MonitorCog, RotateCcw, Save, Search, ShieldAlert, ShieldCheck, Terminal, Trash2, Tv, Undo2, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api, apiClima } from '../api/client'
import type { AcessoClaude, Atualizacao, CidadeClima, Config } from '../api/types'
import { BotaoEntrarClaude, OPCOES_ACESSO, StatusClaude } from '../components/AcessoClaude'
import { useTrilha } from '../components/Layout'
import { abrirContas } from '../components/EntrarContas'
import { useToast } from '../components/Toast'
import { Abas, Aviso, BarraSalvar, Botao, Cartao, ErroCarregar, Esqueleto, Interruptor, Pagina, Segmentado, Selecao, useConfirmar } from '../components/ui'
import { recursosDo, useApp, useCanais } from '../lib/contexto'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { avisoNomeNovo, useInstalarAtualizacao } from '../components/Atualizacao'
import { cx, gb } from '../lib/formato'
import { useLiberarEspaco } from '../components/Limpeza'
import { MedidorUso, SeletorModelo } from '../components/CustoIA'
import { CoresDoApp } from '../components/CoresDoApp'
import { rolarAte } from '../lib/rolarAte'
import { useDados } from '../lib/hooks'
import { useAvisoSairSemSalvar } from '../lib/sairSemSalvar'
import { DesafioCanal } from '../components/DesafioCanal'
import { NomesDoCanal } from '../components/PalavrasCanal'
import { IdentidadeDoCanal, ListaDeCanais, LoteDoCanal } from '../components/CanaisCanal'
import { NomesLiberados } from '../components/NomesLiberados'
import { PrivacidadeCanal } from '../components/PrivacidadeCanal'
import { LegendaCanal } from '../components/LegendaCanal'
import { PadroesAutomaticos } from '../components/PadroesAutomaticos'
import { HashtagsCanal } from '../components/HashtagsCanal'
import type { ControleSalvar } from '../components/HashtagsCanal'
import { PacoteCanal } from '../components/PacoteCanal'
import { AbrirComWindows, BotaoCopiarDiagnostico, PlacaVideo } from '../components/PlacaVideo'
import { AVISO_NOMES } from '../components/BoasVindas'
import { reabrirPrimeirosPassos } from '../components/ChecklistPrimeirosPassos'

function nomeEncoder(e: string): string {
  const x = e.toLowerCase()
  if (x.includes('amf')) return 'Placa de vídeo AMD (rápido)'
  if (x.includes('nvenc')) return 'Placa de vídeo NVIDIA (rápido)'
  if (x.includes('qsv')) return 'Placa de vídeo Intel (rápido)'
  if (x.includes('264') || x.includes('265') || x === 'cpu') return 'Processador (mais lento)'
  return 'Automático'
}

type IdAba = 'ia' | 'canal' | 'lote' | 'sistema'
/** As seções ficam em 4 abas; a aba ativa vai na URL (?aba=…) para dar para mandar link direto. */
const ABAS: { id: IdAba; nome: string; icone: LucideIcon; secoes: string[] }[] = [
  { id: 'ia', nome: 'Inteligência (Claude)', icone: Bot, secoes: ['claude'] },
  { id: 'canal', nome: 'Canal', icone: Tv, secoes: ['canal', 'privacidade', 'legenda-canal', 'serie', 'nomes', 'canais'] },
  { id: 'lote', nome: 'Lote e regras', icone: ListChecks, secoes: ['lote', 'regras', 'edicao', 'efeitos'] },
  { id: 'sistema', nome: 'Sistema e atualizações', icone: MonitorCog, secoes: ['atualizacoes', 'clima', 'desempenho', 'placa', 'limpeza', 'downloads', 'app', 'ajuda', 'avancado'] },
]
const abaDaSecao = (id: string) => ABAS.find((a) => a.secoes.includes(id))?.id
const ehAba = (v: string | null): v is IdAba => ABAS.some((a) => a.id === v)

/** Trocas de palavras nas legendas por canal, para ficarem como a pessoa fala (a transcrição "corrige" gírias). */
function JeitoDeFalar({ canal, seletor, valor, mudar }: {
  /** o canal escolhido na página (o mesmo das regras e da privacidade): cada canal tem as suas trocas */
  canal: string
  seletor: ReactNode
  valor: Record<string, string>
  mudar: (v: Record<string, string>) => void
}) {
  return (
    <div className="mt-4 border-t border-linha pt-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <label className="rotulo" htmlFor="jeito">Jeito de falar nas legendas</label>
          <p className="-mt-1 max-w-[60ch] text-[12px] leading-[18px] text-texto3">A transcrição tende a escrever no português padrão ("mesmo" em vez de "memo"). Escreva uma troca por linha, no formato <span className="num text-texto2">mesmo = memo</span>. Vale para todas as legendas do canal.</p>
        </div>
        {seletor}
      </div>
      <textarea id="jeito" className="campo num mt-2 h-[96px] resize-y" spellCheck={false}
        value={valor[canal] ?? ''} placeholder={'mesmo = memo\nvocê = cê\npara = pra'}
        onChange={(e) => mudar({ ...valor, [canal]: e.target.value })} />
    </div>
  )
}

function Atualizacoes() {
  const toast = useToast()
  const [verificando, setVerificando] = useState(false)
  const { dados: a, setDados } = useDados(() => api.atualizacao(), [])
  const { instalar: instalarVersao, instalando, ocupado } = useInstalarAtualizacao()

  async function verificar() {
    setVerificando(true)
    try {
      const r = await api.atualizacao(true)
      setDados(r)
      if (r.erro) toast.erro(r.erro)
      else if (!r.ha_nova) toast.ok('Você já está na versão mais nova.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setVerificando(false)
    }
  }

  async function instalar() {
    if (!a?.disponivel) return
    await instalarVersao(a.disponivel, a.atual)
  }

  if (!a) return <Esqueleto className="h-24" />
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-4">
        <div className="min-w-[200px] flex-1">
          <div className="text-[13px] text-texto3">Versão instalada</div>
          <div className="num font-titulo text-[28px] font-extrabold leading-9 tracking-[-0.04em]">{a.atual === '0.0.0' ? 'versão antiga' : a.atual}</div>
        </div>
        {a.ha_nova
          ? <Botao variante="primario" tam="lg" icone={Download} carregando={instalando} onClick={instalar}>Atualizar para a {a.disponivel}</Botao>
          : <Botao tam="lg" icone={RotateCcw} carregando={verificando} onClick={verificar}>Verificar atualizações</Botao>}
      </div>
      {a.ha_nova && !!a.novidades?.length && (
        <div className="rounded-xl border border-linha bg-painel2/50 px-4 py-3">
          <div className="text-[13px] font-medium">O que mudou na {a.disponivel}{a.data ? ` · ${a.data.split('-').reverse().join('/')}` : ''}</div>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px] leading-5 text-texto2">
            {a.novidades.map((n) => <li key={n}>{n}</li>)}
          </ul>
        </div>
      )}
      {a.ha_nova && avisoNomeNovo(a.atual, a.disponivel) && (
        <p className="rounded-lg border border-info/30 bg-info/10 px-3 py-2 text-[13px] font-medium leading-5 text-texto">{avisoNomeNovo(a.atual, a.disponivel)}</p>
      )}
      {a.ha_nova && ocupado && <p className="text-[12px] text-texto2">Tem coisa sendo processada agora (análise, vídeos ou download): o app pergunta se atualiza quando terminar. Nada é interrompido.</p>}
      {a.ha_nova && a.assinatura?.estado === 'ok' && (
        <p className="flex items-center gap-1.5 text-[12px] text-sucesso"><ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden />Versão conferida: assinada pelo Destaq. O pacote baixado é conferido de novo antes de instalar.</p>
      )}
      {a.bloqueada && <Aviso tipo="erro" icone={ShieldAlert} titulo={`Versão ${a.bloqueada} bloqueada por segurança`}>{a.erro}</Aviso>}
      {a.erro && !a.bloqueada && !(a.tem_chave && a.chave_ok === false) && <p className="text-[12px] text-erro">{a.erro}</p>}
      <p className="text-[12px] leading-[18px] text-texto3">O app avisa no topo da tela (ao lado do sino) quando sai uma versão nova. Só chegam versões testadas e marcadas como prontas.</p>
      {(a.tem_chave || modoDono()) && <ChaveGithub tem={!!a.tem_chave} ok={a.chave_ok ?? null} venceEm={a.chave_vence_em_dias ?? null} aoSalvar={setDados} />}
    </div>
  )
}

/** 1.7.2 (P13): a chave do GitHub é coisa de quem desenvolve o app (a dona), nunca do cliente. Aparece só se este PC
 *  já tem uma chave guardada, ou abrindo Configurações com ?dono=1 uma vez (fica lembrado neste navegador). */
function modoDono(): boolean {
  try {
    if (new URLSearchParams(window.location.search).get('dono') === '1') localStorage.setItem('destaq-dono', '1')
    return localStorage.getItem('destaq-dono') === '1'
  } catch { return false }
}

/** Chave de leitura do GitHub: o código do app fica num repositório privado; sem ela, não chegam atualizações. */
function ChaveGithub({ tem, ok, venceEm, aoSalvar }: { tem: boolean; ok: boolean | null; venceEm: number | null; aoSalvar: (a: Atualizacao) => void }) {
  const toast = useToast()
  const [valor, setValor] = useState('')
  const [salvando, setSalvando] = useState(false)
  const [aberto, setAberto] = useState(!tem || ok === false)
  useEffect(() => { if (ok === false) setAberto(true) }, [ok])
  async function salvar(v: string) {
    setSalvando(true)
    try {
      const r = await api.salvarChaveGithub(v)
      aoSalvar(r)
      setValor('')
      if (!v) toast.ok('Chave apagada deste PC.')
      else if (r.chave_ok) { toast.ok('Chave guardada e funcionando.'); setAberto(false) }
      else toast.info('Chave guardada, mas não deu para testar agora (sem internet?). O app testa de novo depois.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }
  const problema = tem && ok === false
  return (
    <details className="group/gh rounded-xl border border-linha bg-painel2/40" open={problema || undefined}>
      <summary className="flex min-h-[44px] cursor-pointer list-none items-center gap-2 px-4 py-2 text-[13px] text-texto2 hover:text-texto [&::-webkit-details-marker]:hidden">
        <ChevronDown className="h-4 w-4 shrink-0 transition-transform group-open/gh:rotate-180" />
        <span className="font-medium text-texto">Avançado (para quem instalou)</span>
        <span className="truncate text-texto3">· chave do GitHub{problema ? ' · precisa trocar' : tem ? ' · guardada' : ''}</span>
      </summary>
    <div className="border-t border-linha p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[14px] font-medium">Chave do GitHub</div>
          <div className={cx('text-[12px]', !tem ? 'text-texto3' : ok === false ? 'text-erro' : ok === null ? 'text-texto3'
            : venceEm != null && venceEm <= 15 ? 'text-atencao' : 'text-sucesso')}>
            {!tem ? 'Ainda não colocada. Sem ela, as atualizações param quando o repositório ficar privado.'
              : ok === false ? 'Guardada, mas o GitHub recusou (errada ou vencida). Troque a chave.'
                : ok === null ? 'Guardada neste PC · não deu para testar agora (sem internet?)'
                  : venceEm != null && venceEm <= 15
                    ? (venceEm === 0 ? 'Guardada · vence hoje: crie outra' : `Guardada · vence em ${venceEm} ${venceEm === 1 ? 'dia' : 'dias'}: crie outra antes`)
                    : 'Guardada neste PC · funcionando'}
          </div>
        </div>
        {tem && <Botao tam="sm" variante="fantasma" onClick={() => setAberto(!aberto)}>{aberto ? 'Fechar' : 'Trocar chave'}</Botao>}
      </div>
      {aberto && (
        <div className="mt-3">
          <ol className="mb-3 list-decimal space-y-1 pl-5 text-[12px] leading-[18px] text-texto2">
            <li>No GitHub (logado na conta do projeto), abra <span className="font-medium text-texto">Settings › Developer settings › Personal access tokens › Fine-grained tokens</span> e clique em <span className="font-medium text-texto">Generate new token</span>.</li>
            <li>Nome: o nome de quem vai usar (ex.: "PC do escritório", "PC de casa"). Validade: 1 ano.</li>
            <li>Repository access: <span className="font-medium text-texto">Only select repositories</span> › Videos. Permissions: <span className="font-medium text-texto">Contents: Read-only</span>. Nada mais.</li>
            <li>Gere, copie a chave (começa com <span className="num">github_pat_</span>) e cole aqui. Não mande print dela.</li>
          </ol>
          <div className="flex gap-2">
            <input type="password" className="campo flex-1" placeholder="github_pat_…" value={valor} onChange={(e) => setValor(e.target.value)}
              autoComplete="off" spellCheck={false} aria-label="Chave do GitHub" />
            <Botao carregando={salvando} disabled={!valor.trim()} onClick={() => salvar(valor.trim())}>Guardar e testar</Botao>
            {tem && <Botao variante="fantasma" disabled={salvando} onClick={() => salvar('')}>Apagar</Botao>}
          </div>
        </div>
      )}
    </div>
    </details>
  )
}

function Secao({ id, titulo, descricao, children, acao }: { id: string; titulo: string; descricao?: ReactNode; children: ReactNode; acao?: ReactNode }) {
  return (
    <Cartao id={id} className="scroll-mt-20 p-6">
      <div className="flex items-start justify-between gap-4">
        <h2 className="text-[16px] font-semibold">{titulo}</h2>
        {acao}
      </div>
      {descricao && <p className="mt-1 max-w-[70ch] text-[13px] leading-5 text-texto2">{descricao}</p>}
      <div className="mt-5">{children}</div>
    </Cartao>
  )
}

/** Parte dentro de uma seção (ex.: "Seus canais" dentro de Canal), com âncora própria para links antigos (#canais). */
function SubSecao({ id, titulo, descricao, children }: { id: string; titulo: string; descricao?: ReactNode; children: ReactNode }) {
  return (
    <div id={id} className="mt-6 scroll-mt-20 border-t border-linha pt-5">
      <h3 className="text-[15px] font-semibold">{titulo}</h3>
      {descricao && <p className="mt-1 max-w-[70ch] text-[13px] leading-5 text-texto2">{descricao}</p>}
      <div className="mt-4">{children}</div>
    </div>
  )
}

function Numero({ rotulo, valor, mudar, min, max, passo = 1, sufixo, ajuda }:
  { rotulo: string; valor: number; mudar: (v: number) => void; min: number; max: number; passo?: number; sufixo?: string; ajuda?: string }) {
  const id = useId()
  // número com vírgula ("0,6"), como se escreve no Brasil; aceita ponto também
  const mostrar = (v: number) => String(v).replace('.', ',')
  const [texto, setTexto] = useState(() => mostrar(valor))
  const [focado, setFocado] = useState(false)
  useEffect(() => { if (!focado) setTexto(mostrar(valor)) }, [valor, focado])
  const ler = (t: string) => Number(t.trim().replace(',', '.'))
  return (
    <div>
      <label className="rotulo" htmlFor={id}>{rotulo}</label>
      <div className="relative">
        <input id={id} type="text" inputMode={passo < 1 ? 'decimal' : 'numeric'} className="campo num pr-12" value={texto}
          aria-describedby={ajuda ? `${id}-ajuda` : undefined}
          onFocus={() => setFocado(true)}
          onChange={(e) => { setTexto(e.target.value); const v = ler(e.target.value); if (e.target.value.trim() && !isNaN(v)) mudar(v) }}
          onBlur={() => { setFocado(false); const v = ler(texto); const n = Math.min(max, Math.max(min, isNaN(v) ? min : v)); mudar(n); setTexto(mostrar(n)) }} />
        {sufixo && <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-[13px] text-texto3">{sufixo}</span>}
      </div>
      {ajuda && <p id={`${id}-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">{ajuda}</p>}
    </div>
  )
}

/** Busca de cidade com sugestões (geocodificação do Open-Meteo, pelo app). Grava na hora ao escolher. */
function CampoCidade({ valor, mudar }: { valor?: CidadeClima | null; mudar: (c: CidadeClima | null) => void }) {
  const id = useId()
  const escolhida = valor && typeof valor.nome === 'string' && valor.nome ? valor : null
  const [editando, setEditando] = useState(!escolhida)
  const [texto, setTexto] = useState('')
  const [sugestoes, setSugestoes] = useState<CidadeClima[] | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const [ativo, setAtivo] = useState(0)
  const [aberto, setAberto] = useState(false)
  const campo = useRef<HTMLInputElement>(null)
  const termo = texto.trim()

  // veio do botão "Escolher cidade" da tela Hoje: já abre no campo
  useEffect(() => {
    if (editando && window.location.hash === '#clima') setTimeout(() => campo.current?.focus({ preventScroll: true }), 150)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (termo.length < 2) { setSugestoes(null); setErro(null); setBuscando(false); return }
    let vivo = true
    setBuscando(true)
    const t = setTimeout(() => {
      apiClima.cidades(termo)
        .then((r) => { if (vivo) { setSugestoes(Array.isArray(r) ? r : []); setErro(null); setAtivo(0) } })
        .catch((e) => { if (vivo) { setSugestoes(null); setErro(e instanceof Error ? e.message : String(e)) } })
        .finally(() => { if (vivo) setBuscando(false) })
    }, 350)
    return () => { vivo = false; clearTimeout(t) }
  }, [termo])

  function escolher(x: CidadeClima) {
    mudar({ nome: x.nome, admin1: x.admin1 ?? '', latitude: x.latitude, longitude: x.longitude, timezone: x.timezone ?? '' })
    setEditando(false)
    setTexto('')
    setSugestoes(null)
    setAberto(false)
  }
  function tecla(e: React.KeyboardEvent) {
    const n = sugestoes?.length ?? 0
    if (e.key === 'ArrowDown' && n) { e.preventDefault(); setAberto(true); setAtivo((a) => (a + 1) % n) }
    else if (e.key === 'ArrowUp' && n) { e.preventDefault(); setAberto(true); setAtivo((a) => (a - 1 + n) % n) }
    else if (e.key === 'Enter' && aberto && n) { e.preventDefault(); escolher(sugestoes![Math.min(ativo, n - 1)]) }
    else if (e.key === 'Escape') { if (aberto) { e.preventDefault(); setAberto(false) } else if (escolhida) setEditando(false) }
  }

  if (escolhida && !editando) {
    return (
      <div>
        <div className="rotulo">Cidade para a previsão do tempo</div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex h-9 items-center gap-2 rounded-[10px] border border-linha bg-painel2 px-3 text-[14px] text-texto">
            <MapPin className="h-4 w-4 shrink-0 text-texto2" aria-hidden /><span>{escolhida.nome}{escolhida.admin1 && <span className="text-texto2">, {escolhida.admin1}</span>}</span>
          </span>
          <Botao tam="sm" variante="fantasma" icone={Search} onClick={() => setEditando(true)}>Trocar</Botao>
          <Botao tam="sm" variante="fantasma" icone={X} onClick={() => mudar(null)}>Tirar</Botao>
        </div>
        <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Fica gravada só neste PC. Para a previsão, o app manda ao serviço apenas a posição da cidade.</p>
      </div>
    )
  }

  const mostrar = aberto && termo.length >= 2 && (!!erro || sugestoes !== null)
  const lista = `${id}-lista`
  return (
    <div>
      <label className="rotulo" htmlFor={id}>Cidade para a previsão do tempo</label>
      <div className="flex max-w-lg items-center gap-2">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
          {/* com cidade já escolhida, só chega aqui pelo "Trocar": já entra digitando */}
          <input ref={campo} id={id} autoFocus={!!escolhida} className="campo pl-9 pr-9" value={texto} placeholder="Digite o nome da cidade (ex.: Campinas)" autoComplete="off" spellCheck={false}
            role="combobox" aria-expanded={mostrar} aria-controls={lista} aria-autocomplete="list"
            aria-activedescendant={mostrar && sugestoes?.length ? `${id}-op-${ativo}` : undefined} aria-describedby={`${id}-ajuda`}
            onChange={(e) => { setTexto(e.target.value); setAberto(true) }} onFocus={() => setAberto(true)} onBlur={() => setAberto(false)} onKeyDown={tecla} />
          {buscando && <Loader2 className="absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 animate-spin text-texto3" aria-label="Buscando" />}
          {mostrar && (
            <ul id={lista} role="listbox" aria-label="Cidades encontradas"
              className="absolute inset-x-0 top-full z-30 mt-1 max-h-80 overflow-auto rounded-xl border border-linha2 bg-painel p-1 shadow-flutua">
              {erro ? <li className="px-3 py-2.5 text-[13px] leading-5 text-erro" role="alert">{erro}</li>
                : !sugestoes?.length ? <li className="px-3 py-2.5 text-[13px] leading-5 text-texto2">Nenhuma cidade com esse nome. Confira a grafia ou escreva só o começo.</li>
                  : sugestoes.map((x, i) => (
                    <li key={`${x.nome}-${x.admin1}-${x.latitude}`} id={`${id}-op-${i}`} role="option" aria-selected={i === ativo}
                      onMouseDown={(e) => { e.preventDefault(); escolher(x) }} onMouseEnter={() => setAtivo(i)}
                      className={cx('flex min-h-10 cursor-pointer items-center gap-2.5 rounded-lg px-3 py-1.5 text-[14px]', i === ativo ? 'bg-painel3' : 'hover:bg-painel2')}>
                      <MapPin className="h-4 w-4 shrink-0 text-texto3" aria-hidden />
                      <span className="min-w-0 truncate">
                        <span className="text-texto">{x.nome}</span>{x.admin1 && <span className="text-texto2">, {x.admin1}</span>}
                        {x.pais_codigo && x.pais_codigo !== 'BR' && <span className="text-texto3"> · {x.pais || x.pais_codigo}</span>}
                      </span>
                    </li>
                  ))}
            </ul>
          )}
        </div>
        {escolhida && <Botao variante="fantasma" onClick={() => { setEditando(false); setTexto('') }}>Cancelar</Botao>}
      </div>
      <p id={`${id}-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">
        {escolhida ? `Agora: ${escolhida.nome}${escolhida.admin1 ? `, ${escolhida.admin1}` : ''}. ` : 'Sem cidade, a tela Hoje não mostra a previsão. '}
        Fica gravada só neste PC; para a previsão, o app manda ao serviço apenas a posição da cidade.
      </p>
    </div>
  )
}

function Regras({ canalFixo }: { canalFixo?: string }) {
  const toast = useToast()
  const canais = useCanais()
  const [canalEscolhido, setCanal] = useState<string | null>(null)
  const escolhidoExiste = !canalEscolhido || !canais.dados || canais.dados.canais.some((c) => c.id === canalEscolhido)
  const canal = canalFixo ?? (escolhidoExiste ? canalEscolhido : null) ?? canais.dados?.padrao ?? ''
  const { dados } = useDados(() => (canal ? api.regras(canal) : Promise.resolve(undefined)), [canal])
  const [texto, setTexto] = useState<string | null>(null)
  const [salvando, setSalvando] = useState(false)
  useEffect(() => { setTexto(null) }, [canal])
  useEffect(() => { if (dados && texto === null) setTexto(dados.texto) }, [dados, texto])
  const mudou = texto !== null && texto !== dados?.texto
  useContaMudanca(!!mudou)
  const seletor = !canalFixo && canais.dados && canais.dados.canais.length > 0 && (
    <div className="mb-3 flex items-center gap-3">
      <label htmlFor="regras-canal" className="text-[13px] text-texto2">Regras do canal</label>
      <Selecao id="regras-canal" value={canal} className="w-[300px]"
        onChange={(e) => { if (!mudou || window.confirm('Trocar de canal sem salvar as regras editadas?')) setCanal(e.target.value) }}>
        {canais.dados.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
      </Selecao>
    </div>
  )
  if (texto === null) return <div>{seletor}<Esqueleto className="h-72" /></div>
  return (
    <div>
      {seletor}
      <textarea rows={16} value={texto} onChange={(e) => setTexto(e.target.value)} aria-label="Regras do canal" spellCheck
        className="campo resize-y font-mono text-[13px] leading-[21px]" />
      <div className="mt-3 flex justify-end gap-2">
        <Botao variante="fantasma" icone={Undo2} disabled={!mudou} onClick={() => setTexto(dados?.texto ?? '')}>Desfazer</Botao>
        <Botao icone={Save} disabled={!mudou} carregando={salvando} onClick={async () => {
          setSalvando(true)
          try { await api.salvarRegras(texto, canal); toast.ok(`Regras de ${canais.nomeDe(canal)} salvas. Valem a partir do próximo lote.`) } catch (e) { toast.erro(e) } finally { setSalvando(false) }
        }}>Salvar regras</Botao>
      </div>
    </div>
  )
}

/** Escolha do canal das seções que são de um canal só (série, nomes, tema). Some com um canal. */
function SeletorCanal({ valor, mudar, pendente }: { valor: string; mudar: (v: string) => void; pendente?: boolean }) {
  const canais = useCanais()
  const confirmar = useConfirmar()
  if ((canais.dados?.canais.length ?? 0) < 2) return null
  return (
    <Selecao value={valor} className="w-[240px]" aria-label="Canal" onChange={async (e) => {
      const v = e.target.value
      if (pendente && !(await confirmar({ titulo: 'Trocar de canal sem salvar?', texto: 'O desafio ou as hashtags deste canal têm mudanças não salvas. Elas se perdem se você trocar agora.', confirmar: 'Trocar sem salvar', perigo: true }))) return
      mudar(v)
    }}>
      {canais.dados!.canais.map((x) => <option key={x.id} value={x.id}>{x.nome}</option>)}
    </Selecao>
  )
}

export default function Configuracoes() {
  const nav = useNavigate()
  // 1.8.1: veio do Estúdio para resolver algo: um caminho de volta à vista (o lote montado lá continua guardado)
  const [voltar] = useState((useLocation().state as { voltar?: string } | null)?.voltar === '/estudio')
  useTrilha([{ rotulo: 'Ajustes' }, { rotulo: 'Configurações' }])
  const canaisLista = useCanais()
  const [canalEscolhido, setCanalEscolhido] = useState<string | null>(() => { try { return new URLSearchParams(window.location.search).get('canal') } catch { return null } })
  // canal escolhido que foi apagado: volta para o padrão
  const existeEscolhido = !canalEscolhido || !canaisLista.dados || canaisLista.dados.canais.some((c) => c.id === canalEscolhido)
  const canalConteudo = (existeEscolhido ? canalEscolhido : null) ?? canaisLista.dados?.padrao ?? ''
  const nomeConteudo = canaisLista.nomeDe(canalConteudo) || canalConteudo
  // 1.7.2: o que é de motorista (placas, passageiros, pico de corrida) só aparece no tipo Motorista de app
  const motoristaConteudo = recursosDo(canaisLista.canalDe(canalConteudo)).motorista
  const motoristaPadrao = recursosDo(canaisLista.canalDe()).motorista
  const algumMotorista = !!canaisLista.dados?.canais.some((x) => recursosDo(x).motorista)
  const toast = useToast()
  const confirmar = useConfirmar()
  const { sistema, atualizarSistema, atualizarConfig } = useApp()
  const { dados: salva, setDados: setSalva, erro: erroConfig, carregando: carregandoConfig, recarregar: recarregarConfig } = useDados(api.config)
  const [c, setC] = useState<Config | null>(null)
  const [chave, setChave] = useState('')
  const [salvando, setSalvando] = useState(false)
  const [salvandoChave, setSalvandoChave] = useState(false)
  const [salvandoAcesso, setSalvandoAcesso] = useState(false)
  useEffect(() => { if (salva && !c) setC(structuredClone(salva)) }, [salva, c])
  // aba na URL (?aba=canal); links antigos com #secao abrem a aba certa e rolam até a seção
  const [q, setQ] = useSearchParams()
  const hash = window.location.hash.slice(1)
  const aba: IdAba = abaDaSecao(hash) ?? (ehAba(q.get('aba')) ? (q.get('aba') as IdAba) : 'ia')
  // Canal e Lote guardam o que foi digitado dentro delas: depois de abertas continuam vivas, só escondidas. Senão, ir à aba
  // Sistema (escolher o fundo claro, por exemplo) perdia a mudança ainda não salva e o "Salvar" de lá não gravava nada
  const vistas = useRef(new Set<IdAba>())
  vistas.current.add(aba)
  const temForm = !!c
  useEffect(() => {
    const id = window.location.hash.slice(1)
    if (temForm && id && abaDaSecao(id) === aba) return rolarAte(id)
  }, [temForm, aba])
  function trocarAba(nova: IdAba) {
    setQ((x) => { const n = new URLSearchParams(x); n.set('aba', nova); return n }, { replace: true })
    if (window.location.hash) history.replaceState(null, '', `${window.location.pathname}?aba=${nova}`)
    document.getElementById('conteudo')?.scrollTo({ top: 0 })
  }
  const set = <K extends keyof Config>(k: K, v: Config[K]) => setC((x) => (x ? { ...x, [k]: v } : x))
  const mudouConfig = !!c && !!salva && JSON.stringify(c) !== JSON.stringify(salva)
  // série e hashtags do canal salvam junto, no mesmo botão (rotas próprias, mas um botão só para quem usa)
  const refSerie = useRef<ControleSalvar>(null)
  const refHashtags = useRef<ControleSalvar>(null)
  const refIdentidade = useRef<ControleSalvar>(null)
  const refLote = useRef<ControleSalvar>(null)
  const [serieMudou, setSerieMudou] = useState(false)
  const [hashtagsMudou, setHashtagsMudou] = useState(false)
  const [identidadeMudou, setIdentidadeMudou] = useState(false)
  const [loteMudou, setLoteMudou] = useState(false)
  const mudouCanal = serieMudou || hashtagsMudou || identidadeMudou || loteMudou
  const mudou = mudouConfig || mudouCanal
  // 1.7.4: canal recém-criado: todos os seletores desta página passam para ele (perguntando antes se há algo sem salvar)
  const [criadoId, setCriadoId] = useState<string | null>(null)
  // o aviso segue a lista: canal apagado some com ele, canal renomeado aparece com o nome de agora
  const criado = canaisLista.dados?.canais.find((x) => x.id === criadoId) ?? null
  const trocarCanal = (id: string) => { setCanalEscolhido(id); setCriadoId((x) => (x !== id ? null : x)) }
  async function canalCriado(x: { id: string; nome: string }) {
    setCriadoId(x.id)
    if (mudouCanal && !(await confirmar({ titulo: `Passar para “${x.nome}” agora?`, texto: `Há mudanças não salvas em “${nomeConteudo}”. Elas se perdem se você trocar de canal agora.`, confirmar: 'Trocar sem salvar', perigo: true }))) return
    setCanalEscolhido(x.id)
  }
  async function irParaPrivacidade(id: string) {
    if (canalConteudo !== id && mudouCanal && !(await confirmar({ titulo: 'Trocar de canal sem salvar?', texto: `Há mudanças não salvas em “${nomeConteudo}”. Elas se perdem se você trocar agora.`, confirmar: 'Trocar sem salvar', perigo: true }))) return
    setCanalEscolhido(id)
    // espera a seção do canal novo carregar antes de rolar
    setTimeout(() => document.getElementById('privacidade')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120)
  }
  useAvisoSairSemSalvar(mudou)
  const { dados: limpeza, recarregar: recarregarLimpeza } = useDados(() => api.limpeza())
  const { dados: limpezaCartao, recarregar: recarregarCartao } = useDados(() => api.limpeza(true))
  const extraCartao = limpeza && limpezaCartao ? Math.max(0, limpezaCartao.liberaria_gb - limpeza.liberaria_gb) : 0
  const [limpandoCartao, setLimpandoCartao] = useState(false)
  async function liberarCartao() {
    const ok = await confirmar({
      titulo: `Apagar também as cópias do cartão (${gb(extraCartao)})?`,
      texto: (
        <>
          Estas cópias podem ser o único lugar onde os vídeos da câmera ainda existem.
          <span className="mt-2 block font-medium text-erro">Só faça isso se os vídeos originais ainda estiverem no cartão ou em outro lugar. Depois disso, esses lotes não podem ser gerados de novo.</span>
        </>
      ),
      confirmar: 'Apagar as cópias do cartão',
      perigo: true,
    })
    if (!ok) return
    setLimpandoCartao(true)
    try {
      const r = await api.limpar(true)
      toast.ok(`${gb(r.liberado_gb)} liberados.`)
      recarregarLimpeza()
      recarregarCartao()
      atualizarSistema()
    } catch (e) {
      toast.erro(e)
    } finally {
      setLimpandoCartao(false)
    }
  }
  const { dados: custo } = useDados(() => api.custoIA(36), [])
  const { dados: uso } = useDados(api.usoIA, [], 60000)
  const { liberar, limpando } = useLiberarEspaco(() => { recarregarLimpeza(); recarregarCartao() })

  async function salvar() {
    if (!c) return
    setSalvando(true)
    try {
      if (serieMudou && !(await refSerie.current?.salvar())) return
      if (hashtagsMudou && !(await refHashtags.current?.salvar())) return
      if (identidadeMudou && !(await refIdentidade.current?.salvar())) return
      if (loteMudou && !(await refLote.current?.salvar())) return
      if (loteMudou || identidadeMudou) atualizarConfig()     // horários do canal padrão (tela Hoje)
      if (!mudouConfig) return
      // os canais (e a série de cada um) têm rotas próprias: mandar a cópia antiga desfaria o que foi salvo nelas
      // 1.7.2: regras do lote, identidade e tema são do canal (rotas próprias): a cópia antiga da tela não volta
      const { tem_chave, chave_final, chave_erro, chaves_protegidas, canais, cortes_por_lote, cortes_longos, duracao_longa_min, horarios, nome_canal, arroba, marca_dagua, usar_tela_final, temas, tema_interface, fundo_interface, ...resto } = c
      void tem_chave; void chave_final; void chave_erro; void chaves_protegidas; void canais; void cortes_por_lote; void cortes_longos; void duracao_longa_min; void horarios
      void nome_canal; void arroba; void marca_dagua; void usar_tela_final; void temas
      void tema_interface; void fundo_interface      // gravam na hora (aqui e no botão ao lado do sino): a cópia desta tela pode ser velha
      const r = await api.salvarConfig(resto)
      const nova = r && typeof r === 'object' && 'tem_chave' in r ? r : c
      setSalva(structuredClone(nova))
      setC(structuredClone(nova))
      atualizarConfig()
      toast.ok('Configurações salvas.')
      void mudouCanal
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  // A escolha do acesso grava na hora (não espera o botão "Salvar configurações").
  /** Grava um campo na hora (sem esperar "Salvar configurações"), desfazendo se o motor recusar. */
  async function salvarNaHora<K extends keyof Config>(k: K, v: Config[K], depois?: () => void) {
    if (!c) return false
    const antes = c[k]
    setC((x) => (x ? { ...x, [k]: v } : x))
    setSalva((x) => (x ? { ...x, [k]: v } : x))
    try {
      await api.salvarConfig({ [k]: v } as Partial<Config>)
      atualizarConfig()
      depois?.()
      return true
    } catch (e) {
      setC((x) => (x ? { ...x, [k]: antes } : x))
      setSalva((x) => (x ? { ...x, [k]: antes } : x))
      toast.erro(e)
      return false
    }
  }

  const [prePreenchido, setPrePreenchido] = useState(false)
  async function mudarAcesso(modo: AcessoClaude) {
    if (!c || modo === c.acesso_claude) return
    const antes = c.acesso_claude
    // P10 (1.4.1): primeira vez na chave da API: teto de US$ 10 por mês e o modelo mais barato já escolhidos
    const extra: Partial<Config> = {}
    if (modo === 'api' && !c.tem_chave) {
      if (!c.limite_mensal_usd) extra.limite_mensal_usd = 10
      const barato = [...(custo?.modelos ?? [])].sort((a, b) => a.usd - b.usd)[0]
      if (barato && c.modelo_claude !== barato.modelo) extra.modelo_claude = barato.modelo
    }
    const antesExtra = Object.fromEntries(Object.keys(extra).map((k) => [k, c[k as keyof Config]])) as Partial<Config>
    setC({ ...c, acesso_claude: modo, ...extra })
    setSalva((s) => (s ? { ...s, acesso_claude: modo, ...extra } : s))
    setSalvandoAcesso(true)
    try {
      await api.salvarConfig({ acesso_claude: modo, ...extra })
      if (Object.keys(extra).length) setPrePreenchido(true)
      atualizarSistema()
    } catch (e) {
      setC((x) => (x ? { ...x, acesso_claude: antes, ...antesExtra } : x))
      setSalva((s) => (s ? { ...s, acesso_claude: antes, ...antesExtra } : s))
      toast.erro(e)
    } finally {
      setSalvandoAcesso(false)
    }
  }

  async function gravarChave(valor: string) {
    setSalvandoChave(true)
    try {
      const r = await api.salvarConfig({ anthropic_api_key: valor })
      const tem = r?.tem_chave ?? valor !== '-'
      const extra = { tem_chave: tem, chave_final: r?.chave_final ?? '', chave_erro: r?.chave_erro ?? null }
      setSalva((s) => (s ? { ...s, ...extra } : s))
      setC((s) => (s ? { ...s, ...extra } : s))
      setChave('')
      atualizarSistema()
      toast.ok(valor === '-' ? 'Chave removida.' : 'Chave salva.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvandoChave(false)
    }
  }

  if (!c && erroConfig && !carregandoConfig) {
    return <Pagina titulo="Configurações"><ErroCarregar titulo="Não consegui abrir as configurações" erro={erroConfig} tentar={recarregarConfig} /></Pagina>
  }
  if (!c) return <Pagina titulo="Configurações"><div className="space-y-4"><Esqueleto className="h-48" /><Esqueleto className="h-48" /></div></Pagina>

  return (
    <Pagina titulo="Configurações" descricao="Ajustes do canal e do app. Valem para os próximos lotes."
      acoes={voltar && <Botao variante="secundario" icone={ArrowLeft} onClick={() => nav('/estudio')} title="O lote que você estava montando continua como deixou">Voltar ao Estúdio</Botao>}>
      <Abas rotulo="Grupos de configuração" fixa className="mb-5" abas={ABAS} valor={aba} mudar={trocarAba} />

      <div role="tabpanel" id={`aba-painel-${aba}`} aria-labelledby={`aba-${aba}`} className="min-w-0 space-y-5">
        {aba === 'ia' && (
          <>
            <Secao id="claude" titulo="Acesso ao Claude" descricao="O app corta, edita e legenda sozinho, sem IA. O Claude é um extra: entende melhor as histórias e escreve ganchos mais caprichados. Escolha se e como usar.">
              <div className="grid grid-cols-3 gap-3" role="radiogroup" aria-label="Acesso ao Claude">
                {OPCOES_ACESSO.map((o) => {
                  const ativo = c.acesso_claude === o.id
                  return (
                    <button key={o.id} type="button" role="radio" aria-checked={ativo} disabled={salvandoAcesso} onClick={() => mudarAcesso(o.id)}
                      className={cx('relative flex flex-col items-start rounded-xl border p-4 text-left transition-colors',
                        ativo ? 'border-primario-borda bg-primario-fundo shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha bg-painel2/50 hover:border-linha2')}>
                      <o.icone className="h-5 w-5 text-primario-claro" />
                      <span className="mt-2.5 text-[14px] font-medium">{o.nome}</span>
                      <span className={cx('mt-1 rounded px-1.5 text-[12px] leading-[18px]', o.id === 'offline' ? 'bg-sucesso/10 text-sucesso' : 'bg-painel3 text-texto2')}>{o.selo}</span>
                      <span className="mt-2 text-[13px] leading-5 text-texto2">{o.texto}</span>
                      {ativo && <span className="absolute right-3 top-3 flex h-5 w-5 items-center justify-center rounded-full bg-primario"><Check className="h-3 w-3 text-primario-texto" strokeWidth={3} /></span>}
                    </button>
                  )
                })}
              </div>

              {/* quando falta algo na assinatura, o aviso abaixo já diz (com os botões); a linha de status só aparece nos outros casos */}
              {!(c.acesso_claude === 'assinatura' && sistema?.claude && !(sistema.claude.claude_code_instalado && sistema.claude.claude_code_logado)) && (
                <div className="mt-4 flex items-center gap-3">
                  <StatusClaude modo={c.acesso_claude} estado={sistema?.claude ? { ...sistema.claude, tem_chave: c.tem_chave } : undefined} className="flex-1" />
                  {c.acesso_claude === 'assinatura' && <Botao variante="fantasma" icone={RotateCcw} onClick={atualizarSistema}>Verificar de novo</Botao>}
                </div>
              )}

              {c.acesso_claude === 'assinatura' && sistema?.claude && !(sistema.claude.claude_code_instalado && sistema.claude.claude_code_logado) && (
                sistema.claude.claude_code_instalado ? (
                  <Aviso tipo="alerta" icone={LogIn} titulo="Falta entrar no Claude" className="mt-4"
                    acao={<span className="flex items-center gap-1"><Botao variante="fantasma" tam="sm" icone={RotateCcw} onClick={atualizarSistema}>Verificar de novo</Botao><BotaoEntrarClaude /></span>}>
                    Vamos abrir o navegador. Entre com a conta da assinatura e clique em Autorizar: esta tela fica verde sozinha.
                  </Aviso>
                ) : (
                  <Aviso tipo="alerta" icone={Terminal} titulo="O Claude Code não foi instalado" className="mt-4"
                    acao={<Botao variante="fantasma" tam="sm" icone={RotateCcw} onClick={atualizarSistema}>Verificar de novo</Botao>}>
                    Rode o instalar.bat de novo, na pasta D:\CortesApp.
                  </Aviso>
                )
              )}

              {c.acesso_claude === 'api' && (
                <div className="mt-5 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-6 border-t border-linha pt-5">
                  <div>
                    <div className="flex items-center justify-between">
                      <label className="rotulo" htmlFor="chave">{c.tem_chave ? 'Trocar a chave' : 'Chave da API'}</label>
                      {c.tem_chave && (
                        <button type="button" className="-mt-2 mb-0.5 flex h-8 items-center gap-1 rounded-lg px-2 text-[12px] text-texto3 hover:bg-painel3 hover:text-erro" onClick={async () => {
                          if (await confirmar({ titulo: 'Remover a chave da API?', texto: 'O app volta a precisar da assinatura ou do modo sem IA.', confirmar: 'Remover', perigo: true })) gravarChave('-')
                        }}><Trash2 className="h-3 w-3" />Remover a chave</button>
                      )}
                    </div>
                    <div className="flex gap-2">
                      <input id="chave" type="password" autoComplete="off" className="campo" value={chave} onChange={(e) => setChave(e.target.value)} placeholder="sk-ant-…" />
                      <Botao variante="primario" disabled={!chave.trim()} carregando={salvandoChave} onClick={() => gravarChave(chave.trim())}>Salvar chave</Botao>
                    </div>
                    <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{c.tem_chave && c.chave_final
                      ? `Chave guardada (termina em ${c.chave_final}), ${c.chaves_protegidas === false ? 'só neste PC' : 'protegida pelo Windows só para este usuário, neste PC'}. Ela nunca aparece inteira na tela.`
                      : 'A chave fica só neste PC, protegida pelo Windows, e nunca aparece de novo na tela.'}</p>
                    {!c.tem_chave && c.chave_erro && (
                      <Aviso tipo="alerta" icone={KeyRound} titulo="Cole a chave de novo" className="mt-3">{c.chave_erro}</Aviso>
                    )}
                  </div>
                  <Aviso icone={KeyRound} titulo="Como conseguir a chave">
                    <ol className="mt-1 list-decimal space-y-1 pl-4">
                      <li>Crie uma conta em <a href="https://console.anthropic.com" target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-primario-claro hover:underline">console.anthropic.com<ExternalLink className="h-3 w-3" /></a>.</li>
                      <li>Em “Billing”, coloque créditos.</li>
                      <li>Em “API Keys”, clique em “Create Key”, copie e cole aqui.</li>
                    </ol>
                    <p className="mt-2">{(() => {
                      // mesma conta dos cartões de modelo abaixo (não um número fixo)
                      const ms = custo?.modelos ?? []
                      if (!ms.length) return 'Cobrado à parte da assinatura, pelo uso. O custo de cada modelo aparece abaixo.'
                      const us = (v: number) => `US$ ${v.toFixed(2).replace('.', ',')}`
                      const baixo = Math.min(...ms.map((m) => m.usd)), alto = Math.max(...ms.map((m) => m.usd))
                      return `Cobrado à parte da assinatura, pelo uso: um dia de ~${custo!.minutos} min de gravação sai de ${us(baixo)} a ${us(alto)}, conforme o modelo escolhido abaixo.`
                    })()}</p>
                  </Aviso>
                </div>
              )}

              {c.acesso_claude !== 'offline' && (
                <div className="mt-6 border-t border-linha pt-5">
                  <div className="mb-3 text-[14px] font-medium">Modelo do Claude</div>
                  {c.acesso_claude === 'api' && prePreenchido && (() => {
                    const m = custo?.modelos.find((x) => x.modelo === c.modelo_claude)
                    return (
                      <Aviso tipo="ok" className="mb-3" titulo="Já deixamos econômico para começar">
                        Modelo mais barato e teto de US$ {c.limite_mensal_usd ?? 10} por mês.{m ? ` Um dia de ~${custo?.minutos ?? 36} min de gravação sai por uns US$ ${m.usd.toFixed(2).replace('.', ',')} (dá ${m.lotes_com_10_usd ?? '—'} lotes com US$ 10).` : ''} Dá para trocar abaixo.
                      </Aviso>
                    )
                  })()}
                  <SeletorModelo custo={custo} valor={c.modelo_claude} acesso={c.acesso_claude} mudar={(m) => salvarNaHora('modelo_claude', m)} />
                  {c.acesso_claude === 'api' ? (
                    <div className="mt-5 grid grid-cols-[minmax(0,1fr)_220px] items-start gap-5">
                      <MedidorUso uso={uso} acesso={c.acesso_claude} />
                      <div>
                        <label className="rotulo" htmlFor="teto">Teto por mês (US$)</label>
                        <input id="teto" type="number" min={0} step={1} className="campo num" value={c.limite_mensal_usd ?? 0} aria-describedby="teto-ajuda"
                          onChange={(e) => set('limite_mensal_usd', Math.max(0, Number(e.target.value) || 0))} />
                        <p id="teto-ajuda" className="mt-1.5 text-[12px] leading-[18px] text-texto3">0 = sem teto. Ao chegar no teto, o app usa o modo Sem IA e avisa.</p>
                      </div>
                    </div>
                  ) : (
                    uso ? <p className="mt-4 text-[13px] leading-5 text-texto2">Uso neste mês: {uso.chamadas} {uso.chamadas === 1 ? 'chamada' : 'chamadas'} ao Claude.</p> : null
                  )}
                </div>
              )}
            </Secao>
          </>
        )}
        {vistas.current.has('canal') && (
          <div hidden={aba !== 'canal'} className="space-y-5">
            <Secao id="canais" titulo="Seus canais" descricao="Um canal para cada criador ou assunto. O canal padrão é o que abre no Estúdio e nas telas por canal.">
              <ListaDeCanais aoCriar={(x) => void canalCriado(x)} />
              {/* 1.7.4: a página inteira já passa para o canal novo (antes os seletores ficavam no antigo e a pessoa ligava
                  o bipe no canal errado) */}
              {criado && (
                <Aviso tipo="ok" icone={Check} className="mt-4" titulo={`“${criado.nome}” criado. Ajuste a Privacidade`}
                  acao={<Botao tam="sm" variante="primario" icone={ArrowDown} onClick={() => irParaPrivacidade(criado.id)}>Ir para Privacidade</Botao>}>
                  {canalConteudo === criado.id ? 'Esta página já está mostrando o canal novo.' : `Esta página continua em ${nomeConteudo}: o botão passa para o canal novo.`} {AVISO_NOMES}
                </Aviso>
              )}
            </Secao>

            <Secao id="canal" titulo="Nome no vídeo" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>O nome e o @ de {nomeConteudo} que aparecem no vídeo, e os extras opcionais (tela final e marca d’água).</>}>
              <IdentidadeDoCanal ref={refIdentidade} key={canalConteudo} canal={canalConteudo} nomeCanal={nomeConteudo} aoMudar={setIdentidadeMudou} />
            </Secao>

            {/* placas e bipe são POR CANAL (padrão neutro: desligados; cada canal liga o seu) */}
            <Secao id="privacidade" titulo="Privacidade" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>{motoristaConteudo ? 'Passageiros, placas e palavrão.' : 'Rostos de outras pessoas, placas de carro, nomes e palavrão. Ligue só o que o canal precisa.'} O que é de {nomeConteudo} grava na hora; os outros canais têm o seu.</>}>
              <div className="divide-y divide-linha">
                <Interruptor ligado={c.desfocar_padrao} mudar={(v) => set('desfocar_padrao', v)} rotulo="Desfocar o rosto de outras pessoas por padrão (todos os canais)"
                  descricao={motoristaConteudo ? 'Dá para ligar ou desligar em cada lote e em cada corte. Passageiro de verdade só aparece com o rosto à vista se autorizou.' : 'Dá para ligar ou desligar em cada lote e em cada corte. Quem fala mais fica sem desfoque.'} />
                <PrivacidadeCanal key={canalConteudo} canal={canalConteudo} nomeCanal={nomeConteudo} motorista={motoristaConteudo} />
              </div>
            </Secao>

            {/* 1.6.3: como hora e números aparecem na legenda (por canal) */}
            <Secao id="legenda-canal" titulo="Legenda do canal" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>Como a hora e os números aparecem na legenda de {nomeConteudo}: nos cortes, na edição completa e na narração. Grava na hora.</>}>
              <LegendaCanal key={canalConteudo} canal={canalConteudo} nomeCanal={nomeConteudo} />
            </Secao>

            <Secao id="serie" titulo="Desafio do canal" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>É de {nomeConteudo}: os outros canais têm o seu. Grava junto com “Salvar”.</>}>
              <DesafioCanal ref={refSerie} key={canalConteudo} canal={canalConteudo} nomeCanal={nomeConteudo} aoMudar={setSerieMudou} tipoCanal={canaisLista.canalDe(canalConteudo)?.tipo} />
            </Secao>

            <Secao id="nomes" titulo="Nomes e hashtags do canal" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>Ajudam o app a escrever certo e a escolher bem os momentos de {nomeConteudo}.</>}>
              <div className="space-y-5">
                <div>
                  <div className="rotulo">Nomes que a legenda costuma errar</div>
                  <NomesDoCanal valor={c.hotwords?.[canalConteudo] ?? ''} mudar={(v) => set('hotwords', { ...(c.hotwords ?? {}), [canalConteudo]: v })} />
                </div>
                <div>
                  <div className="rotulo">Nomes liberados (sem bipe)</div>
                  <NomesLiberados key={canalConteudo} canal={canalConteudo} />
                </div>
                <div>
                  <div className="rotulo">Hashtags deste canal</div>
                  <HashtagsCanal ref={refHashtags} key={canalConteudo} canal={canalConteudo} nomeCanal={nomeConteudo} aoMudar={setHashtagsMudou} />
                </div>
              </div>
            </Secao>

            <Secao id="pacote" titulo="Levar o canal para outro PC" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>Para usar {nomeConteudo} em outro PC (ou trazer de volta) sem configurar tudo de novo. Vão juntos as regras, as opções e o nome no vídeo (e o desafio, se estiver ligado, com o mesmo número nos dois PCs).</>}>
              <PacoteCanal canal={canalConteudo} nomeCanal={nomeConteudo} aoImportar={() => { atualizarConfig(); window.location.reload() }} />
            </Secao>
          </div>
        )}
        {vistas.current.has('lote') && (
          <div hidden={aba !== 'lote'} className="space-y-5">
            <Secao id="lote" titulo="Regras do lote e do canal" acao={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
              descricao={<>O que o app procura em cada lote de cortes de {nomeConteudo} e as regras que o Claude segue. Cada canal tem as suas.</>}>
              <LoteDoCanal ref={refLote} key={canalConteudo} canal={canalConteudo} nomeCanal={nomeConteudo} aoMudar={setLoteMudou} />
              <SubSecao id="regras" titulo="Regras do canal" descricao="O Claude segue isto ao escolher, editar e criticar. Escreva como se explicasse para um editor novo.">
                <Regras key={canalConteudo} canalFixo={canalConteudo || undefined} />
              </SubSecao>
            </Secao>

            <Secao id="edicao" titulo="Edição e acabamento">
              <div className="grid grid-cols-2 gap-x-6 gap-y-4">
                <Numero rotulo="Edição completa: duração mínima" valor={c.duracao_edicao_min} mudar={(v) => set('duracao_edicao_min', v)} min={1} max={120} sufixo="min" />
                <Numero rotulo="Edição completa: duração máxima" valor={c.duracao_edicao_max} mudar={(v) => set('duracao_edicao_max', v)} min={1} max={180} sufixo="min" />
                <Numero rotulo="Pausa máxima nos cortes" valor={c.pausa_max_cortes} mudar={(v) => set('pausa_max_cortes', v)} min={0.2} max={3} passo={0.1} sufixo="s" ajuda="Silêncios maiores que isso são cortados." />
                <Numero rotulo="Pausa máxima na edição completa" valor={c.pausa_max_edicao} mudar={(v) => set('pausa_max_edicao', v)} min={0.2} max={3} passo={0.1} sufixo="s" />
              </div>
              <div className="mt-4 grid grid-cols-2 gap-x-8 border-t border-linha pt-2">
                <Interruptor ligado={c.tirar_pausas} mudar={(v) => set('tirar_pausas', v)} rotulo="Tirar pausas" descricao="Cortes secos; risadas e reações ficam." />
                <div>
                  <Interruptor ligado={c.limpar_audio} mudar={(v) => set('limpar_audio', v)} rotulo="Limpar o áudio" descricao="Reduz ronco, chiado e vento." />
                  {c.limpar_audio && sistema && (sistema.limpeza_voz
                    ? <p className="-mt-1 pb-2 text-[12px] text-sucesso">Limpeza caprichada da voz: funcionando</p>
                    : <p className="-mt-1 pb-2 text-[12px] leading-[18px] text-texto3">Usando a limpeza simples. Para a caprichada, rode o instalar.bat de novo.</p>)}
                </div>
                <Interruptor ligado={c.legendas_edicao} mudar={(v) => set('legendas_edicao', v)} rotulo="Legendas no vídeo longo" />
                <Interruptor ligado={c.ocultar_dados_pessoais ?? true} mudar={(v) => set('ocultar_dados_pessoais', v)} rotulo="Esconder dados pessoais ditos na fala"
                  descricao="Endereço, telefone e nome de outras pessoas viram ••• na legenda e ficam sem som (os nomes, conforme o canal)." />
                <Interruptor ligado={c.critico_editorial} mudar={(v) => set('critico_editorial', v)} rotulo="Revisor confere as sugestões" descricao="Segunda opinião antes de você revisar." />
                <Interruptor ligado={c.critico_visual} mudar={(v) => set('critico_visual', v)} rotulo="Revisor confere o vídeo final" descricao="Olha os quadros procurando tela preta e rosto cortado." />
              </div>
              <div className="mt-2 grid grid-cols-2 gap-x-8">
                <Interruptor ligado={c.esticar_enfase ?? true} mudar={(v) => set('esticar_enfase', v)} rotulo="Esticar palavras gritadas na legenda"
                  descricao={'"Chama!" falado arrastado vira "CHAAAAMA!".'} />
              </div>
              <PadroesAutomaticos />
              <JeitoDeFalar canal={canalConteudo} seletor={<SeletorCanal valor={canalConteudo} mudar={trocarCanal} pendente={mudouCanal} />}
                valor={c.jeito_de_falar ?? {}} mudar={(v) => set('jeito_de_falar', v)} />
            </Secao>

            <Secao id="efeitos" titulo="Efeitos e música" descricao="Acabamento automático da edição. Tudo discreto; dá para desligar.">
              <div className="grid grid-cols-2 gap-x-8">
                <div>
                  <div className="pt-1 text-[12px] font-semibold text-texto3">Cortes</div>
                  <Interruptor ligado={c.sfx_cortes ?? true} mudar={(v) => set('sfx_cortes', v)} rotulo="Efeitos sonoros discretos"
                    descricao="Pop no emoji, plim no dinheiro, whoosh na troca de cena." />
                  <Interruptor ligado={c.chicote_cortes ?? true} mudar={(v) => set('chicote_cortes', v)} rotulo="Transição rápida só na troca de vídeo"
                    descricao="Quando muda o vídeo ou o horário; no resto, corte seco." />
                  <Interruptor ligado={c.musica_cortes ?? false} mudar={(v) => set('musica_cortes', v)} rotulo="Música de fundo nos cortes" />
                </div>
                <div>
                  <div className="pt-1 text-[12px] font-semibold text-texto3">Edição longa</div>
                  <Interruptor ligado={c.sfx_edicao ?? false} mudar={(v) => set('sfx_edicao', v)} rotulo="Efeitos sonoros discretos" />
                  <Interruptor ligado={c.transicao_capitulos ?? true} mudar={(v) => set('transicao_capitulos', v)} rotulo="Escurecer entre capítulos" />
                  <Interruptor ligado={c.jcut_edicao ?? true} mudar={(v) => set('jcut_edicao', v)} rotulo="Som da próxima cena entra antes"
                    descricao="O áudio da cena seguinte começa um pouquinho antes da imagem, e a troca fica mais suave." />
                  <Interruptor ligado={c.musica_edicao ?? false} mudar={(v) => set('musica_edicao', v)} rotulo="Música de fundo na edição longa" />
                </div>
              </div>
              {(c.musica_cortes || c.musica_edicao) && (
                <div className="mt-4 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_200px] gap-4 border-t border-linha pt-4">
                  <div>
                    <label className="rotulo" htmlFor="mus-arq">Arquivo de música</label>
                    <input id="mus-arq" className="campo" value={c.musica_arquivo ?? ''} onChange={(e) => set('musica_arquivo', e.target.value)}
                      placeholder="D:\CortesApp\musicas\trilha.mp3" spellCheck={false} />
                  </div>
                  <div>
                    <label className="rotulo" htmlFor="mus-pasta">Ou uma pasta de músicas</label>
                    <input id="mus-pasta" className="campo" value={c.musica_pasta ?? ''} onChange={(e) => set('musica_pasta', e.target.value)}
                      placeholder="D:\CortesApp\musicas" spellCheck={false} />
                    <p className="mt-1.5 text-[12px] text-texto3">Uma música por vídeo, escolhida da pasta.</p>
                  </div>
                  <div>
                    <span className="rotulo" id="mus-volume">Volume da música quando alguém fala</span>
                    {/* o motor guarda em "quanto abaixo da voz"; aqui vira 3 escolhas sem número técnico */}
                    <div role="group" aria-labelledby="mus-volume"><Segmentado tam="sm" valor={String((c.musica_lu_abaixo_voz ?? 18) >= 22 ? 24 : (c.musica_lu_abaixo_voz ?? 18) <= 14 ? 12 : 18)}
                      mudar={(v) => set('musica_lu_abaixo_voz', Number(v))}
                      opcoes={[{ valor: '24', rotulo: 'Bem baixa' }, { valor: '18', rotulo: 'Baixa' }, { valor: '12', rotulo: 'Mais alta' }]} /></div>
                    <p className="mt-1.5 text-[12px] text-texto3">A voz sempre fica por cima. Padrão: Baixa.</p>
                  </div>
                  <p className="col-span-3 text-[12px] leading-[18px] text-texto3">Use só músicas que você tem direito de usar (ex.: a Biblioteca de Áudio do YouTube vale só no YouTube).</p>
                </div>
              )}
            </Secao>
          </div>
        )}
        {aba === 'sistema' && (
          <>
            <Secao id="atualizacoes" titulo="Atualizações" descricao="Novas versões do Destaq, instaladas por aqui com um clique.">
              <Atualizacoes />
            </Secao>

            <Secao id="clima" titulo="Previsão do tempo" descricao={`Vale para todos os canais deste PC. Aparece na tela Hoje: a chuva hora a hora${motoristaPadrao ? ' (com os horários de pico de corrida)' : ''}, os próximos 7 dias e o relógio no fuso da cidade.`}>
              <CampoCidade valor={c.cidade_clima} mudar={(v) => salvarNaHora('cidade_clima', v, () =>
                toast.ok(v ? `Previsão do tempo de ${v.nome}${v.admin1 ? `, ${v.admin1}` : ''}.` : 'Cidade tirada: a tela Hoje fica sem a previsão do tempo.'))} />
            </Secao>

            <Secao id="desempenho" titulo="PC leve e fila da noite" descricao="Para continuar usando o computador enquanto o app trabalha, ou deixar o trabalho pesado para a madrugada.">
              <Interruptor ligado={!!c.pc_leve} mudar={(v) => set('pc_leve', v)} rotulo="Modo PC leve"
                descricao={`O app fica mais devagar, mas o PC não trava: trabalha com prioridade baixa, usa só metade do processador e faz uma tarefa pesada por vez (as outras esperam na fila).${algumMotorista ? ' O detector de placas recomendado passa a ser o “Rápido”.' : ''} Vale para o que começar depois de salvar.`} />
              <Interruptor ligado={c.copia_leve ?? true} mudar={(v) => set('copia_leve', v)} rotulo="Analisar numa cópia leve (720p)"
                descricao="Para achar rostos e placas, o app lê uma cópia pequena do trecho em vez do vídeo 4K (bem mais rápido). O vídeo final sempre sai do original, com a qualidade toda." />
              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-linha pt-4 text-[14px] text-texto2">
                <label htmlFor="hora-noite">Fila da noite começa</label>
                <input id="hora-noite" type="time" className="campo num h-9 w-[110px]" value={c.fila_noite_hora || '01:00'}
                  onChange={(e) => set('fila_noite_hora', e.target.value || '01:00')} />
              </div>
              <p className="mt-2 text-[12px] leading-[18px] text-texto3">Os lotes marcados “Processar à noite” (ou “Gerar à noite”) começam nessa hora, um por vez, se o app estiver aberto. Pode fechar a janela: ele fica perto do relógio. Com o PC desligado, ficam para a noite seguinte.</p>
              <AbrirComWindows />
            </Secao>

            <Secao id="placa" titulo="Placa de vídeo" descricao="Teste se a placa de vídeo deixa o app mais rápido neste PC, com o mesmo resultado.">
              <PlacaVideo />
            </Secao>

            <Secao id="limpeza" titulo="Limpeza automática" descricao="Para o disco não encher. Os vídeos prontos, as pastas do seu PC e as transcrições nunca são apagados.">
              <Interruptor ligado={c.limpeza_ativa} mudar={(v) => set('limpeza_ativa', v)} rotulo="Apagar os vídeos originais depois que o lote fica pronto"
                descricao="Só os que o app baixou de links, juntou (partes da GoPro) ou recebeu pelo navegador, e os arquivos de trabalho que sobram." />
              <div className={cx('mt-2 flex flex-wrap items-center gap-2 text-[14px]', c.limpeza_ativa ? 'text-texto2' : 'text-texto3')}>
                <span>Apagar</span>
                <input type="number" aria-label="Dias depois do lote ficar pronto" className="campo num h-9 w-[72px] text-center" min={1} max={60}
                  disabled={!c.limpeza_ativa} value={c.limpeza_dias}
                  onChange={(e) => { const v = Number(e.target.value); if (!isNaN(v)) set('limpeza_dias', v) }}
                  onBlur={(e) => set('limpeza_dias', Math.min(60, Math.max(1, Number(e.target.value) || 3)))} />
                <span>{c.limpeza_dias === 1 ? 'dia' : 'dias'} depois do lote ficar pronto.</span>
              </div>
              <p className="mt-2 text-[12px] leading-[18px] text-atencao">Depois da limpeza, o lote não pode mais ser gerado de novo (os vídeos prontos continuam).</p>
              <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-linha pt-4">
                <Botao icone={Trash2} carregando={limpando} onClick={liberar} disabled={!limpeza || limpeza.liberaria_gb < 0.01}>
                  {limpeza ? (limpeza.liberaria_gb >= 0.01 ? `Liberar espaço agora (${gb(limpeza.liberaria_gb)})` : 'Nada para liberar agora') : 'Liberar espaço agora'}
                </Botao>
                {limpeza && limpeza.itens.length > 0 && <span className="text-[12px] text-texto3">{limpeza.itens.slice(0, 3).join(' · ')}{limpeza.itens.length > 3 ? ` · +${limpeza.itens.length - 3}` : ''}</span>}
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <Botao variante="fantasma" tam="sm" icone={HardDrive} carregando={limpandoCartao} disabled={extraCartao < 0.01} onClick={liberarCartao} className="hover:text-erro">
                  {extraCartao >= 0.01 ? `Liberar também as cópias do cartão de memória (${gb(extraCartao)})` : 'Nenhuma cópia de cartão para liberar'}
                </Botao>
                <span className="text-[12px] text-texto3">Normalmente ficam guardadas: podem ser a única cópia dos vídeos da câmera.</span>
              </div>
            </Secao>

            <Secao id="downloads" titulo="Downloads" descricao="Para baixar vídeos em Baixar mídia.">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <p className="max-w-[560px] text-[13px] leading-5 text-texto2">Quando o YouTube (“não sou um robô”) ou o Instagram pedir login, o app usa a conta que você conectar aqui.</p>
                <Botao variante="secundario" icone={LogIn} onClick={() => abrirContas()}>Entrar nas suas contas</Botao>
              </div>
              <details className="group"><summary className="cursor-pointer text-[13px] font-medium text-texto2 hover:text-texto">Outro jeito: login do navegador ou arquivo cookies.txt</summary><div className="pt-3">
              <div className="grid grid-cols-2 gap-x-6 gap-y-4">
                <div>
                  <label className="rotulo" htmlFor="cookies-nav">Usar o login do navegador quando o site pedir:</label>
                  <Selecao id="cookies-nav" value={c.cookies_navegador ?? ''} onChange={(e) => set('cookies_navegador', e.target.value as Config['cookies_navegador'])}>
                    <option value="">Nenhum</option><option value="edge">Microsoft Edge</option><option value="chrome">Google Chrome</option><option value="firefox">Firefox</option>
                  </Selecao>
                </div>
                <div>
                  <label className="rotulo" htmlFor="cookies-arq">Arquivo cookies.txt (opcional)</label>
                  <input id="cookies-arq" className="campo" value={c.cookies_arquivo ?? ''} onChange={(e) => set('cookies_arquivo', e.target.value)}
                    placeholder="D:\CortesApp\dados\cookies.txt" spellCheck={false} />
                </div>
              </div>
              <p className="mt-2 text-[12px] leading-[18px] text-texto2">Recomendado: Firefox ou um arquivo cookies.txt. O Chrome e o Edge novos às vezes bloqueiam a leitura do login.</p>
              <p className="mt-1 text-[12px] leading-[18px] text-texto3">Entre no site pelo navegador escolhido uma vez e feche o navegador antes de baixar. O app só usa o login para baixar; nada é enviado para fora do PC.</p>
              </div></details>
            </Secao>

            <Secao id="app" titulo="Cores do app" descricao="Só muda as cores destas telas. O visual dos vídeos fica em Estilo dos vídeos.">
              <CoresDoApp salvar={salvarNaHora} />
            </Secao>

            <Secao id="ajuda" titulo="Ajuda e primeiros passos" descricao="Para começar do zero num PC novo ou pedir ajuda de longe.">
              <div className="flex flex-wrap items-center gap-2">
                <Botao variante="secundario" icone={ListChecks} onClick={() => { reabrirPrimeirosPassos(); nav('/') }}>Ver os primeiros passos de novo</Botao>
                <BotaoCopiarDiagnostico />
              </div>
              <p className="mt-2 text-[12px] leading-[18px] text-texto3">O diagnóstico leva a versão, a ficha do PC, o teste da placa de vídeo e as últimas linhas do registro do app e da atualização. Não leva chaves, senhas, e-mails, nomes nem as pastas do seu usuário. O relatório pode conter nomes de vídeos; mande só para quem cuida do app.</p>
            </Secao>

            <Secao id="avancado" titulo="Avançado" descricao="Só mexa se souber o que está mudando.">
              <div className="grid grid-cols-2 gap-x-6 gap-y-4">
                <div>
                  <label className="rotulo" htmlFor="encoder">Exportação</label>
                  <Selecao id="encoder" value={c.encoder} onChange={(e) => set('encoder', e.target.value)}>
                    <option value="auto">Automática (usa a placa de vídeo se der)</option>
                    <option value="h264_amf">Placa AMD (RX 6600)</option>
                    <option value="libx264">Processador (mais lento)</option>
                  </Selecao>
                  {sistema && <p className="mt-1.5 text-[12px] text-texto3">Neste PC está usando: {nomeEncoder(sistema.encoder)}</p>}
                </div>
                <div>
                  <label className="rotulo" htmlFor="fps">Quadros por segundo</label>
                  <Selecao id="fps" value={c.fps_saida} onChange={(e) => set('fps_saida', e.target.value)}>
                    <option value="auto">Igual ao vídeo original</option><option value="30">30</option><option value="60">60</option>
                  </Selecao>
                </div>
                <div>
                  <label className="rotulo" htmlFor="whisper">Transcrição padrão</label>
                  <Selecao id="whisper" value={c.whisper_modelo} onChange={(e) => set('whisper_modelo', e.target.value as Config['whisper_modelo'])}>
                    <option value="large-v3-turbo">Precisa (recomendada)</option><option value="small">Rápida</option>
                  </Selecao>
                </div>
                <Numero rotulo="Núcleos para a transcrição" valor={c.whisper_threads} mudar={(v) => set('whisper_threads', v)} min={0} max={64} ajuda="0 = automático." />
                <div>
                  <label className="rotulo" htmlFor="esforco">Profundidade da análise</label>
                  <Selecao id="esforco" value={c.esforco} onChange={(e) => set('esforco', e.target.value as Config['esforco'])}>
                    <option value="low">Econômico (low)</option><option value="medium">Equilibrado (medium) · padrão</option>
                    <option value="high">Caprichado (high)</option><option value="xhigh">Máximo (xhigh) · gasta mais</option>
                  </Selecao>
                </div>
              </div>
            </Secao>
          </>
        )}
      </div>

      <BarraSalvar mudou={mudou} salvando={salvando} salvar={salvar} rotulo="Salvar configurações"
        desfazer={() => { if (salva) setC(structuredClone(salva)); refSerie.current?.desfazer(); refHashtags.current?.desfazer(); refIdentidade.current?.desfazer(); refLote.current?.desfazer() }} />
    </Pagina>
  )
}
