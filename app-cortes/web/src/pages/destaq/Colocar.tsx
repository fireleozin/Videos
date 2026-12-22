// "+ Colocar": texto, efeito, meme, som e música. Tudo entra onde a agulha está e já fica escolhido.
import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Music2, Plus, Smile, Sparkles, Type, Video, Volume2, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { OpcaoAcervo } from '../../api/tiposDestaq'
import { Botao, BotaoIcone, Interruptor } from '../../components/ui'
import { useToast } from '../../components/Toast'
import { finalParaMontado } from '../../lib/destaq/edl.ts'
import { DUR_PADRAO } from '../../lib/destaq/ops.ts'
import { pedirMaisVideos } from './AcrescentarVideos'
import { useEditor } from './editor'
import { ListaAcervo, ListaMusicas } from './paineis/Acervo'
import { naAgulha, porEEscolher, semFoco } from './paineis/comum'
import { Cena, EFEITOS, emendaPerto, opDoEfeito } from './paineis/Efeitos'
import { DoMeuPc } from './paineis/DoMeuPc'
import { Flutuante } from './paineis/Flutuante'
import { musicaDe } from './linha/tempo'
import { mmssCurto } from './nomes'

type Tela = 'menu' | 'efeito' | 'meme' | 'som' | 'musica'
const OPCOES: { id: Tela | 'texto' | 'video'; nome: string; dica: string; icone: LucideIcon; cor: string }[] = [
  { id: 'texto', nome: 'Texto', dica: 'Escreva na tela', icone: Type, cor: 'text-tl-texto' },
  { id: 'efeito', nome: 'Efeito', dica: 'Zoom, tremor, câmera lenta', icone: Sparkles, cor: 'text-tl-efeito' },
  { id: 'meme', nome: 'Meme', dica: 'Risada, susto, figuras', icone: Smile, cor: 'text-tl-meme' },
  { id: 'som', nome: 'Som', dica: 'Moeda, sino ou a sua narração', icone: Volume2, cor: 'text-tl-meme' },
  { id: 'musica', nome: 'Música', dica: 'Da sua biblioteca', icone: Music2, cor: 'text-tl-musica' },
  { id: 'video', nome: 'Mais vídeos', dica: 'Entram no fim do projeto', icone: Video, cor: 'text-texto2' },
]
const TITULO: Record<Exclude<Tela, 'menu'>, string> = { efeito: 'Efeito', meme: 'Meme', som: 'Som', musica: 'Música' }

