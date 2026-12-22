import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, Clock, Film, Play, Wand2 } from 'lucide-react'
import type { Corte, ItemOcultar } from '../../api/types'
import { AntesDepois } from '../../components/AntesDepois'
import { Explicacao } from '../../components/Explicacao'
import { ItemDesfazer } from '../../components/ItemDesfazer'
import { Aviso, Botao, Interruptor, Modal } from '../../components/ui'
import { cx, mmss } from '../../lib/formato'
import {
  aberturaLigada, comentarioLigado, devolverPoda, devolverTodas, esconderDeNovo, foto, liberar, memeLigado, motivoOculto, ocultosVisiveis, resumoAutomacao,
  motivoPoda, restaurar, tirarDeNovo,
} from './automacao'
import type { PadroesAuto } from './automacao'
import { PreviaMeme } from './Revisao141'
import { contarEfeitos } from './editor/tempoCorte'

/** Aviso dos selos em palavras simples (o motor explica o motivo técnico). */
export const TEXTO_SELOS_DESLIGADOS = 'O app não teve certeza do horário da gravação, então não pôs o horário no vídeo.'

/** O único caminho para "O que o app fez": uma linha que abre o painel, com tudo o que foi feito (sem cortar frases). */
export function ResumoAutomacao({ c, padroes, aberto, abrir }: { c: Corte; padroes: PadroesAuto; aberto: boolean; abrir: () => void }) {
  const itens = resumoAutomacao(c, padroes)
  return (
    <button type="button" aria-expanded={aberto} aria-controls={`fez-${c.id}`} onClick={(e) => { e.stopPropagation(); abrir() }}
      className={cx('-mx-1.5 mt-1 flex w-[calc(100%+12px)] items-start gap-1.5 rounded-lg px-1.5 py-1 text-left text-[13px] leading-5 hover:bg-painel2',
        aberto ? 'text-texto' : 'text-texto2')}>
      <Wand2 className="mt-[3px] h-[13px] w-[13px] shrink-0 text-primario-claro" aria-hidden />
      <span className="min-w-0 flex-1">
        <span className="font-medium text-texto">O que o app fez</span>
        {itens.length
          ? <>: {itens.map((t, i) => <Fragment key={t}><span className="whitespace-nowrap">{t}</span>{i < itens.length - 1 ? ' · ' : ''}</Fragment>)}</>
          : <span className="text-texto3">: nada tirado nem escondido; enfeites desligados</span>}
      </span>
      <span className="flex shrink-0 items-center gap-0.5 text-[12px] font-medium text-texto2">{aberto ? 'Fechar' : 'Ver e mudar'}
        <ChevronDown className={cx('h-3.5 w-3.5 transition-transform', aberto && 'rotate-180')} aria-hidden /></span>
    </button>
  )
}

function Grupo({ titulo, acao, children }: { titulo: string; acao?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="border-t border-linha pt-3 first:border-t-0 first:pt-0">
      <div className="mb-1 flex min-h-8 items-center justify-between gap-3">
        <h4 className="text-[13px] font-semibold text-texto">{titulo}</h4>
        {acao}
      </div>
      {children}
    </section>
  )
}

/** Desenho da abertura forte: a frase forte (que aparece aos Xs) vai para o começo do vídeo. */
function EsquemaAbertura({ c }: { c: Corte }) {
  const ab = c.abrir_com!
  const dur = Math.max(1, Math.round(ab.fim - ab.inicio))
  // desenho fora de escala de propósito: a frase forte precisa aparecer (ela tem 2-3 s num corte de 1 min)
  return (
    <AntesDepois className="mt-2"
      antes={[{ rotulo: 'começo da história', peso: 3 }, { rotulo: 'frase forte', peso: 2, destaque: true }, { rotulo: 'fim', peso: 1.5 }]}
      depois={[{ rotulo: 'frase forte', peso: 2, destaque: true }, { rotulo: 'começo da história', peso: 3 }, { rotulo: 'frase forte', peso: 2 }, { rotulo: 'fim', peso: 1.5 }]}
      resumo={`Os ${dur} s de “${ab.texto}” (que aparecem aos ${mmss(ab.t_no_corte)}) também abrem o vídeo, para prender quem passa o dedo. Depois, a história segue igual.`} />
  )
}

