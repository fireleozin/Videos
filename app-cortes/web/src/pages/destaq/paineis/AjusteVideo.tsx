// Ajustes do pedaço de vídeo, da música, da palavra riscada, da pausa e do pedaço cortado.
import { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, FastForward, Film, Move, Music2, RotateCcw, Scissors, SplitSquareHorizontal, Undo2, VolumeX } from 'lucide-react'
import type { JeitoPausa, ModoEnquadramento, MusicaProj, Risco, Trecho } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao, Interruptor, Modal, Segmentado, useConfirmar } from '../../../components/ui'
import { janelaFinal } from '../../../lib/destaq/edl.ts'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import type { Selecao } from '../editor'
import { duracao, mmssd } from '../nomes'
import { MUSICA_ENTROU } from './chegando'
import { ListaMusicas } from './Musicas'
import { DeslizanteOp, Linha, Secao, abrirNaPrevia, porEEscolher, semFoco, useGrupo } from './comum'
import { JEITOS } from './FalaLista'
import { Moldura, TemposMusica } from './Moldura'
import { musicaDe } from '../linha/tempo'

const volume = (db: number) => (db <= -59 ? 'sem som' : `${Math.round(10 ** (db / 20) * 100)}%`)
type SelecaoDeTempo = Extract<Selecao, { tipo: 'pausa' | 'cortado' }>

// ------------------------------------------------------------------ pedaço de vídeo
export function AjusteTrecho({ t }: { t: Trecho }) {
  const ed = useEditor()
  const { projeto, mandar, escolher, agulha, relogio } = ed
  const toast = useToast()
  const confirmar = useConfirmar()
  const grupo = useGrupo(`trecho-${t.id}`)
  const k = projeto.trechos.findIndex((x) => x.id === t.id), v = projeto.videos.find((x) => x.id === t.video)
  const dur = t.fim - t.inicio
  const db = projeto.volumes.find((x) => x.video === t.video && x.inicio <= t.inicio + 0.02 && x.fim >= t.fim - 0.02)?.ganho_db ?? 0
  const dedo = ed.largura === 'celular', partes = projeto.enquadramento[t.video]?.partes ?? [], temPartes = partes.some((x) => x.modo === 'livre')
  const naMao = partes.some((x) => x.modo === 'livre' && Math.min(x.fim, t.fim) - Math.max(x.inicio, t.inicio) > 0.05)
  const porVolume = (g: number) => mandar([{ op: 'volume.definir', video: t.video, inicio: t.inicio, fim: t.fim, ganho_db: g }], { grupo: `${grupo()}-volume` })
  const dividir = () => {
    const a = agulha()
    relogio.pausar()
    if (!a || a.trecho !== t.id || a.s - t.inicio < 0.05 || t.fim - a.s < 0.05) { toast.info('Leve a linha branca para dentro deste pedaço e tente de novo.'); return }
    mandar([{ op: 'trecho.dividir', trecho: t.id, em: Math.round(a.s * 1000) / 1000 }])
  }
  const cortar = async () => {
    if (projeto.trechos.length < 2) { toast.info('Este é o único pedaço: não dá para tirar o vídeo inteiro. Divida antes.'); return }
    if (dur > 20 && !(await confirmar({ titulo: `Tirar ${duracao(dur)} do vídeo?`, texto: 'Este pedaço sai do vídeo. Dá para desfazer.', confirmar: 'Tirar pedaço' }))) return
    mandar([{ op: 'trecho.cortar', video: t.video, inicio: t.inicio, fim: t.fim }]); escolher(null)
  }
  return (
    <Moldura icone={Film} nome={projeto.trechos.length > 1 ? `Pedaço ${k + 1} de ${projeto.trechos.length}` : 'O vídeo inteiro'} onde={{ ...t, trecho: t.id }}
      copiar={() => porEEscolher(ed, { op: 'trecho.copiar', trecho: t.id, antes_de: projeto.trechos[k + 1]?.id ?? null })}>
      <Secao>
        <p className="num truncate text-[12px] text-texto3" title={v?.nome}>{v?.nome}, de {mmssd(t.inicio)} a {mmssd(t.fim)} ({duracao(dur)})</p>
        <div className="grid grid-cols-2 gap-1.5">
          <Botao tam="sm" icone={SplitSquareHorizontal} {...semFoco} onClick={dividir}>Dividir aqui</Botao>
          <Botao tam="sm" icone={Scissors} {...semFoco} title="Este pedaço sai do vídeo" onClick={() => void cortar()}>Tirar pedaço</Botao>
          {projeto.trechos.length > 1 && <>
            <Botao tam="sm" icone={ArrowLeft} disabled={k <= 0} {...semFoco} onClick={() => mandar([{ op: 'trecho.mover', trecho: t.id, antes_de: projeto.trechos[k - 1].id }])}>Mais cedo</Botao>
            <Botao tam="sm" icone={ArrowRight} disabled={k >= projeto.trechos.length - 1} {...semFoco} onClick={() => mandar([{ op: 'trecho.mover', trecho: t.id, antes_de: projeto.trechos[k + 2]?.id ?? null }])}>Mais tarde</Botao>
          </>}
        </div>
      </Secao>
      <Secao>
        <Interruptor compacto ligado={db > -59} mudar={(l) => porVolume(l ? 0 : -60)} rotulo="Com som" />
        {db > -59 && <DeslizanteOp rotulo="Volume" valor={db} min={-24} max={12} mostrar={volume} mudar={porVolume} />}
      </Secao>
      <Secao>
        <div className="space-y-1.5">
          <Botao tam="sm" icone={Move} className={cx('w-full', dedo && '!h-11')} title="Arraste a imagem e aproxime, só neste pedaço" {...semFoco} onClick={() => abrirNaPrevia(ed, 'destaq:mover-imagem', { tipo: 'trecho', id: t.id })}>Mover a imagem</Botao>
          {naMao && <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1.5" data-na-mao>
            <p className="text-[12px] leading-[18px] text-texto2">Você moveu a imagem deste pedaço.</p>
            <Botao tam="sm" variante="fantasma" icone={RotateCcw} className={dedo ? '!h-11' : undefined} {...semFoco} onClick={() => mandar([{ op: 'enquadramento.definir', video: t.video, inicio: t.inicio, fim: t.fim, modo: 'auto' }])}>Voltar ao automático</Botao>
          </div>}
        </div>
        <Linha rotulo="Enquadramento" ajuda={`Vale para o ${v?.nome ?? 'vídeo'} inteiro${temPartes ? ', e desfaz o que você moveu à mão' : ''}. O app refaz a prévia dele.`}>
          <Segmentado tam="sm" className="w-full [&_button]:!px-1.5" valor={projeto.enquadramento[t.video]?.modo ?? 'auto'} mudar={(modo: ModoEnquadramento) => mandar([{ op: 'enquadramento.definir', video: t.video, modo }])}
            opcoes={[{ valor: 'auto', rotulo: 'Auto' }, { valor: 'rosto', rotulo: 'Rosto' }, { valor: 'duplo', rotulo: 'Duplo' }, { valor: 'cinema', rotulo: 'Cinema' }]} />
        </Linha>
      </Secao>
    </Moldura>
  )
}