export function Colocar() {
  const ed = useEditor()
  const { largura, edl, relogio, projeto } = ed
  const toast = useToast()
  const [tela, setTela] = useState<Tela | null>(null)
  const [narracao, setNarracao] = useState(false)
  const ref = useRef<HTMLSpanElement>(null)
  const celular = largura === 'celular'
  // o chat abre direto na lista certa ("bota uma música" → Escolher)
  useEffect(() => {
    const abrir = (e: Event) => { relogio.pausar(); setTela((e as CustomEvent<Tela>).detail) }
    window.addEventListener('destaq:colocar', abrir)
    return () => window.removeEventListener('destaq:colocar', abrir)
  }, [relogio])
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
    if (tela !== 'som' || !narracao) { midia(x, false); return }
    if (x.midia !== 'som') { toast.erro('A narração precisa ser um arquivo de som. Desligue "É a minha narração" para pôr uma imagem ou um vídeo.'); return }
    por((a) => {
      // presa ao tempo do vídeo, e não a uma cena; o som do vídeo abaixa enquanto ela toca
      const dur = Math.max(0.2, x.dur ?? 2), linha = Math.max(0, Math.min(finalParaMontado(edl, relogio.t), edl.total_montado - 1))
      porEEscolher(ed, { op: 'midia.inserir', ...a, fim: a.inicio + dur, origem: x.origem, ref: x.ref, nome: x.nome, midia: 'som', papel: 'narracao', linha: Math.round(linha * 1000) / 1000, dur, abaixar_original_db: -14 })
      setNarracao(false)
    })
  }
  const emenda = tela === 'efeito' ? emendaPerto(edl, relogio.t) : null
  return (
    <span ref={ref} className="inline-flex shrink-0">
      <Botao tam="sm" icone={Plus} className={celular ? 'h-11' : undefined} disabled={edl.total_final <= 0} aria-haspopup="dialog" aria-expanded={!!tela} {...semFoco} onClick={() => { if (tela) fechar(); else { relogio.pausar(); setTela('menu') } }}>Colocar</Botao>
      {tela && (
        <Flutuante ancora={ref} fechar={fechar} rotulo="Colocar no vídeo" folha={celular} largura={tela === 'menu' ? 290 : tela === 'efeito' ? 430 : 380} chave={tela}
          aoEsc={() => { if (tela === 'menu') return false; setTela('menu'); return true }}>
          <div className="flex shrink-0 items-center gap-2 px-3 pb-2 pt-2.5">
            {tela !== 'menu' && <BotaoIcone icone={ChevronLeft} rotulo="Voltar" className="dc-quadrado border border-linha/70" onClick={() => setTela('menu')} />}
            <h3 className="flex-1 text-[14px] font-semibold tracking-normal text-texto">{tela === 'menu' ? `Colocar em ${mmssCurto(relogio.t)}` : TITULO[tela]}</h3>
            <BotaoIcone icone={X} rotulo="Fechar" className="dc-quadrado border border-linha/70" onClick={fechar} />
          </div>
          {tela === 'menu' && (
            <div role="menu" aria-label="O que colocar" className="flex flex-col gap-1 overflow-y-auto px-2 pb-2 pt-1">
              {OPCOES.map((o) => (
                <Botao key={o.id} role="menuitem" data-seta data-foco={o.id === 'texto' ? '' : undefined} variante="fantasma" className="h-12 w-full !justify-start gap-3 !border-transparent !px-2.5 text-left hover:!border-linha2"
                  onClick={() => { if (o.id === 'texto') texto(); else if (o.id === 'video') { setTela(null); pedirMaisVideos() } else setTela(o.id) }}>
                  <o.icone className={`h-[18px] w-[18px] shrink-0 ${o.cor}`} aria-hidden />
                  <span className="min-w-0 flex-1"><span className="block text-[14px] leading-5 text-texto">{o.nome}</span><span className="block truncate text-[12px] font-normal leading-4 text-texto2">{o.dica}</span></span>
                  {o.id !== 'texto' && o.id !== 'video' && <ChevronRight className="h-4 w-4 shrink-0 text-texto3" aria-hidden />}
                </Botao>
              ))}
            </div>
          )}
          {tela === 'efeito' && (
            <div role="menu" aria-label="Efeitos" data-colunas="2" className="grid min-h-0 grid-cols-2 gap-1.5 overflow-y-auto px-3 pb-3 pt-1">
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
            </div>
          )}
          {(tela === 'meme' || tela === 'som') && (
            <div className="shrink-0 space-y-2 px-3 pb-2.5">
              {tela === 'som' && <Interruptor compacto ligado={narracao} mudar={setNarracao} rotulo="É a minha narração" descricao={narracao ? 'Toca por cima das cenas, e o som do vídeo abaixa.' : undefined} />}
              <DoMeuPc dedo={celular} rotulo={tela === 'som' ? (narracao ? 'Escolher a narração no meu PC' : 'Som do meu PC') : 'Do meu PC'} trazer={doPc} />
            </div>
          )}
          {(tela === 'meme' || (tela === 'som' && !narracao)) && <ListaAcervo key={tela} qual={tela} dedo={celular} escolher={midia} />}
          {tela === 'musica' && <ListaMusicas canal={projeto.canal} dedo={celular} escolher={(f) => por((a) => {
            // toca até o fim do vídeo pronto; posta no começo, vale para o vídeo todo (e continua valendo se ele crescer)
            const onde = relogio.t < 0.5 ? { inteiro: true } : musicaDe(edl, Math.min(relogio.t, edl.total_final - 1), edl.total_final) ?? a
            porEEscolher(ed, { op: 'musica.inserir', faixa: f.id, nome: f.titulo, ...onde, comeco: 0, volume: 'medio', ajuste: 0 })
          })} />}
        </Flutuante>
      )}
    </span>
  )
}
