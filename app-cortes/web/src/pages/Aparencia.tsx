import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AlertTriangle, Check, ImagePlus, Loader2, Pencil, RotateCcw } from 'lucide-react'
import { api } from '../api/client'
import type { Aparencia, Enquadramento } from '../api/types'
import { useTrilha } from '../components/Layout'
import { PreviaCelular, TituloGancho, aparenciaDaPrevia, ehProvisorio, elementosDaPrevia } from '../components/PreviaCelular'
import { conflitosZonas } from '../components/SobreposicaoZonas'
import type { Plataforma } from '../components/SobreposicaoZonas'
import { AmostraLegenda } from '../components/LegendaPrevia'
import { GANCHOS_PADRAO, LEGENDAS_PADRAO, MAX_PALAVRAS_ESTILO, nomeGancho, nomeLegenda, vale } from '../lib/estilos'
import { setasRadio } from '../lib/teclado'
import { useToast } from '../components/Toast'
import { Abas, Aviso, BarraSalvar, Botao, Cartao, Cor, Deslizante, ErroCarregar, Esqueleto, Interruptor, Pagina, Segmentado } from '../components/ui'
import { recursosDo, useApp, useCanais } from '../lib/contexto'
import { cx } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { apiEfeitos } from '../api/efeitosProntos'
import { LogoCanal } from '../components/LogoCanal'
import { useAvisoSairSemSalvar } from '../lib/sairSemSalvar'
import { SeletorCanalEstilo } from '../components/EstiloPorCanal'

type Aba = 'titulo' | 'legenda' | 'identidade' | 'extras'
const BARRA_PADRAO = { mostrar: false, posicao: 'baixo' as const, cor: '#F5C518', so_longos: true }
const PALETA_FUNDO = ['#E5243B', '#FFE14D', '#7C5CFF', '#111111', '#FFFFFF', '#00B37E', '#FF7A00', '#1E88E5']

// amostras desenhadas pelo motor. O canal que não é de motorista tem a sua nas que mudam: sem "GANHO DA CORRIDA" e sem
// "+" de ganho (scripts/gerar_amostras_popup.py)
const AMOSTRA_NEUTRA = new Set(['card', 'etiqueta'])
const ESTILOS_POPUP: [string, string][] = [
  ['classico', 'Clássico'], ['etiqueta', 'Etiqueta'], ['card', 'Cartão'], ['neon', 'Neon'],
  ['adesivo', 'Adesivo'], ['balao', 'Balão'], ['contorno', 'Contorno'], ['vidro', 'Vidro'],
]

const ehAba = (v: string | null): v is Aba => v === 'titulo' || v === 'legenda' || v === 'identidade' || v === 'extras'
type Zonas = 'nenhuma' | Plataforma
const ehZonas = (v: string | null): v is Zonas => v === 'nenhuma' || v === 'tiktok' || v === 'reels' || v === 'shorts'

/** Amostra pequena de um estilo do gancho (o mesmo desenho da prévia, num quadro escuro). */
function AmostraGancho({ a, estilo, motorista = false }: { a: Aparencia; estilo: string; motorista?: boolean }) {
  // escala pela largura do cartão (nunca corta): o desenho é de um vídeo de 1080 px
  const caixa = useRef<HTMLDivElement>(null)
  const [larg, setLarg] = useState(160)
  useEffect(() => {
    const c = caixa.current
    if (!c) return
    const medir = () => setLarg(c.clientWidth)
    medir()
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(medir) : null
    ro?.observe(c)
    return () => ro?.disconnect()
  }, [])
  const k = Math.min(0.2, (larg - 12) / (1080 * 0.86))
  return (
    <div ref={caixa} aria-hidden className="flex h-[84px] items-center justify-center overflow-hidden rounded-lg bg-[linear-gradient(160deg,#27314f,#0b0c12_70%)] px-1.5">
      <div className="flex w-full justify-center">
        <TituloGancho t={{ ...a.titulo, tamanho_pct: 100 }} titulo={motorista ? 'Faturei R$ 340 hoje' : 'Ninguém esperava isso'} k={k} estilo={estilo} />
      </div>
    </div>
  )
}

/** O GET devolve o estilo já resolvido (ex.: "revelar"); salvo vazio = segue o padrão do canal: a tela guarda "". */
function normalizar(a: Aparencia): Aparencia {
  const { segue_canal, ...resto } = a
  const n = structuredClone(resto) as Aparencia
  if (segue_canal?.legenda) n.legenda.estilo = ''
  if (segue_canal?.gancho) n.titulo.estilo = ''
  return n
}

const ABAS_ESTILO: { id: Aba; nome: string }[] = [
  { id: 'titulo', nome: 'Título' }, { id: 'legenda', nome: 'Legenda' },
  { id: 'identidade', nome: 'Identidade' }, { id: 'extras', nome: 'Memes e extras' },
]

