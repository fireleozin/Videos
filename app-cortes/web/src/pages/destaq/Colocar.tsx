// "+ Colocar": texto, efeito, meme, som e música. Tudo entra onde a agulha está e já fica escolhido.
import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Mic, Music2, Plus, Smile, Sparkles, Type, Video, Volume2, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Op, OpcaoAcervo } from '../../api/tiposDestaq'
import { Botao, BotaoIcone } from '../../components/ui'
import { useToast } from '../../components/Toast'
import { DUR_PADRAO } from '../../lib/destaq/ops.ts'
import { pedirMaisVideos } from './AcrescentarVideos'
import { useEditor } from './editor'
import { ListaAcervo } from './paineis/Acervo'
import { MUSICA_ENTROU, useBaixando } from './paineis/chegando'
import { ListaMusicas } from './paineis/Musicas'
import { naAgulha, porEEscolher, semFoco } from './paineis/comum'
import { BORRAR, Cena, EFEITOS, emendaPerto, opDoEfeito, pedirArea } from './paineis/Efeitos'
import { DoMeuPc, porSom } from './paineis/DoMeuPc'
import { TEXTO_EM_CIMA } from './paineis/lugarTexto'
import { Flutuante } from './paineis/Flutuante'
import { BotoesDoCelular } from './paineis/SonsDoCelular'
import { BotaoNome } from './linha/BotaoNome'
import { musicaDe } from './linha/tempo'
import { mmssCurto } from './nomes'

type Tela = 'menu' | 'efeito' | 'meme' | 'som' | 'narracao' | 'musica'
const OPCOES: { id: Tela | 'texto' | 'video'; nome: string; dica: string; icone: LucideIcon; cor: string }[] = [
  { id: 'texto', nome: 'Texto', dica: 'Escreva na tela', icone: Type, cor: 'text-tl-texto' },
  { id: 'efeito', nome: 'Efeito', dica: 'Zoom, câmera lenta, borrar', icone: Sparkles, cor: 'text-tl-efeito' },
  { id: 'meme', nome: 'Meme', dica: 'Risada, susto, figuras', icone: Smile, cor: 'text-tl-meme' },
  { id: 'som', nome: 'Som', dica: 'Moeda, sino, risada', icone: Volume2, cor: 'text-tl-meme' },
  { id: 'narracao', nome: 'Narração', dica: 'A sua voz por cima do vídeo', icone: Mic, cor: 'text-texto2' },
  { id: 'musica', nome: 'Música', dica: 'As suas, ou busque outra', icone: Music2, cor: 'text-tl-musica' },
  { id: 'video', nome: 'Mais vídeos', dica: 'Aqui ou no fim do projeto', icone: Video, cor: 'text-texto2' },
]
const TITULO: Record<Exclude<Tela, 'menu'>, string> = { efeito: 'Efeito', meme: 'Meme', som: 'Som', narracao: 'Narração', musica: 'Música' }