/** Correção de uma palavra que o app não entendeu: vira troca nas legendas do canal ("errada = certa"). */
function Corrigir({ x, salvar, cancelar }: { x: ItemOcultar; salvar: (certa: string) => void; cancelar: () => void }) {
  const [v, setV] = useState(x.texto.replace(/[.,!?…]+$/, ''))
  const ok = !!v.trim()
  return (
    <div className="mb-2 ml-[56px] flex flex-wrap items-center gap-2 rounded-lg border border-linha bg-painel2/60 p-2">
      <label className="text-[12px] text-texto2" htmlFor={`corr-${x.video}-${x.inicio}`}>Como se escreve?</label>
      <input id={`corr-${x.video}-${x.inicio}`} autoFocus className="campo h-8 w-[200px] py-1 text-[13px]" value={v} onChange={(e) => setV(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && ok) salvar(v.trim()); if (e.key === 'Escape') cancelar() }} />
      <Botao tam="sm" variante="primario" disabled={!ok} onClick={() => salvar(v.trim())}>Salvar</Botao>
      <Botao tam="sm" variante="fantasma" onClick={cancelar}>Cancelar</Botao>
      <span className="w-full text-[12px] leading-[18px] text-texto3">Vale para as legendas de todos os cortes deste canal daqui para a frente.</span>
    </div>
  )
}