// ------------------------------------------------------------------ música
export function AjusteMusica({ m }: { m: MusicaProj }) {
  const ed = useEditor()
  const { projeto, mandar, escolher, largura, edl } = ed
  const toast = useToast()
  const grupo = useGrupo(`musica-${m.id}`)
  const j = janelaFinal(edl, m)
  const [trocar, setTrocar] = useState(false)
  useEffect(() => {
    const f = () => setTrocar(false)
    window.addEventListener(MUSICA_ENTROU, f)
    return () => window.removeEventListener(MUSICA_ENTROU, f)
  }, [])
  const mudar = (campos: Partial<MusicaProj>) => mandar([{ op: 'musica.mudar', id: m.id, ...campos }], { grupo: `${grupo()}-${Object.keys(campos).join()}` })
  return (
    <Moldura icone={Music2} cor="text-tl-musica" nome={m.nome || 'Música'} onde={m} fora ligado={m.ligado} ligar={(v) => mandar([{ op: 'item.ligar', id: m.id, ligado: v }])}
      copiar={m.inteiro || !j ? undefined : () => {
        // logo depois dela: por cima, o vídeo sairia com duas músicas juntas
        const onde = j[1] < edl.total_final - 1 ? musicaDe(edl, j[1], Math.min(edl.total_final, j[1] + j[1] - j[0])) : null
        if (!onde) toast.info('Ela já vai até o fim do vídeo: não há espaço para a cópia.')
        else porEEscolher(ed, { op: 'musica.inserir', faixa: m.faixa, nome: m.nome, comeco: m.comeco, volume: m.volume, ajuste: m.ajuste, ...onde })
      }}
      apagar={() => { mandar([{ op: 'musica.apagar', id: m.id }]); escolher(null) }}>
      <Secao>
        <Linha rotulo="Volume" ajuda="Ela abaixa sozinha enquanto alguém fala."><Segmentado tam="sm" className="w-full" valor={m.volume} mudar={(x) => mudar({ volume: x })} opcoes={[{ valor: 'baixo', rotulo: 'Baixo' }, { valor: 'medio', rotulo: 'Médio' }, { valor: 'alto', rotulo: 'Alto' }]} /></Linha>
        <DeslizanteOp rotulo="Ajuste fino" valor={m.ajuste ?? 0} min={-50} max={100} passo={5} mostrar={(v) => (v ? `${v > 0 ? '+' : '−'}${Math.abs(v)}%` : 'sem ajuste')} mudar={(ajuste) => mudar({ ajuste })} />
        <DeslizanteOp rotulo="Começo da música" valor={m.comeco ?? 0} min={0} max={180} passo={0.5} mostrar={(v) => (v ? `pula ${v < 60 ? duracao(v) : mmssd(v)}` : 'do início')} mudar={(comeco) => mudar({ comeco })} />
        <Botao tam="sm" className="w-full" onClick={() => setTrocar(true)}>Trocar a música</Botao>
      </Secao>
      <Secao>
        <Interruptor compacto ligado={!!m.inteiro} mudar={(v) => { const n = v ? { inteiro: true } : { ...musicaDe(edl, 0, edl.total_final), inteiro: false }; mudar(n) }} rotulo="No vídeo todo" descricao={m.inteiro ? 'Do começo ao fim, mesmo que você corte ou ponha mais vídeos.' : undefined} />
        {!m.inteiro && <TemposMusica onde={m} mudar={mudar} />}
      </Secao>
      <Modal aberto={trocar} fechar={() => setTrocar(false)} titulo="Trocar a música" semPadding>
        <div className="flex h-[min(60dvh,440px)] flex-col pt-2"><ListaMusicas canal={projeto.canal} verbo="Usar" dedo={largura === 'celular'} op={(f) => ({ op: 'musica.mudar', id: m.id, faixa: f.id, nome: f.titulo, comeco: 0 })} escolher={(op) => { setTrocar(false); mandar([op]) }} /></div>
      </Modal>
    </Moldura>
  )
}

