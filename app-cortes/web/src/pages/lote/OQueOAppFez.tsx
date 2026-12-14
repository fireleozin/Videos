import { Fragment, useState } from 'react'
import { Clock, Wand2 } from 'lucide-react'
import type { Corte, ItemOcultar } from '../../api/types'
import { AntesDepois } from '../../components/AntesDepois'
import { Explicacao } from '../../components/Explicacao'
import { ItemDesfazer } from '../../components/ItemDesfazer'
import { Aviso, Botao, Interruptor, useConfirmar } from '../../components/ui'
import { cx, mmss, plural } from '../../lib/formato'
import {
  aberturaLigada, comentarioLigado, devolverPoda, devolverTodas, foto, liberar, memeLigado, motivoOculto, ocultosVisiveis, resumoAutomacao, restaurar,
} from './automacao'
import type { PadroesAuto } from './automacao'

const MAX_NA_LINHA = 3

/** Linha curta no cartão: "Tirou 2 repetições · 1 bipe · Meme “Fahh” +2" com "Ver e desfazer". Some sem nada. */
export function ResumoAutomacao({ c, padroes, aberto, abrir }: { c: Corte; padroes: PadroesAuto; aberto: boolean; abrir: () => void }) {
  const itens = resumoAutomacao(c, padroes)
  if (!itens.length) return null
  const resto = itens.length - MAX_NA_LINHA
  return (
    <div className="mt-1.5 flex min-w-0 items-center gap-1.5 text-[13px] leading-5 text-texto2" title={itens.join(' · ')}>
      <Wand2 className="h-[13px] w-[13px] shrink-0 text-primario-claro" aria-hidden />
      <span className="min-w-0 truncate"><span className="sr-only">O app fez: </span>{itens.slice(0, MAX_NA_LINHA).join(' · ')}</span>
      {resto > 0 && <span className="num shrink-0 text-texto3">+{resto}</span>}
      <Botao tam="sm" variante="fantasma" className="-my-1 shrink-0 text-texto" aria-expanded={aberto} aria-controls={`fez-${c.id}`}
        onClick={(e) => { e.stopPropagation(); abrir() }}>Ver e desfazer</Botao>
    </div>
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
  const total = Math.max(c.duracao_estimada || c.duracao, ab.t_no_corte + 3)
  const antesFrase = Math.max(ab.t_no_corte, 1)
  const depoisFrase = Math.max(total - ab.t_no_corte - (ab.fim - ab.inicio), 1)
  const dur = Math.max(ab.fim - ab.inicio, 1)
  return (
    <AntesDepois className="mt-2"
      antes={[{ rotulo: 'começo da história', peso: antesFrase }, { rotulo: 'frase forte', peso: dur * 1.6, destaque: true }, { rotulo: 'resto', peso: depoisFrase }]}
      depois={[{ rotulo: 'frase forte', peso: dur * 1.6, destaque: true }, { rotulo: 'começo da história', peso: antesFrase }, { rotulo: 'frase forte', peso: dur * 1.6 }, { rotulo: 'resto', peso: depoisFrase }]}
      resumo={`Os ${dur.toFixed(0)} s de “${ab.texto}” (que aparecem aos ${mmss(ab.t_no_corte)}) também abrem o vídeo, para prender quem passa o dedo. A história continua igual depois.`} />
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
export function PainelOQueFez({ c, padroes, mudar, aoOuvir, avisarDesfazer, aoCorrigir }: {
  c: Corte
  padroes: PadroesAuto
  mudar: (fn: (c: Corte) => void) => void
  aoOuvir: (video: string, inicio: number, fim: number) => void
  /** mostra o aviso de 6 s com "Desfazer" */
  avisarDesfazer: (texto: string, desfazer: () => void) => void
  /** "Corrigir…": troca nas legendas do canal */
  aoCorrigir?: (errada: string, certa: string) => Promise<boolean>
}) {
  const confirmar = useConfirmar()
  const [corrigindo, setCorrigindo] = useState<string | null>(null)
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

  async function tirarBipe(x: ItemOcultar) {
    const m = motivoOculto(x.motivo)
    const ok = await confirmar({
      titulo: `Deixar ${m.artigo} aparecer?`,
      texto: <>Sem o bipe, quem assistir vai <b className="text-texto">ouvir e ler</b> “{x.texto}”. Só faça isso se não for um dado de verdade (numa cena encenada, por exemplo).</>,
      confirmar: 'Deixar aparecer', perigo: true,
    })
    if (ok) fazer(`Bipe tirado: “${x.texto}” vai aparecer no vídeo.`, (y) => liberar(y, x))
  }

  return (
    <div id={`fez-${c.id}`} className="mt-3 animate-entra space-y-3 rounded-xl border border-linha bg-painel2/30 p-3.5">
      <Grupo titulo="Enfeites deste corte">
        <div className="divide-y divide-linha">
          <Interruptor compacto ligado={memeLigado(c, padroes)} mudar={(v) => fazer(v ? 'Meme automático ligado.' : 'Meme automático desligado.', (x) => { x.memes_auto = v })}
            rotulo="Meme automático"
            descricao={c.efeitos_usados?.meme ? `No último vídeo entrou “${c.efeitos_usados.meme[1]}” aos ${mmss(c.efeitos_usados.meme[0])}.` : 'Um meme da sua biblioteca numa pausa, no máximo um por corte.'} />
          <Interruptor compacto ligado={comentarioLigado(c, padroes)} mudar={(v) => fazer(v ? 'Comentário na tela ligado.' : 'Comentário na tela desligado.', (x) => { x.comentarios_auto = v })}
            rotulo="Comentário na tela"
            descricao={c.efeitos_usados?.comentario_auto ? `No último vídeo: “${c.efeitos_usados.comentario_auto}”.` : 'Uma frase curta de narrador reagindo ao momento (sem IA).'} />
          {c.abrir_com && (
            <div className="py-1">
              <Interruptor compacto ligado={aberturaLigada(c)} rotulo="Abertura forte"
                mudar={(v) => fazer(v ? 'Abertura forte ligada.' : 'Abertura forte desligada.', (x) => { x.abrir_com_ligado = v; x.cold_open = v })}
                descricao={<>Começa o vídeo com “{c.abrir_com.texto}” ({mmss(c.abrir_com.fim - c.abrir_com.inicio)}), a frase mais forte do corte.</>} />
              <div className="flex items-center gap-1">
                <Botao tam="sm" variante="fantasma" className="-ml-2.5" onClick={() => aoOuvir(c.abrir_com!.video, c.abrir_com!.inicio, c.abrir_com!.fim)}>Ouvir a frase</Botao>
                <Explicacao pergunta="Como fica?"><EsquemaAbertura c={c} /></Explicacao>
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
              {c.aviso_selos && <Aviso tipo="alerta" className="mt-1.5 py-2">{c.aviso_selos}</Aviso>}
            </div>
          )}
        </div>
      </Grupo>

      {podas.length > 0 && (
        <Grupo titulo={`Partes tiradas (${plural(podas.length, 'repetição', 'repetições')})`}
          acao={podas.length > 1 && <Botao tam="sm" variante="fantasma" onClick={() => fazer(`${podas.length} partes devolvidas ao corte.`, devolverTodas)}>Devolver todas</Botao>}>
          <p className="mb-1 text-[12px] leading-[18px] text-texto3">Quando ele repete a frase ou enrola (“é…”), o app tira e emenda. Ouça e devolva se fizer falta.</p>
          <ul className="divide-y divide-linha">
            {podas.map((p, i) => (
              <ItemDesfazer key={`${p.video}-${p.inicio}`} tempo={p.inicio} texto={p.texto} detalhe={p.motivo === 'retake' ? 'repetição' : 'enrolação'}
                aoOuvir={() => aoOuvir(p.video, p.inicio, p.fim)}
                acao={{ rotulo: 'Devolver', titulo: 'Põe esta parte de volta no corte', fazer: () => fazer(`Parte devolvida: “${p.texto}”.`, (x) => { devolverPoda(x, i) }) }} />
            ))}
          </ul>
        </Grupo>
      )}

      {oc.length > 0 && (
        <Grupo titulo="Escondido por privacidade">
          {bipes.length > 0 && (
            <>
              <p className="mb-1 text-[12px] leading-[18px] text-texto3">Com bipe no som e ••• na legenda.</p>
              <ul className="divide-y divide-linha">
                {bipes.map((x) => (
                  <ItemDesfazer key={chaveDe(x)} tempo={x.inicio} texto={x.texto} detalhe={motivoOculto(x.motivo).nome}
                    aoOuvir={() => aoOuvir(x.video, x.inicio, x.fim)}
                    acao={{ rotulo: 'Tirar bipe', perigo: true, fazer: () => tirarBipe(x) }} />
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
        </Grupo>
      )}
    </div>
  )
}