/** `barra`: na linha do tempo, com o nome ao lado do desenho. Sem ela, o botão pequeno do celular, com o nome embaixo. */
export function Colocar({ barra }: { barra?: boolean }) {
  const ed = useEditor()
  const { largura, edl, relogio, projeto } = ed
  const toast = useToast()
  const [tela, setTela] = useState<Tela | null>(null)
  const ref = useRef<HTMLSpanElement>(null)
  const celular = largura === 'celular', vindo = useBaixando(ed.id)
  // o chat abre direto na lista certa ("bota uma música" → Escolher)
  useEffect(() => {
    // o que está escondido (celular deitado tem mais de um botão destes na página) não abre
    const abrir = (e: Event) => { if (!ref.current?.querySelector('button')?.getClientRects().length) return; relogio.pausar(); setTela((e as CustomEvent<Tela>).detail) }
    window.addEventListener('destaq:colocar', abrir)
    return () => window.removeEventListener('destaq:colocar', abrir)
  }, [relogio])
  // a música que estava baixando chegou e já entrou
  useEffect(() => {
    const f = () => setTela((t) => (t === 'musica' ? null : t))
    window.addEventListener(MUSICA_ENTROU, f)
    return () => window.removeEventListener(MUSICA_ENTROU, f)
  }, [])
  // o texto novo não achou lugar livre (também o que veio da fala ou do chat). Só um dos botões na página avisa
  useEffect(() => {
    const f = () => { if (ref.current === document.querySelector('[data-colocar]')) toast.info('Já há textos em todos os lugares deste momento. Arraste este para um lugar livre.') }
    window.addEventListener(TEXTO_EM_CIMA, f)
    return () => window.removeEventListener(TEXTO_EM_CIMA, f)
  }, [toast])
  const fechar = () => { setTela(null); ref.current?.querySelector('button')?.focus({ preventScroll: true }) }
  const onde = () => { const a = naAgulha(ed); if (!a) toast.erro('Não há vídeo neste ponto.'); return a }
  const por = (f: (a: { video: string; inicio: number }) => void) => { const a = onde(); if (a) { setTela(null); f(a) } }

  const texto = () => por((a) => {
    porEEscolher(ed, { op: 'texto.inserir', ...a, fim: a.inicio + DUR_PADRAO.texto, texto: 'Seu texto' })
    // no celular a linha do tempo cobre os ajustes: fecha, para o campo de escrever aparecer
    ed.abrirLinha(false)
  })
  const midia = (x: OpcaoAcervo, baixar: boolean) => por((a) => porEEscolher(ed, {
    op: 'midia.inserir', ...a, fim: a.inicio + Math.max(0.2, x.dur ?? 1.5), origem: x.origem, ref: x.ref, nome: x.nome, midia: x.midia, ...(baixar ? { estado: 'esperando' } : {}),
  }))
  const doPc = (x: OpcaoAcervo) => {
    if (tela !== 'narracao') { midia(x, false); return }
    if (x.midia !== 'som') { toast.erro('A narração precisa ser um arquivo de som. Para uma imagem ou um vídeo, use Meme.'); return }
    if (onde()) { setTela(null); porSom(ed, x, 'narracao') }
  }
  const opMusica = (f: { id: string; titulo: string }): Op | null => {
    const a = onde()
    // toca até o fim do vídeo pronto; posta no começo, vale para o vídeo todo (e continua valendo se ele crescer).
    // Com o vídeo parado no fim, não sobraria música para ouvir: vale para o vídeo todo também
    return a && { op: 'musica.inserir', faixa: f.id, nome: f.titulo, ...(relogio.t < 0.5 || relogio.t > edl.total_final - 1 ? { inteiro: true } : musicaDe(edl, relogio.t, edl.total_final) ?? a), comeco: 0, volume: 'medio', ajuste: 0 }
  }
  // clique duplo no botão abre e deixa aberto
  const abrir = (e: React.MouseEvent) => { if (tela) { if (e.detail < 2) fechar() } else { relogio.pausar(); setTela('menu') } }
  const emenda = tela === 'efeito' ? emendaPerto(edl, relogio.t) : null
  return (
    <span ref={ref} data-colocar className="relative inline-flex shrink-0">
      {!barra && vindo && <span aria-hidden data-baixando className="num pointer-events-none absolute -top-3.5 left-1/2 z-[1] flex -translate-x-1/2 items-center gap-0.5 rounded-full border border-tl-musica bg-painel px-1.5 text-[12px] font-medium leading-[16px] text-texto"><Music2 className="h-3 w-3 text-tl-musica" />{vindo.porcento}%</span>}
      {barra ? <Botao tam="sm" icone={Plus} className={celular ? 'h-11' : undefined} disabled={edl.total_final <= 0} aria-haspopup="dialog" aria-expanded={!!tela} {...semFoco} onClick={abrir}>Colocar</Botao>
        : <BotaoNome icone={Plus} nome="Colocar" aria-label={vindo ? `Colocar. ${vindo.frase}` : undefined} className="border-primario-borda" disabled={edl.total_final <= 0} aria-haspopup="dialog" aria-expanded={!!tela} {...semFoco} onClick={abrir} />}
      {tela && (
        <Flutuante ancora={ref} fechar={fechar} rotulo="Colocar no vídeo" folha={celular} largura={tela === 'menu' ? 290 : tela === 'efeito' ? 430 : 380} chave={tela}
          aoEsc={() => { if (tela === 'menu') return false; setTela('menu'); return true }}>
          <div className="flex shrink-0 items-center gap-2 px-3 pb-2 pt-2.5">
            {tela !== 'menu' && <BotaoIcone icone={ChevronLeft} rotulo="Voltar" className="dc-quadrado border border-linha/70" onClick={() => setTela('menu')} />}
            <h3 className="flex-1 text-[14px] font-semibold tracking-normal text-texto">{tela === 'menu' ? `Colocar em ${mmssCurto(relogio.t)}` : TITULO[tela]}</h3>
            <BotaoIcone icone={X} rotulo="Fechar" className="dc-quadrado border border-linha/70" onClick={fechar} />
          </div>
          {tela === 'menu' && (
            <div role="menu" aria-label="O que colocar" data-colunas className="grid min-h-0 gap-1 overflow-y-auto px-2 pb-2 pt-1 [@media(max-height:500px)_and_(min-width:560px)]:grid-cols-2">
              {OPCOES.map((o) => (
                <Botao key={o.id} role="menuitem" data-seta data-foco={o.id === 'texto' ? '' : undefined} variante="fantasma" className="h-12 w-full !justify-start gap-3 !border-transparent !px-2.5 text-left hover:!border-linha2"
                  onClick={() => { if (o.id === 'texto') texto(); else if (o.id === 'video') { setTela(null); pedirMaisVideos('aqui') } else setTela(o.id) }}>
                  <o.icone className={`h-[18px] w-[18px] shrink-0 ${o.cor}`} aria-hidden />
                  <span className="min-w-0 flex-1"><span className="block text-[14px] leading-5 text-texto">{o.nome}</span><span className="block truncate text-[12px] font-normal leading-4 text-texto2">{o.id === 'musica' && vindo ? vindo.frase : o.dica}</span></span>
                  {o.id !== 'texto' && o.id !== 'video' && <ChevronRight className="h-4 w-4 shrink-0 text-texto3" aria-hidden />}
                </Botao>
              ))}
            </div>
          )}
          {tela === 'efeito' && (
            <div role="menu" aria-label="Efeitos" data-colunas className="grid min-h-0 grid-cols-2 gap-1.5 overflow-y-auto px-3 pb-3 pt-1">
              {EFEITOS.map((x, k) => {
                const sem = x.tipo === 'transicao' && !emenda
                return (
                  <button key={x.id} type="button" role="menuitem" data-seta data-foco={k ? undefined : ''} disabled={sem} title={sem ? 'A transição entra entre dois pedaços. Divida o vídeo antes.' : undefined}
                    onClick={() => por((a) => { const e = x.tipo === 'transicao' ? emenda : null; if (porEEscolher(ed, opDoEfeito(x, e ?? a)) && e) { ed.irPara(e.video, e.inicio); toast.info('A transição entrou na emenda mais perto.') } })}
                    className="flex items-center gap-2.5 rounded-[10px] border border-linha bg-painel2 p-1.5 text-left transition-colors hover:border-linha2 hover:bg-painel3 disabled:cursor-not-allowed disabled:opacity-60">
                    <Cena id={x.id} className="h-11 w-14" />
                    <span className="min-w-0"><span className="block text-[13px] font-medium leading-[18px] text-texto">{x.nome}</span><span className="block text-[12px] leading-4 text-texto2">{sem ? 'Divida o vídeo antes' : x.dica}</span></span>
                  </button>
                )
              })}
              <button type="button" role="menuitem" data-seta onClick={() => { setTela(null); pedirArea() }}
                className="flex items-center gap-2.5 rounded-[10px] border border-linha bg-painel2 p-1.5 text-left transition-colors hover:border-linha2 hover:bg-painel3">
                <Cena id={BORRAR.id} className="h-11 w-14" />
                <span className="min-w-0"><span className="block text-[13px] font-medium leading-[18px] text-texto">{BORRAR.nome}</span><span className="block text-[12px] leading-4 text-texto2">{BORRAR.dica}</span></span>
              </button>
            </div>
          )}
          {(tela === 'meme' || tela === 'som' || tela === 'narracao') && (
            <div className="shrink-0 space-y-2 px-3 pb-2.5">
              {tela === 'narracao' && <p className="text-[13px] leading-5 text-texto2">Toca por cima das cenas, e o som do vídeo abaixa. Grave com o gravador do celular ou do Windows, traga o arquivo para o PC e escolha aqui.</p>}
              {tela !== 'meme' && <BotoesDoCelular jeito={tela} entrou={() => setTela(null)} />}
              <DoMeuPc dedo={celular} rotulo={tela === 'narracao' ? 'Escolher a narração no meu PC' : tela === 'som' ? 'Som do meu PC' : 'Do meu PC'} trazer={doPc} />
            </div>
          )}
          {(tela === 'meme' || tela === 'som') && <ListaAcervo key={tela} qual={tela} dedo={celular} escolher={midia} />}
          {tela === 'musica' && <ListaMusicas canal={projeto.canal} dedo={celular} op={opMusica} escolher={(op) => { setTela(null); porEEscolher(ed, op) }} />}
        </Flutuante>
      )}
    </span>
  )
}