export default function AparenciaPagina() {
  useTrilha([{ rotulo: 'Ajustes' }, { rotulo: 'Estilo dos vídeos' }])
  const toast = useToast()
  const { config } = useApp()
  const canais = useCanais()
  const canalPadrao = canais.dados?.padrao ?? ''
  const [q] = useSearchParams()
  // P12 (1.4.1): estilo por canal (canal sem estilo próprio usa o geral, o de antes)
  const [canalEstilo, setCanalEstilo] = useState(() => q.get('canal') || '')
  const canalAtivo = canalEstilo || canalPadrao
  const { dados: salva, setDados: setSalva, erro: erroCarregar, carregando, recarregar } = useDados(() => api.aparencia(canalAtivo).then(normalizar), [canalAtivo])
  const { dados: estilos } = useDados(api.estilos)
  // listas de estilos que o motor conhece (estilo novo do motor aparece aqui sem mudar a tela)
  const { dados: opcoes } = useDados(api.opcoesAparencia)
  const { dados: infoLogo, setDados: setInfoLogo } = useDados(apiEfeitos.infoLogo)
  const [a, setA] = useState<Aparencia | null>(null)
  const [aba, setAba] = useState<Aba>(() => (ehAba(q.get('aba')) ? (q.get('aba') as Aba) : 'titulo'))
  const [zonas, setZonas] = useState<Zonas>(() => (ehZonas(q.get('zonas')) ? (q.get('zonas') as Zonas) : 'nenhuma'))
  // 1.7.3: a prévia começa pelo enquadramento padrão do tipo do canal (Podcast: Duas pessoas), como o Estúdio
  const padraoDoTipo: Enquadramento = canais.canalDe(canalAtivo)?.tipo === 'podcast' ? 'duplo' : 'auto'
  const [vistaEscolha, setVista] = useState<Enquadramento | 'horizontal' | null>(null)
  const vista: Enquadramento | 'horizontal' = vistaEscolha ?? padraoDoTipo
  useEffect(() => { setVista(null) }, [canalAtivo])
  const [salvando, setSalvando] = useState(false)
  const [enviandoAvatar, setEnviandoAvatar] = useState(false)
  const inputAvatar = useRef<HTMLInputElement>(null)

  useEffect(() => { if (salva && (!a || (salva.canal && a.canal !== salva.canal))) setA(structuredClone(salva)) }, [salva, a])
  const mudou = !!a && !!salva && JSON.stringify(a) !== JSON.stringify(salva)
  useAvisoSairSemSalvar(mudou)
  // nome e @ vêm só de Configurações › Canal (um lugar só); a aparência guarda a foto e a chave de mostrar
  // 1.7.2: nome e @ são do canal escolhido aqui
  const canalObj = canais.canalDe(canalAtivo)
  const motorista = recursosDo(canalObj).motorista
  const nomeCanal = canalObj?.identidade?.nome ?? config?.nome_canal ?? a?.identidade.nome ?? ''
  const arrobaCanal = canalObj?.identidade?.arroba ?? config?.arroba ?? a?.identidade.arroba ?? ''
  const identidadeProvisoria = ehProvisorio(nomeCanal, arrobaCanal)
  const marcaProvisoria = !!a && a.marca_dagua.mostrar && /^seu canal$/i.test(a.marca_dagua.texto.trim())
  /** o que a prévia mostra: o nome definido; com o provisório, a prévia não mostra a identidade como se fosse a final */
  const previa = a && aparenciaDaPrevia(a, { nome: nomeCanal, arroba: arrobaCanal }, config)
  // Celular da prévia cabe na altura da janela (em 1280×800 o de 290 px cortava embaixo).
  const [alturaJanela, setAlturaJanela] = useState(() => window.innerHeight)
  useEffect(() => {
    const f = () => setAlturaJanela(window.innerHeight)
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [])
  const [larguraJanela, setLarguraJanela] = useState(() => window.innerWidth)
  useEffect(() => {
    const f = () => setLarguraJanela(window.innerWidth)
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [])
  // abaixo de 1280 px a coluna da prévia tem 280 px (o celular cabe nela); acima, 400
  const larga = larguraJanela >= 1280
  const larguraCelularBase = (desconto: number) => Math.round(Math.max(170, Math.min(larga ? 290 : 216, (alturaJanela - 300 - desconto) * 0.48)))
  const set = (fn: (x: Aparencia) => void) => setA((v) => { if (!v) return v; const n = structuredClone(v); fn(n); return n })
  const ganchos = opcoes?.estilos_gancho?.length ? opcoes.estilos_gancho : GANCHOS_PADRAO
  const legendas = opcoes?.estilos_legenda?.length ? opcoes.estilos_legenda : LEGENDAS_PADRAO
  const ganchoDoCanal = opcoes?.gancho_padrao_canal?.[canalAtivo] || 'atual'
  /** estilo do gancho valendo: o escolhido, ou o padrão do canal ("" salvo) */
  const estiloGancho = (a?.titulo.estilo && ganchos.includes(a.titulo.estilo) ? a.titulo.estilo : ganchoDoCanal) || 'atual'
  const legendaDoCanal = opcoes?.legenda_padrao_canal?.[canalAtivo] || 'padrao'
  /** estilo da legenda valendo: o escolhido, ou o padrão do canal ("" salvo) */
  const estiloLegenda = (a?.legenda.estilo && legendas.includes(a.legenda.estilo) ? a.legenda.estilo : legendaDoCanal) || 'padrao'
  const vertical = vista !== 'horizontal'
  // editando a logo: a prévia mostra o momento depois do gancho (a logo só entra quando ele sai)
  const logoNaPrevia = aba === 'identidade' && !!a?.logo?.mostrar && !!infoLogo?.url
  const avisosZonas = a && previa && zonas !== 'nenhuma' && vertical
    ? conflitosZonas(zonas, elementosDaPrevia(previa, estiloGancho)) : []
  // o celular encolhe para a escolha das redes e os avisos caberem na tela junto com ele
  const larguraCelular = larguraCelularBase(44 + (zonas === 'nenhuma' ? 0 : avisosZonas.length ? 48 + avisosZonas.length * 20 : 28))

  async function salvar() {
    if (!a) return
    setSalvando(true)
    try {
      // nome e @ vazios: o app usa os de Configurações › Canal (assim não ficam duas versões)
      // com o nome ainda provisório, a identidade não vai para o vídeo
      const r = await api.salvarAparencia({ ...a, identidade: { ...a.identidade, nome: '', arroba: '', mostrar: a.identidade.mostrar && !identidadeProvisoria } }, canalAtivo)
      const nova = structuredClone({ ...a, canal: r?.canal ?? canalAtivo, estilo_proprio: r?.estilo_proprio ?? true })
      setA(nova)
      setSalva(structuredClone(nova))
      toast.ok('Estilo salvo. Vale para os próximos cortes e prévias.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  function avatar(f: File) {
    setEnviandoAvatar(true)
    api.enviarAvatar(f).promessa
      .then((r) => set((x) => { x.identidade.avatar_url = r.avatar_url }))
      .catch((e) => toast.erro(e))
      .finally(() => setEnviandoAvatar(false))
  }

  if (!a && erroCarregar && !carregando) {
    return <Pagina larga titulo="Estilo dos vídeos"><ErroCarregar titulo="Não consegui carregar o estilo dos vídeos" erro={erroCarregar} tentar={recarregar} /></Pagina>
  }
  if (!a) {
    return <Pagina larga titulo="Estilo dos vídeos"><div className="grid grid-cols-[minmax(0,1fr)_280px] gap-5 xl:grid-cols-[minmax(0,1fr)_400px] xl:gap-6"><Esqueleto className="h-[560px]" /><Esqueleto className="h-[560px]" /></div></Pagina>
  }

  return (
    <Pagina larga titulo="Estilo dos vídeos" descricao="Como o gancho, a legenda e a identidade do canal aparecem nos vídeos. Vale para a aba Estúdio, as prévias e os vídeos gerados."
      acoes={<>
        {(canais.dados?.canais.length ?? 0) > 1 && (
          <SeletorCanalEstilo canais={canais.dados!.canais} valor={canalAtivo} proprio={!!salva?.estilo_proprio} geral={!!salva?.estilo_geral} pendente={mudou}
            mudar={(c) => { setCanalEstilo(c); setA(null) }}
            voltarAoGeral={async () => {
              try { const r = normalizar(await api.estiloGeralNoCanal(canalAtivo)); setSalva(r); setA(structuredClone(r)); toast.ok('Este canal voltou a usar o estilo geral.') } catch (e) { toast.erro(e) }
            }} />
        )}
        <Botao variante="fantasma" icone={RotateCcw} disabled={!estilos} onClick={() => { const p = estilos?.find((e) => e.id === 'padrao'); if (p) setA(structuredClone({ ...p.aparencia, identidade: a.identidade })) }}>Restaurar padrão</Botao></>}>
      <div className="grid grid-cols-[minmax(0,1fr)_280px] gap-5 xl:grid-cols-[minmax(0,1fr)_400px] xl:gap-6">
        <div className="min-w-0 space-y-5">
          {/* estilos prontos */}
          <Cartao className="p-5">
            <h3 className="mb-3 text-[14px] font-semibold">Estilos prontos</h3>
            <div className="grid grid-cols-[repeat(auto-fill,minmax(88px,1fr))] gap-3">
              {(estilos ?? []).filter((e) => e.id !== 'podcast_roxo' || a.estilo === 'podcast_roxo' || salva?.estilo === 'podcast_roxo').map((e) => {
                const ativo = a.estilo === e.id
                const sugerido = e.id === 'podcast' && canalObj?.tipo === 'podcast'
                return (
                  <button key={e.id} type="button" aria-pressed={ativo}
                    onClick={() => setA(structuredClone({ ...e.aparencia, identidade: a.identidade, marca_dagua: a.marca_dagua, logo: a.logo }))}
                    aria-description={sugerido ? 'sugerido para podcast' : undefined}
                    className={cx('relative rounded-xl border p-2.5 text-left transition-colors', ativo ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/50 hover:border-linha2')}>
                    {/* amostra: nunca quebra linha; o ✓ fica fora dela, ao lado do nome */}
                    {sugerido && <span className="absolute -top-2 left-1/2 z-[1] -translate-x-1/2 whitespace-nowrap rounded-full bg-primario px-1.5 text-[10px] font-semibold uppercase leading-4 tracking-wide text-primario-texto" title="Sugerido para podcast">sugerido</span>}
                    <div aria-hidden className="flex h-14 flex-col items-center justify-center gap-1.5 overflow-hidden whitespace-nowrap rounded-lg bg-[#0b0c12] px-1">
                      <span className="rounded px-1.5 text-[12px] font-black leading-4" style={{ background: e.aparencia.titulo.fundo.mostrar ? e.aparencia.titulo.fundo.cor : 'transparent', color: e.aparencia.titulo.cor }}>GANCHO</span>
                      <span className="text-[12px] font-black leading-none text-white" style={{ WebkitTextStroke: '0.5px #000' }}>
                        É <span style={{ color: e.aparencia.legenda.cor_destaque }}>ISSO</span>
                      </span>
                    </div>
                    <div className="mt-2 flex items-start justify-between gap-1.5">
                      <span className="line-clamp-2 text-[13px] font-medium leading-4">{e.nome}</span>
                      {ativo && <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primario" aria-hidden><Check className="h-2.5 w-2.5 text-primario-texto" strokeWidth={3.5} /></span>}
                    </div>

                  </button>
                )
              })}
              {!estilos && [0, 1, 2, 3, 4].map((i) => <Esqueleto key={i} className="h-[104px]" />)}
            </div>
            {canalObj?.tipo === 'podcast' && <p className="mt-3 text-[12px] leading-[18px] text-texto3">O “Podcast” é o sugerido para canal de podcast: coral, com a prévia de duas pessoas.</p>}
          </Cartao>

          {/* controles */}
          {marcaProvisoria && (
            <Aviso tipo="alerta" icone={AlertTriangle}>
              A marca d’água ainda diz “SEU CANAL”. Troque o texto em Memes e extras ou desligue a marca d’água.
            </Aviso>
          )}
          <Cartao className="overflow-hidden">
            <Abas rotulo="Partes do estilo" idBase="estilo" className="px-3" abas={ABAS_ESTILO} valor={aba} mudar={setAba} />
            <div role="tabpanel" id={`estilo-painel-${aba}`} aria-labelledby={`estilo-${aba}`} className="p-5">

            {aba === 'titulo' && (
              <div className="grid grid-cols-1 gap-x-8 gap-y-5 lg:grid-cols-2">
                <div className="lg:col-span-2"><Interruptor ligado={a.titulo.mostrar} mudar={(v) => set((x) => { x.titulo.mostrar = v })} rotulo="Mostrar o gancho no topo do vídeo" descricao="O título-gancho aparece nos primeiros segundos." /></div>
                <div className="lg:col-span-2">
                  <div className="rotulo" id="rotulo-estilo-gancho">Estilo do gancho</div>
                  <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3" role="radiogroup" aria-labelledby="rotulo-estilo-gancho">
                    {['', ...ganchos].map((g) => {
                      const ativo = (a.titulo.estilo ?? '') === g
                      const n = g ? nomeGancho(g) : { nome: `Padrão do canal (${nomeGancho(ganchoDoCanal).nome})`, texto: 'Segue o estilo escolhido para o canal.' }
                      return (
                        <button key={g || 'canal'} type="button" role="radio" aria-checked={ativo} title={n.texto} tabIndex={ativo ? 0 : -1}
                          onKeyDown={(e) => setasRadio(e, ['', ...ganchos], a.titulo.estilo ?? '', (v) => set((x) => { x.titulo.estilo = v }))}
                          onClick={() => set((x) => { x.titulo.estilo = g })}
                          className={cx('rounded-xl border p-2 text-left transition-colors', ativo ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/50 hover:border-linha2')}>
                          <AmostraGancho a={a} estilo={g || ganchoDoCanal} motorista={motorista} />
                          <span className="mt-1.5 flex items-start justify-between gap-1 text-[13px] font-medium leading-[18px]">
                            <span>{n.nome}</span>
                            {ativo && <span className="mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primario" aria-hidden><Check className="h-2.5 w-2.5 text-primario-texto" strokeWidth={3.5} /></span>}
                          </span>
                        </button>
                      )
                    })}
                  </div>
                  <p className="mt-1.5 text-[12px] text-texto3">{nomeGancho(estiloGancho).texto}{estiloGancho !== 'atual' ? ' Para mudar a cor do texto e a caixa, escolha Caixa colorida.' : ''}</p>
                  {estiloGancho === 'noticia' && (
                    <div className="mt-3 max-w-xs">
                      <label className="rotulo" htmlFor="t-rotulo">Texto do rótulo vermelho</label>
                      <input id="t-rotulo" className="campo" maxLength={18} value={a.titulo.rotulo_noticia ?? 'URGENTE'} onChange={(e) => set((x) => { x.titulo.rotulo_noticia = e.target.value })} />
                    </div>
                  )}
                </div>
                {estiloGancho === 'atual' && (
                  <div className="lg:col-span-2"><Cor rotulo="Cor do texto" valor={a.titulo.cor} mudar={(v) => set((x) => { x.titulo.cor = v })} /></div>
                )}
                <Deslizante rotulo="Tamanho" valor={a.titulo.tamanho_pct} min={60} max={160} mudar={(v) => set((x) => { x.titulo.tamanho_pct = v })} />
                <Deslizante rotulo="Largura máxima" valor={a.titulo.largura_max_pct} min={50} max={96} mudar={(v) => set((x) => { x.titulo.largura_max_pct = v })} />
                {estiloGancho === 'atual' && <div className="rounded-xl border border-linha p-4 lg:col-span-2">
                  <Interruptor compacto ligado={a.titulo.fundo.mostrar} mudar={(v) => set((x) => { x.titulo.fundo.mostrar = v })} rotulo="Caixa de fundo atrás do título" />
                  {a.titulo.fundo.mostrar && (
                    <div className="mt-3 grid grid-cols-2 gap-x-8 gap-y-4">
                      <div>
                        <div className="rotulo">Cor da caixa</div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          {PALETA_FUNDO.map((c) => (
                            <button key={c} type="button" aria-label={`Cor ${c}`} onClick={() => set((x) => { x.titulo.fundo.cor = c })}
                              aria-pressed={a.titulo.fundo.cor.toUpperCase() === c}
                              className={cx('h-8 w-8 rounded-full border-2', a.titulo.fundo.cor.toUpperCase() === c ? 'border-texto shadow-[0_0_0_2px_rgb(var(--painel))_inset]' : 'border-contorno-fino')} style={{ background: c }} />
                          ))}
                          <label className="relative h-[34px] w-[34px] cursor-pointer overflow-hidden rounded-full border border-dashed border-contorno-fino" title="Outra cor"
                            style={{ background: PALETA_FUNDO.includes(a.titulo.fundo.cor.toUpperCase()) ? undefined : a.titulo.fundo.cor }}>
                            <input type="color" className="absolute inset-0 h-full w-full cursor-pointer opacity-0" value={a.titulo.fundo.cor} onChange={(e) => set((x) => { x.titulo.fundo.cor = e.target.value.toUpperCase() })} aria-label="Outra cor" />
                            <span aria-hidden className="pointer-events-none flex h-full w-full items-center justify-center text-[16px] text-texto2">+</span>
                          </label>
                        </div>
                      </div>
                      <Deslizante rotulo="Opacidade" valor={a.titulo.fundo.opacidade_pct} min={20} max={100} mudar={(v) => set((x) => { x.titulo.fundo.opacidade_pct = v })} />
                    </div>
                  )}
                </div>}
                <Deslizante rotulo="Espaço entre linhas" valor={a.titulo.espacamento_pct} min={80} max={140} mudar={(v) => set((x) => { x.titulo.espacamento_pct = v })} />
                <Deslizante rotulo="Posição vertical (do topo)" valor={a.titulo.pos_y_pct} min={3} max={60} mudar={(v) => set((x) => { x.titulo.pos_y_pct = v })} />
                <Deslizante rotulo="Posição horizontal" valor={a.titulo.pos_x_pct} min={30} max={70} mudar={(v) => set((x) => { x.titulo.pos_x_pct = v })} />
              </div>
            )}

            {aba === 'legenda' && (
              <div className="grid grid-cols-1 gap-x-8 gap-y-5 lg:grid-cols-2">
                <div className="lg:col-span-2">
                  <div className="rotulo" id="rotulo-estilo-legenda">Estilo da legenda</div>
                  <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-2" role="radiogroup" aria-labelledby="rotulo-estilo-legenda">
                    {['', ...legendas].map((id) => {
                      const ativo = (a.legenda.estilo ?? '') === id
                      const n = id ? nomeLegenda(id) : { nome: `Padrão do canal (${nomeLegenda(legendaDoCanal).nome})`, texto: 'Segue o estilo escolhido para o canal.' }
                      return (
                        <button key={id || 'canal'} type="button" role="radio" aria-checked={ativo} tabIndex={ativo ? 0 : -1}
                          onKeyDown={(e) => setasRadio(e, ['', ...legendas], a.legenda.estilo ?? '', (v) => set((x) => { x.legenda.estilo = v }))}
                          onClick={() => set((x) => { x.legenda.estilo = id })}
                          className={cx('relative rounded-xl border p-2 text-left transition-colors',
                            ativo ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/50 hover:border-linha2')}>
                          <AmostraLegenda estilo={id || legendaDoCanal} l={a.legenda} motorista={motorista} />
                          <span className="mt-1.5 flex items-start justify-between gap-1.5 px-1 text-[13px] font-medium leading-[18px] text-texto">
                            <span>{n.nome}</span>
                            {ativo && <span className="mt-px flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primario" aria-hidden><Check className="h-2.5 w-2.5 text-primario-texto" strokeWidth={3.5} /></span>}
                          </span>
                          <span className="mt-0.5 block px-1 text-[12px] leading-4 text-texto3">{n.texto || 'Estilo novo: veja na prévia de um corte.'}</span>
                        </button>
                      )
                    })}
                  </div>
                </div>
                {/* só os controles que o motor usa neste estilo (mapa em lib/estilos.ts, conferido em legendas.py) */}
                <p className="text-[12px] leading-[18px] text-texto3 lg:col-span-2">
                  A letra vem do estilo. Abaixo ficam só os ajustes que valem para “{nomeLegenda(estiloLegenda).nome}”.
                </p>
                {vale(estiloLegenda, 'cor') && <Cor rotulo="Cor das palavras" valor={a.legenda.cor} mudar={(v) => set((x) => { x.legenda.cor = v })} />}
                {vale(estiloLegenda, 'cor_destaque') && (
                  <div>
                    <Cor rotulo="Cor da palavra em destaque" valor={a.legenda.cor_destaque} mudar={(v) => set((x) => { x.legenda.cor_destaque = v })} />
                    <p className="text-[12px] leading-4 text-texto3">Dinheiro sai sempre em verde.</p>
                  </div>
                )}
                {vale(estiloLegenda, 'contorno') && <Interruptor compacto ligado={a.legenda.contorno} mudar={(v) => set((x) => { x.legenda.contorno = v })} rotulo="Contorno preto nas letras" />}
                <Deslizante rotulo="Tamanho" valor={a.legenda.tamanho_pct} min={60} max={160} mudar={(v) => set((x) => { x.legenda.tamanho_pct = v })} />
                <Deslizante rotulo="Posição vertical (do topo)" valor={a.legenda.pos_y_pct} min={40} max={90} mudar={(v) => set((x) => { x.legenda.pos_y_pct = v })} />
                {vale(estiloLegenda, 'palavras') && (
                  <div>
                    <Deslizante rotulo="Palavras por vez" sufixo="" valor={a.legenda.max_palavras} min={1} max={MAX_PALAVRAS_ESTILO[estiloLegenda] ?? 6} mudar={(v) => set((x) => { x.legenda.max_palavras = v })} />
                    {MAX_PALAVRAS_ESTILO[estiloLegenda] && <p className="text-[12px] leading-4 text-texto3">Neste estilo, no máximo {MAX_PALAVRAS_ESTILO[estiloLegenda]}.</p>}
                  </div>
                )}
                {vale(estiloLegenda, 'emoji') && (
                  <div className="rounded-xl border border-linha px-4 py-1 lg:col-span-2">
                    <Interruptor ligado={!!a.legenda.emoji} mudar={(v) => set((x) => { x.legenda.emoji = v })} rotulo="Emoji na palavra forte"
                      descricao="Um emoji pequeno do lado da palavra mais forte da frase (dinheiro, susto, risada). No máximo um de vez em quando, para não poluir." />
                  </div>
                )}
                <div className="border-t border-linha pt-2 lg:col-span-2">
                  <Interruptor rotulo="Cor por quem fala (teste)" ligado={a.memes.cor_por_voz ?? false} mudar={(v) => set((x) => { x.memes.cor_por_voz = v })}
                    descricao={motorista ? 'Em teste: quando outra pessoa fala (uma passageira, por exemplo), a legenda dela fica rosa. Com barulho do carro ou a voz de quem grava empolgada, pode pintar a fala errada de rosa; confira na prévia antes de usar.' : 'Em teste: quando outra pessoa fala (um convidado, por exemplo), a legenda dela fica rosa. Com barulho ou a voz empolgada, pode pintar a fala errada de rosa; confira na prévia antes de usar.'} />
                </div>
              </div>
            )}

            {aba === 'identidade' && (
              <div className="space-y-4">
                {identidadeProvisoria && (
                  <Aviso tipo="alerta" icone={AlertTriangle} titulo={nomeCanal ? 'Falta o @ do canal' : 'O nome do canal ainda é o provisório'}
                    acao={<Link to="/configuracoes?aba=canal#canal" className="inline-flex h-8 items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto hover:border-linha2 hover:bg-painel3"><Pencil className="h-3.5 w-3.5" />Definir agora</Link>}>
                    {nomeCanal ? 'Escreva o @' : 'Defina o nome e o @'} deste canal (Configurações › Canal) para poder ligar a identidade no vídeo. Até lá, a prévia não mostra a identidade.
                  </Aviso>
                )}
                {/* com o nome provisório a chave fica desligada (e travada): nada de "SEU CANAL" num vídeo de verdade */}
                <Interruptor ligado={a.identidade.mostrar && !identidadeProvisoria} mudar={(v) => set((x) => { x.identidade.mostrar = v })}
                  desativado={identidadeProvisoria}
                  rotulo="Mostrar a identidade do canal no vídeo"
                  descricao={identidadeProvisoria ? (nomeCanal ? 'Fica desligada até o @ ser definido.' : 'Fica desligada até o nome e o @ serem definidos.') : 'Foto, nome e @ no canto de baixo.'} />
                <div className="flex flex-wrap items-center gap-x-5 gap-y-3 rounded-xl border border-linha p-4">
                  <div className="relative h-16 w-16 shrink-0 overflow-hidden rounded-full border-2 border-linha2 bg-primario">
                    {a.identidade.avatar_url ? <img src={a.identidade.avatar_url} alt="Foto do canal" className="h-full w-full object-cover" />
                      : <span aria-hidden className="flex h-full w-full items-center justify-center text-[24px] font-bold text-primario-texto">{(nomeCanal || 'S').slice(0, 1)}</span>}
                    {enviandoAvatar && <span className="absolute inset-0 flex items-center justify-center bg-black/60"><Loader2 className="h-5 w-5 animate-spin" /></span>}
                  </div>
                  <div className="min-w-[150px] flex-1">
                    <div className="truncate text-[15px] font-semibold" title={nomeCanal}>{nomeCanal || 'Sem nome'}</div>
                    <div className="truncate text-[13px] text-texto2">{arrobaCanal || 'sem @'}</div>
                    <Link to="/configuracoes?aba=canal#canal" className="-ml-2 mt-0.5 inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-lg px-2 text-[13px] text-primario-claro hover:bg-painel2 hover:underline">
                      <Pencil className="h-3.5 w-3.5" />Editar nome e @
                    </Link>
                  </div>
                  <div className="shrink-0">
                    <Botao icone={ImagePlus} onClick={() => inputAvatar.current?.click()} carregando={enviandoAvatar}>Trocar foto</Botao>
                    <p className="mt-1.5 text-[12px] text-texto3">PNG ou JPG quadrado, 400 × 400 ou mais.</p>
                    <input ref={inputAvatar} type="file" accept="image/png,image/jpeg" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) avatar(f); e.target.value = '' }} />
                  </div>
                </div>
                <LogoCanal valor={a.logo} mudar={(l) => set((x) => { x.logo = l })} info={infoLogo} setInfo={setInfoLogo} />
              </div>
            )}

            {aba === 'extras' && (
              <div className="space-y-5">
                <div className="rounded-xl border border-linha px-4 py-2">
                  <Interruptor rotulo="Comentários na tela" ligado={a.memes.comentarios ?? true} mudar={(v) => set((x) => { x.memes.comentarios = v })}
                    descricao={<>Liga ou desliga todas as frases de “narrador” na tela, como “Ele não esperava essa”. Com o Claude, ele escreve até 2 por corte. Sem IA, entra o <b className="font-medium text-texto2">comentário automático</b> (1 frase pronta), se estiver ligado em Configurações › Lote e regras.</>} />
                </div>
                <div className="rounded-xl border border-linha p-4">
                  <div className="mb-1 text-[14px] font-medium">Memes</div>
                  <p className="mb-2 text-[12px] text-texto3">Só entram quando fazem sentido no momento e quando as referências usam esse recurso.</p>
                  <div className="divide-y divide-linha">
                    <Interruptor compacto ligado={a.memes.emojis} mudar={(v) => set((x) => { x.memes.emojis = v })} rotulo="Emojis de reação" descricao="Um 😂 ou 😳 rápido nos momentos de impacto." />
                    <Interruptor compacto ligado={a.memes.emoji_animado ?? false} mudar={(v) => set((x) => { x.memes.emoji_animado = v })} rotulo="Emojis animados" descricao="O emoji entra com um pulinho em vez de aparecer parado." />
                    <Interruptor compacto ligado={a.memes.zoom} mudar={(v) => set((x) => { x.memes.zoom = v })} rotulo="Zoom alternado nos cortes secos" descricao="A cada corte seco, o quadro alterna entre normal e um pouco mais perto." />
                    <Interruptor compacto ligado={a.memes.zoom_enfase ?? false} mudar={(v) => set((x) => { x.memes.zoom_enfase = v })} rotulo="Zoom suave nos momentos fortes" descricao="Aproxima devagar nas risadas, sustos e falas de impacto." />
                  </div>
                </div>
                <div className="rounded-xl border border-linha p-4">
                  <div className="mb-1 text-[14px] font-medium">Pop-ups</div>
                  <p className="mb-2 text-[12px] text-texto3">Aparecem na hora em que alguém fala um número, longe do rosto. O estilo vale para todos.</p>
                  <div className="divide-y divide-linha">
                    <Interruptor compacto ligado={a.memes.popup_dinheiro ?? false} mudar={(v) => set((x) => { x.memes.popup_dinheiro = v })} rotulo="Dinheiro" descricao="“R$ 340” quando alguém fala um valor." />
                    <Interruptor compacto ligado={a.memes.popup_numeros ?? true} desativado={!(a.memes.popup_dinheiro ?? false)} mudar={(v) => set((x) => { x.memes.popup_numeros = v })} rotulo={motorista ? 'Distância, horas e corridas' : 'Distância e horas'} descricao={motorista ? '“143 km”, “14 h”, “12 corridas”.' : '“5 km”, “3 h”.'} />
                  </div>
                  <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4" role="radiogroup" aria-label="Estilo dos pop-ups">
                    {ESTILOS_POPUP.map(([id, nome]) => {
                      const ativo = (a.memes.estilo_popup ?? 'classico') === id
                      return (
                        <button key={id} type="button" role="radio" aria-checked={ativo} onClick={() => set((x) => { x.memes.estilo_popup = id })}
                          className={cx('overflow-hidden rounded-lg border text-left transition-colors', ativo ? 'border-primario-contorno ring-2 ring-primario-contorno/40' : 'border-linha hover:border-linha2')}>
                          <img src={`/popups/${!motorista && AMOSTRA_NEUTRA.has(id) ? 'neutro/' : ''}${id}.jpg`} alt="" className="aspect-[13/6] w-full object-cover" />
                          <span className={cx('block px-2 py-1.5 text-[12px] font-medium', ativo ? 'text-primario-claro' : 'text-texto2')}>{nome}</span>
                        </button>
                      )
                    })}
                  </div>
                </div>
                {/* 1.6.2 (R4): barra de progresso (desligada por padrão; posição e cor) */}
                <div className="rounded-xl border border-linha p-4">
                  <Interruptor compacto ligado={!!a.barra_progresso?.mostrar} rotulo="Barra de progresso (opcional)"
                    mudar={(v) => set((x) => { x.barra_progresso = { ...BARRA_PADRAO, ...x.barra_progresso, mostrar: v } })}
                    descricao="Uma faixa fina que enche enquanto o vídeo passa: a pessoa vê quanto falta e tende a assistir até o fim. Só nos vídeos em pé." />
                  {a.barra_progresso?.mostrar && (
                    <div className="mt-3 space-y-2">
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="text-[13px] text-texto2" id="rotulo-barra-pos">Posição</span>
                        <Segmentado tam="sm" valor={a.barra_progresso.posicao ?? 'baixo'} mudar={(v: 'baixo' | 'topo') => set((x) => { x.barra_progresso = { ...BARRA_PADRAO, ...x.barra_progresso, posicao: v } })}
                          opcoes={[{ valor: 'baixo', rotulo: 'Embaixo' }, { valor: 'topo', rotulo: 'No topo' }]} />
                      </div>
                      <div className="max-w-xs"><Cor rotulo="Cor da barra" valor={a.barra_progresso.cor || BARRA_PADRAO.cor} mudar={(v) => set((x) => { x.barra_progresso = { ...BARRA_PADRAO, ...x.barra_progresso, cor: v } })} /></div>
                      <Interruptor compacto ligado={a.barra_progresso.so_longos !== false} rotulo="Só nos cortes de mais de 1 min"
                        mudar={(v) => set((x) => { x.barra_progresso = { ...BARRA_PADRAO, ...x.barra_progresso, so_longos: v } })}
                        descricao="Desligado: em todos os vídeos em pé. Fica colada na borda, longe da legenda e dos botões da rede." />
                    </div>
                  )}
                </div>
                <div className="rounded-xl border border-linha p-4">
                  <Interruptor compacto ligado={a.marca_dagua.mostrar} mudar={(v) => set((x) => { x.marca_dagua.mostrar = v })} rotulo="Marca d’água (opcional)" descricao="Desligada por padrão. Texto discreto no canto de cima; só faz sentido se alguém estiver repostando os vídeos." />
                  {a.marca_dagua.mostrar && <input className="campo mt-3 max-w-xs" value={a.marca_dagua.texto} aria-label="Texto da marca d’água" onChange={(e) => set((x) => { x.marca_dagua.texto = e.target.value })} />}
                </div>
              </div>
            )}
            </div>
          </Cartao>
        </div>

        {/* prévia */}
        <Cartao className="sticky top-6 h-fit p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-[14px] font-semibold">Prévia ao vivo</h3>
            {mudou && <span className="flex items-center gap-1.5 text-[12px] text-texto2"><span className="h-2 w-2 rounded-full bg-atencao" aria-hidden />Não salvo</span>}
          </div>
          <Segmentado tam="sm" valor={vista} mudar={setVista} className={cx('mb-2 w-full', !larga && '!grid grid-cols-2')} opcoes={[
            { valor: 'auto', rotulo: 'Rosto' }, { valor: 'duplo', rotulo: 'Duas pessoas' }, { valor: 'cinema', rotulo: 'Desfocado' }, { valor: 'horizontal', rotulo: '16:9' },
          ]} />
          {vertical && (
            <div className="mb-3 flex flex-wrap items-center gap-x-2 gap-y-1">
              <span className="shrink-0 text-[12px] font-medium text-texto2" id="rotulo-zonas" title="Áreas que os botões e textos de cada rede cobrem no celular">Botões da rede</span>
              <Segmentado tam="sm" className={larga ? 'min-w-[200px] flex-1' : '!grid w-full grid-cols-2'} valor={zonas} mudar={setZonas} opcoes={[
                { valor: 'nenhuma', rotulo: 'Nenhuma' }, { valor: 'tiktok', rotulo: 'TikTok' }, { valor: 'reels', rotulo: 'Reels' }, { valor: 'shorts', rotulo: 'Shorts' },
              ]} />
            </div>
          )}
          {vertical && zonas !== 'nenhuma' && (avisosZonas.length ? (
            <Aviso tipo="alerta" className="mb-3 py-2">
              <ul className="space-y-0.5">{avisosZonas.map((t) => <li key={t}>{t}</li>)}</ul>
            </Aviso>
          ) : (
            <p className="mb-3 text-[12px] leading-[18px] text-sucesso">Nada importante embaixo dos botões do {zonas === 'tiktok' ? 'TikTok' : zonas === 'reels' ? 'Reels' : 'Shorts'}.</p>
          ))}
          {logoNaPrevia && <p className="mb-2 text-[12px] text-texto3">Mostrando depois do gancho: é quando a logo aparece.</p>}
          <div className="flex items-center justify-center rounded-xl bg-[radial-gradient(circle_at_50%_30%,rgb(var(--primario)/var(--brilho-a)),transparent_70%)] py-2">
            <PreviaCelular aparencia={previa ?? a} modo={vista === 'horizontal' ? 'cinema' : vista} horizontal={vista === 'horizontal'} largura={vista === 'horizontal' ? 350 : larguraCelular}
              estiloGancho={estiloGancho} estiloLegenda={estiloLegenda} zonas={vertical && zonas !== 'nenhuma' ? zonas : null}
              logoUrl={infoLogo?.url} motorista={motorista} {...(logoNaPrevia ? { titulo: '' } : {})} />
          </div>
        </Cartao>
      </div>
      <BarraSalvar mudou={mudou} salvando={salvando} salvar={salvar} desfazer={() => salva && setA(structuredClone(salva))} rotulo="Salvar estilo" />
    </Pagina>
  )
}