/** Painel "O que o app fez": enfeites (liga/desliga), partes tiradas e o que foi escondido. Tudo com desfazer. */
export function PainelOQueFez({ c, padroes, mudar, aoOuvir, avisarDesfazer, aoCorrigir, aoLiberarNome, aoDesfazerNome, semMemesAprovados, aoAbrirEditor }: {
  c: Corte
  padroes: PadroesAuto
  mudar: (fn: (c: Corte) => void) => void
  aoOuvir: (video: string, inicio: number, fim: number) => void
  /** mostra o aviso de 6 s com "Desfazer" */
  avisarDesfazer: (texto: string, desfazer: () => void) => void
  /** "Corrigir…": troca nas legendas do canal */
  aoCorrigir?: (errada: string, certa: string) => Promise<boolean>
  /** "Liberar sempre este nome neste canal" (o app para de bipar este nome nos próximos lotes do canal) */
  aoLiberarNome?: (nome: string) => Promise<boolean>
  /** "Desfazer" do liberar sempre: volta a bipar o nome no canal */
  aoDesfazerNome?: (nome: string) => void
  /** meme automático ligado, mas nenhum meme aprovado e baixado neste PC */
  semMemesAprovados?: boolean
  /** abre o editor do corte na parte de efeitos (o único lugar dos efeitos) */
  aoAbrirEditor?: () => void
}) {
  const [corrigindo, setCorrigindo] = useState<string | null>(null)
  const [bipe, setBipe] = useState<ItemOcultar | null>(null)
  const [liberando, setLiberando] = useState(false)
  const devolvidas = c.podas_devolvidas ?? []
  const liberados = c.ocultar_liberado ?? []
  const podas = c.podas ?? []
  const oc = ocultosVisiveis(c)
  const bipes = oc.filter((x) => x.acao === 'bipar')
  const palavras = oc.filter((x) => x.acao !== 'bipar')
  const chaveDe = (x: ItemOcultar) => `${x.video}-${x.inicio}-${x.acao}`

  /** Aplica uma mudança e oferece o "Desfazer" (volta os campos de automação como estavam). */
  function fazer(texto: string, fn: (x: Corte) => void) {
    const antes = foto(c)
    mudar(fn)
    avisarDesfazer(texto, () => mudar((x) => restaurar(x, antes)))
  }

  function tirarBipe(x: ItemOcultar) {
    fazer(`Bipe tirado: “${x.texto}” vai aparecer no vídeo.`, (y) => liberar(y, x))
    setBipe(null)
  }
  async function liberarSempre(x: ItemOcultar) {
    if (!aoLiberarNome) return
    setLiberando(true)
    try {
      if (await aoLiberarNome(x.texto)) {
        const antes = foto(c)
        mudar((y) => liberar(y, x))
        setBipe(null)
        avisarDesfazer(`“${x.texto}” não leva mais bipe neste canal.`, () => { mudar((y) => restaurar(y, antes)); aoDesfazerNome?.(x.texto) })
      }
    } finally {
      setLiberando(false)
    }
  }

  return (
    <div id={`fez-${c.id}`} className="mt-3 animate-entra space-y-3 rounded-xl border border-linha bg-painel2/30 p-3.5">
      <Grupo titulo="Enfeites deste corte" acao={aoAbrirEditor && (
        <Botao tam="sm" variante="fantasma" icone={Film} className="text-primario-claro hover:text-primario-claro" onClick={aoAbrirEditor}
          title="Efeitos prontos e efeitos na linha do tempo ficam no editor">
          {(() => { const n = contarEfeitos(c); return n ? `${n} ${n === 1 ? 'efeito' : 'efeitos'} · abrir no editor` : 'Efeitos no editor' })()}
        </Botao>
      )}>
        <div className="divide-y divide-linha">
          <Interruptor compacto ligado={memeLigado(c, padroes)} mudar={(v) => fazer(v ? 'Meme automático ligado.' : 'Meme automático desligado.', (x) => { x.memes_auto = v })}
            rotulo="Meme automático"
            descricao={c.efeitos_usados?.meme ? `No último vídeo entrou “${c.efeitos_usados.meme[1]}” aos ${mmss(c.efeitos_usados.meme[0])}.` : 'Um meme da sua biblioteca numa pausa, no máximo um por corte.'} />
          {memeLigado(c, padroes) && <PreviaMeme c={c} />}
          {memeLigado(c, padroes) && semMemesAprovados && (
            <p className="-mt-0.5 pb-2 text-[12px] leading-[18px] text-atencao">
              Nenhum meme aprovado neste PC: sem eles, o meme não entra. <Link to="/memes" className="font-medium underline-offset-2 hover:underline">Abrir Memes</Link>
            </p>
          )}
          <Interruptor compacto ligado={comentarioLigado(c, padroes)} mudar={(v) => fazer(v ? 'Comentário automático ligado.' : 'Comentário automático desligado.', (x) => { x.comentarios_auto = v })}
            rotulo="Comentário automático (sem IA)"
            descricao={c.efeitos_usados?.comentario_auto ? `No último vídeo: “${c.efeitos_usados.comentario_auto}”.` : 'Uma frase pronta de narrador. Não entra se o Claude já escreveu comentários para este corte.'} />
          {c.abrir_com && (
            <div className="py-1">
              <Interruptor compacto ligado={aberturaLigada(c)} rotulo="Abertura forte"
                mudar={(v) => fazer(v ? 'Abertura forte ligada.' : 'Abertura forte desligada.', (x) => { x.abrir_com_ligado = v; x.cold_open = v })}
                descricao={<>Começa o vídeo com “{c.abrir_com.texto}” ({Math.max(1, Math.round(c.abrir_com.fim - c.abrir_com.inicio))} s), a frase mais forte do corte, que aparece aos {mmss(c.abrir_com.t_no_corte)}.</>} />
              <div className="flex flex-wrap items-center gap-x-1">
                <Botao tam="sm" variante="fantasma" icone={Play} className="-ml-2.5" onClick={() => aoOuvir(c.abrir_com!.video, c.abrir_com!.inicio, c.abrir_com!.fim)}>Ouvir a frase</Botao>
                <Explicacao pergunta="Como fica?" className="contents"><EsquemaAbertura c={c} /></Explicacao>
              </div>
            </div>
          )}
          {!!c.selos?.length && (
            <div className="py-1">
              <Interruptor compacto ligado={!!c.selos_ligado} rotulo="Selos de horário"
                mudar={(v) => fazer(v ? 'Selos de horário ligados.' : 'Selos de horário desligados.', (x) => { x.selos_ligado = v })}
                descricao="Um selo pequeno com a hora no começo de cada parte do dia." />
              <div className="mb-1 flex flex-wrap gap-1.5">
                {c.selos.map((s) => (
                  <span key={`${s.trecho}-${s.texto}`} className={cx('num inline-flex h-7 items-center gap-1 rounded-full border px-2.5 text-[12px] font-semibold',
                    c.selos_ligado ? 'border-linha2 bg-painel3 text-texto' : 'border-dashed border-linha2 text-texto3')}>
                    <Clock className="h-3 w-3" aria-hidden />{s.texto}
                  </span>
                ))}
              </div>
              {c.aviso_selos && !c.selos_ligado && (
                <Aviso tipo="alerta" className="mt-1.5 py-2">
                  {TEXTO_SELOS_DESLIGADOS} Se a hora dos selos estiver certa, pode ligar.
                </Aviso>
              )}
            </div>
          )}
        </div>
      </Grupo>

      {(podas.length > 0 || devolvidas.length > 0) && (
        <Grupo titulo="Partes tiradas (repetições)"
          acao={podas.length > 1 && <Botao tam="sm" variante="fantasma" onClick={() => fazer(`${podas.length} partes devolvidas ao corte.`, devolverTodas)}>Devolver todas</Botao>}>
          <p className="mb-1 text-[12px] leading-[18px] text-texto3">Quando alguém repete a frase, gagueja, enrola (“é…”) ou promete algo que não aparece no vídeo, o app tira e emenda. Ouça e devolva se fizer falta.</p>
          <ul className="divide-y divide-linha">
            {podas.map((p, i) => (
              <ItemDesfazer key={`${p.video}-${p.inicio}`} tempo={p.inicio} texto={p.texto} detalhe={motivoPoda(p.motivo)}
                aoOuvir={() => aoOuvir(p.video, p.inicio, p.fim)}
                acao={{ rotulo: 'Devolver', titulo: 'Põe esta parte de volta no corte', fazer: () => fazer(`Parte devolvida: “${p.texto}”.`, (x) => { devolverPoda(x, i) }) }} />
            ))}
            {/* o que já foi devolvido continua na lista, para dar para tirar de novo */}
            {devolvidas.map((p, i) => (
              <ItemDesfazer key={`dev-${p.video}-${p.inicio}`} tempo={p.inicio} texto={p.texto} detalhe="devolvida" apagado
                aoOuvir={() => aoOuvir(p.video, p.inicio, p.fim)}
                acao={{ rotulo: 'Tirar de novo', titulo: 'Tira esta parte do corte outra vez', fazer: () => fazer(`Parte tirada de novo: “${p.texto}”.`, (x) => { tirarDeNovo(x, i) }) }} />
            ))}
          </ul>
        </Grupo>
      )}

      {(oc.length > 0 || liberados.length > 0) && (
        <Grupo titulo="Escondido por privacidade">
          {bipes.length > 0 && (
            <>
              <p className="mb-1 text-[12px] leading-[18px] text-texto3">Com bipe no som e ••• na legenda.</p>
              <ul className="divide-y divide-linha">
                {bipes.map((x) => (
                  <ItemDesfazer key={chaveDe(x)} tempo={x.inicio} texto={x.texto} detalhe={motivoOculto(x.motivo).nome}
                    aoOuvir={() => aoOuvir(x.video, x.inicio, x.fim)}
                    acao={{ rotulo: 'Tirar bipe', perigo: true, fazer: () => setBipe(x) }} />
                ))}
              </ul>
            </>
          )}
          {palavras.length > 0 && (
            <>
              <p className={cx('mb-1 text-[12px] leading-[18px] text-texto3', bipes.length > 0 && 'mt-2')}>Fora da legenda (o som continua igual).</p>
              <ul className="divide-y divide-linha">
                {palavras.map((x) => (
                  <Fragment key={chaveDe(x)}>
                    <ItemDesfazer tempo={x.inicio} texto={x.texto} detalhe={motivoOculto(x.motivo).nome}
                      aoOuvir={() => aoOuvir(x.video, x.inicio, x.fim)}
                      extra={x.acao === 'mascarar' && aoCorrigir
                        ? <Botao tam="sm" variante="fantasma" onClick={() => setCorrigindo(corrigindo === chaveDe(x) ? null : chaveDe(x))}>Corrigir…</Botao> : undefined}
                      acao={{ rotulo: 'Mostrar', titulo: 'A palavra volta para a legenda como o app ouviu', fazer: () => fazer(`“${x.texto}” volta para a legenda.`, (y) => liberar(y, x)) }} />
                    {corrigindo === chaveDe(x) && aoCorrigir && (
                      <li className="border-t-0"><Corrigir x={x} cancelar={() => setCorrigindo(null)}
                        salvar={async (certa) => {
                          if (await aoCorrigir(x.texto.replace(/[.,!?…]+$/, ''), certa)) {
                            setCorrigindo(null)
                            fazer(`Corrigido: “${certa}” na legenda.`, (y) => liberar(y, x))
                          }
                        }} /></li>
                    )}
                  </Fragment>
                ))}
              </ul>
            </>
          )}
          {liberados.length > 0 && (
            <>
              <p className={cx('mb-1 text-[12px] leading-[18px] text-texto3', oc.length > 0 && 'mt-2')}>Liberado por você (aparece no vídeo).</p>
              <ul className="divide-y divide-linha">
                {liberados.map((x, i) => (
                  <ItemDesfazer key={`lib-${x.video}-${x.inicio}-${x.acao}`} tempo={x.inicio} texto={x.texto ?? ''} apagado
                    detalhe={x.acao === 'bipar' ? 'sem bipe' : 'na legenda'}
                    acao={{ rotulo: 'Esconder de novo', fazer: () => fazer(`“${x.texto ?? ''}” fica escondido de novo.`, (y) => esconderDeNovo(y, i)) }} />
                ))}
              </ul>
            </>
          )}
        </Grupo>
      )}

      {/* "Tirar bipe": confirmação com a opção de liberar o nome para sempre neste canal */}
      <Modal aberto={!!bipe} fechar={() => setBipe(null)} largura="max-w-lg">
        {bipe && (
          <div>
            <h3 className="text-[16px] font-semibold">Deixar {motivoOculto(bipe.motivo).artigo} aparecer?</h3>
            <p className="mt-2 text-[14px] leading-6 text-texto2">
              Sem o bipe, quem assistir vai <b className="text-texto">ouvir e ler</b> “{bipe.texto}”. Só faça isso se não for um dado de verdade
              (numa cena encenada, por exemplo).
            </p>
            {bipe.motivo === 'nome' && aoLiberarNome && (
              <p className="mt-2 text-[13px] leading-5 text-texto3">
                É o nome de alguém que sempre aparece (um amigo que grava com você)? “Liberar sempre no canal” faz o app parar de bipar esse nome nos próximos lotes. Dá para voltar atrás em Configurações › Canal.
              </p>
            )}
            <div className="mt-6 flex flex-wrap justify-end gap-2">
              <Botao variante="fantasma" autoFocus onClick={() => setBipe(null)}>Cancelar</Botao>
              {bipe.motivo === 'nome' && aoLiberarNome && (
                <Botao variante="fantasma" carregando={liberando} onClick={() => liberarSempre(bipe)}>Liberar sempre no canal</Botao>
              )}
              <Botao variante="primario" onClick={() => tirarBipe(bipe)}>Só neste corte</Botao>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