// ------------------------------------------------------------------ riscada, pausa e cortado
export function AjusteRisco({ r }: { r: Risco }) {
  const { mandar, escolher } = useEditor()
  return (
    <Moldura icone={VolumeX} nome="Palavra riscada" onde={r} ligado={r.ligado} ligar={(v) => mandar([{ op: 'item.ligar', id: r.id, ligado: v }])}>
      <Secao>
        <p className="text-[15px] leading-6 text-texto2 line-through decoration-erro decoration-2">{r.texto || 'sem texto'}</p>
        <p className="text-[13px] leading-5 text-texto2">Saiu do som, da imagem e da legenda ({duracao(r.fim - r.inicio)}).</p>
        <Botao className="w-full" icone={Undo2} {...semFoco} onClick={() => { mandar([{ op: 'fala.devolver', id: r.id }]); escolher(null) }}>Voltar para o vídeo</Botao>
      </Secao>
    </Moldura>
  )
}
export function AjustePausa({ s }: { s: SelecaoDeTempo }) {
  const { mandar, edl, projeto } = useEditor()
  const jeito: JeitoPausa = edl.pausas.find((p) => p.video === s.video && Math.min(p.fim, s.fim) - Math.max(p.inicio, s.inicio) > (s.fim - s.inicio) / 2)?.jeito ?? projeto.pausas.jeito
  const vel = projeto.pausas.velocidade || 3, d = s.fim - s.inicio
  return (
    <Moldura icone={FastForward} nome={`Pausa de ${duracao(d)}`} onde={s}>
      <Secao>
        <Segmentado className="w-full" valor={jeito} opcoes={JEITOS} mudar={(j) => mandar([{ op: 'pausa.mudar', video: s.video, inicio: s.inicio, fim: s.fim, jeito: j }])} />
        <p className="text-[13px] leading-5 text-texto2" role="status">{jeito === 'cortar' ? `Sai do vídeo: ${duracao(d)} a menos.` : jeito === 'acelerar' ? `Passa ${String(vel).replace('.', ',')}x mais rápido, em ${duracao(d / vel)}.` : 'Fica como foi gravada.'}</p>
        <p className="text-[12px] leading-[18px] text-texto3">Vale só para esta. A regra do vídeo todo está na aba Fala.</p>
      </Secao>
    </Moldura>
  )
}
export function AjusteCortado({ s }: { s: SelecaoDeTempo }) {
  const { mandar, escolher, projeto } = useEditor()
  return (
    <Moldura icone={Scissors} nome={`Cortado: ${duracao(s.fim - s.inicio)}`} onde={s}>
      <Secao>
        <p className="num text-[13px] leading-5 text-texto2">De {mmssd(s.inicio)} a {mmssd(s.fim)} do {projeto.videos.find((v) => v.id === s.video)?.nome ?? 'vídeo'}.</p>
        <Botao className="w-full" icone={Undo2} {...semFoco} onClick={() => { mandar([{ op: 'trecho.devolver', video: s.video, inicio: s.inicio, fim: s.fim }]); escolher(null) }}>Devolver ao vídeo</Botao>
      </Secao>
    </Moldura>
  )
}
