// 1.6.2 (G1): Configurações › Sistema. "Testar minha placa de vídeo" (processador × placa num vídeo de teste que o
// app cria na hora), "Usar a placa de vídeo" (desligado até testar), "Copiar relatório"; "Abrir o Destaq quando o
// Windows ligar"; "Copiar diagnóstico".
import { useEffect, useState } from 'react'
import { ClipboardCopy, Cpu, Download, Gauge, Power, Trash2 } from 'lucide-react'
import { apiPC, type EstadoPlaca } from '../api/pc'
import { apiDia } from '../api/diaADia'
import { copiar } from '../lib/formato'
import { useToast } from './Toast'
import { Aviso, Barra, Botao, ErroCarregar, Esqueleto, Interruptor, Modal, useConfirmar } from './ui'
import { apiEditor } from '../api/editorApi'
import { recursosDo, useApp, useCanais } from '../lib/contexto'
import { useDados } from '../lib/hooks'

const SEGUNDOS_TESTE = 240     // 1.6.3: exportação de 60 s pela placa e pelo processador

export function PlacaVideo() {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [e, setE] = useState<EstadoPlaca | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [agora, setAgora] = useState(Date.now())
  const carregar = () => { setErro(null); return apiPC.placa().then(setE).catch((x) => setErro(x instanceof Error ? x.message : String(x))) }
  useEffect(() => { void carregar() }, [])
  // 1.7.4: o componente só acelera o detector de placas à parte (oferecido no canal de motorista). Sem canal assim e sem
  // o detector baixado, aqui é só o teste da exportação
  const canais = useCanais()
  const detector = useDados(() => apiEditor.placasIA().catch(() => undefined), [])
  const comPlacas = !!canais.dados?.canais.some((c) => recursosDo(c).motorista) || !!detector.dados?.instalado || !!e?.componente
  const rodando = !!(e?.testando || e?.instalando)
  useEffect(() => {
    if (!rodando) return
    const t = setInterval(() => {
      setAgora(Date.now())
      apiPC.placa().then((d) => {
        setE((antes) => {
          if (antes?.testando && !d.testando) {
            if (d.erro_teste) toast.info(d.erro_teste)
            else toast.ok('Teste da placa de vídeo terminado.')
          }
          if (antes?.instalando && !d.instalando) {
            if (d.componente) toast.ok('Componente da placa de vídeo instalado. Agora clique em Testar.')
            else if (d.erro_instalar) toast.info(d.erro_instalar)
          }
          return d
        })
      }).catch(() => {})
    }, 1500)
    return () => clearInterval(t)
  }, [rodando, toast])

  if (!e) {
    if (erro) return <ErroCarregar compacto titulo="Não consegui ler a placa de vídeo" erro={erro} tentar={() => void carregar()} />
    return <div className="space-y-2"><Esqueleto className="h-5 w-3/4" /><Esqueleto className="h-9 w-56" /><Esqueleto className="h-12 w-full" /></div>
  }
  async function testar() {
    try { setE(await apiPC.testar()) } catch (x) { toast.erro(x) }
  }
  async function instalar() {
    if (!(await confirmar({
      titulo: 'Instalar o componente da placa de vídeo?',
      texto: 'É o DirectML da Microsoft (grátis, ~20 MB), que deixa o desfoque das placas de carro rodar na placa de vídeo (AMD, NVIDIA ou Intel). Fica na pasta do app, no mesmo disco dele. Dá para apagar depois.',
      confirmar: 'Instalar',
    }))) return
    try { setE(await apiPC.instalarComponente()) } catch (x) { toast.erro(x) }
  }
  async function remover() {
    if (!(await confirmar({ titulo: 'Apagar o componente da placa de vídeo?', texto: 'O desfoque das placas de carro volta a usar só o processador.', confirmar: 'Apagar', perigo: true }))) return
    try { setE(await apiPC.removerComponente()) } catch (x) { toast.erro(x) }
  }
  async function ligar(v: boolean) {
    try {
      setE(await apiPC.ligarPlaca(v))
      toast.ok(v ? 'O desfoque das placas de carro vai usar a placa de vídeo nos próximos vídeos.' : 'O desfoque das placas de carro volta para o processador.')
    } catch (x) { toast.erro(x) }
  }
  const res = e.resumo
  const passou = e.teste_desde ? Math.max(0, (agora / 1000) - e.teste_desde) : 0

  return (
    <div className="space-y-3">
      <div className="flex items-start gap-3">
        <Gauge className="mt-0.5 h-4 w-4 shrink-0 text-primario-claro" aria-hidden />
        <div className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
          O app cria um vídeo de teste na hora e compara o processador com a placa de vídeo {comPlacas
            ? 'em duas coisas: o desfoque das placas de carro e a exportação dos vídeos' : 'na exportação dos vídeos'}. Leva alguns
          minutos; o PC pode ficar lento nesse tempo. Funciona com placas de vídeo AMD, NVIDIA e Intel.
        </div>
      </div>

      {e.testando ? (
        <div className="pl-7">
          <p className="text-[13px] text-texto">{e.teste_esperando
            ? 'Esperando o lote que está rodando terminar (modo PC leve)…'
            : `Testando… (${Math.round(passou)} s)`}</p>
          {/* esperando a vez: a barra só aparece quando o teste começa de fato */}
          {!e.teste_esperando && <Barra valor={Math.min(passou / SEGUNDOS_TESTE, 0.95)} className="mt-1.5 max-w-sm" />}
        </div>
      ) : res ? (
        <div className="space-y-1 pl-7">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <p className="text-[14px] font-medium text-texto">{res.frase}</p>
            {res.recomendado && e.componente && !e.ligado && <Botao tam="sm" variante="primario" onClick={() => ligar(true)}>Ligar agora</Botao>}
          </div>
          {res.detalhe_exportacao && <p className="text-[13px] text-texto2">{res.detalhe_exportacao}</p>}
          {res.driver && <p className="text-[13px] text-texto2">{res.driver}</p>}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2 pl-7">
        <Botao icone={Cpu} carregando={e.testando} disabled={e.instalando} onClick={testar}>{e.ultimo_teste ? 'Testar de novo' : 'Testar minha placa de vídeo'}</Botao>
        {comPlacas && e.windows && !e.componente && <Botao variante="secundario" icone={Download} carregando={e.instalando} disabled={e.testando} onClick={instalar}>Instalar o componente da placa de vídeo</Botao>}
        {e.componente && <Botao variante="fantasma" tam="sm" icone={Trash2} className="hover:text-erro" onClick={remover}>Apagar o componente</Botao>}
      </div>
      {e.ultimo_teste && <p className="pl-7 text-[12px] leading-[18px] text-texto3">Os detalhes do teste vão junto no “Copiar diagnóstico” (Configurações › Sistema › Ajuda).</p>}

      <div className="border-t border-linha pt-3">
        {comPlacas && <Interruptor ligado={e.ligado} mudar={ligar} desativado={!e.componente}
          rotulo="Usar a placa de vídeo no desfoque das placas de carro"
          descricao={e.componente
            ? 'Desligado por padrão. Ligue depois de testar e ver “Recomendado ligar”. Se a placa de vídeo falhar, o app volta sozinho para o processador.'
            : e.windows ? 'Instale antes o componente da placa de vídeo (botão acima).' : 'Só no Windows.'} />}
        <p className="mt-1 text-[12px] leading-[18px] text-texto3">A exportação dos vídeos já usa a placa de vídeo quando dá (Avançado › Exportação).</p>
      </div>
    </div>
  )
}

export function AbrirComWindows() {
  const toast = useToast()
  const [e, setE] = useState<{ suportado: boolean; ligado: boolean } | null>(null)
  useEffect(() => { apiPC.pc().then((d) => setE(d.abrir_com_windows)).catch(() => setE(null)) }, [])
  if (!e || !e.suportado) return null
  async function mudar(v: boolean) {
    try {
      setE(await apiPC.abrirComWindows(v))
      toast.ok(v ? 'O Destaq vai abrir sozinho quando o Windows ligar.' : 'O Destaq não abre mais sozinho com o Windows.')
    } catch (x) { toast.erro(x) }
  }
  return (
    <div className="mt-3 border-t border-linha pt-3">
      <Interruptor ligado={e.ligado} mudar={mudar} rotulo={<span className="inline-flex items-center gap-1.5"><Power className="h-3.5 w-3.5" aria-hidden />Abrir o Destaq quando o Windows ligar</span>}
        descricao={`Se o PC reiniciar de madrugada, o Destaq abre quando você entrar no Windows e pergunta se continua a fila (ainda na madrugada, continua sozinho depois de 60 s). Cria um atalho pequeno na pasta Inicializar do Windows (no disco C:, como o atalho da Área de Trabalho); desligar apaga o atalho.`} />
    </div>
  )
}

export function BotaoCopiarDiagnostico() {
  const toast = useToast()
  const [ocupado, setOcupado] = useState(false)
  const [texto, setTexto] = useState<string | null>(null)
  async function ir() {
    setOcupado(true)
    try {
      const d = await apiDia.diagnostico()
      // o diagnóstico demora alguns segundos: o Windows pode recusar copiar sem um clique "fresco".
      // Se recusar, mostra o texto numa janela com um botão de copiar (clique novo, sempre funciona).
      if (await copiar(d.texto)) toast.ok('Diagnóstico copiado. Cole na conversa de ajuda (Ctrl+V).')
      else setTexto(d.texto)
    } catch (x) { toast.erro(x) } finally { setOcupado(false) }
  }
  return (
    <>
      <Botao variante="fantasma" icone={ClipboardCopy} carregando={ocupado} onClick={ir}>Copiar diagnóstico</Botao>
      <Modal aberto={texto !== null} fechar={() => setTexto(null)} titulo="Diagnóstico pronto" largura="max-w-2xl">
        <p className="text-[13px] leading-5 text-texto2">Clique em “Copiar” e cole na conversa de ajuda (Ctrl+V).</p>
        <textarea readOnly value={texto ?? ''} onFocus={(ev) => ev.currentTarget.select()} aria-label="Texto do diagnóstico"
          className="campo mt-3 h-64 w-full resize-none font-mono text-[12px] leading-[18px]" />
        <div className="mt-4 flex justify-end gap-2">
          <Botao variante="fantasma" onClick={() => setTexto(null)}>Fechar</Botao>
          <Botao variante="primario" icone={ClipboardCopy} onClick={async () => {
            if (texto && await copiar(texto)) { toast.ok('Diagnóstico copiado. Cole na conversa de ajuda (Ctrl+V).'); setTexto(null) }
            else toast.erro('Não deu para copiar: selecione o texto (Ctrl+A) e copie (Ctrl+C).')
          }}>Copiar</Botao>
        </div>
      </Modal>
    </>
  )
}

/** 1.6.2: tela Hoje, uma vez só: "Seu PC é mais simples: ligar o modo PC leve?" (pelo teste do PC quando houver;
 *  senão pela ficha: até 4 núcleos ou até 8 GB de memória). */
export function SugestaoPcLeve() {
  const toast = useToast()
  const { atualizarConfig } = useApp()
  const [motivo, setMotivo] = useState<'' | 'medido' | 'ficha'>('')
  const [ocupado, setOcupado] = useState(false)
  useEffect(() => { apiPC.pc().then((d) => setMotivo(d.sugerir_pc_leve)).catch(() => {}) }, [])
  if (!motivo) return null
  async function responder(r: 'ligar' | 'agora_nao') {
    setOcupado(true)
    try {
      await apiPC.responderPcLeve(r)
      setMotivo('')
      atualizarConfig?.()
      toast.ok(r === 'ligar' ? 'Modo PC leve ligado. Dá para desligar em Configurações › Sistema.' : 'Tudo bem. O modo PC leve fica em Configurações › Sistema.')
    } catch (x) { toast.erro(x) } finally { setOcupado(false) }
  }
  return (
    <Aviso icone={Gauge} titulo="Seu PC é mais simples: ligar o modo PC leve?"
      acao={<span className="flex flex-wrap gap-2">
        <Botao tam="sm" variante="primario" carregando={ocupado} onClick={() => responder('ligar')}>Ligar</Botao>
        <Botao tam="sm" variante="fantasma" disabled={ocupado} onClick={() => responder('agora_nao')}>Agora não</Botao>
      </span>}>
      {motivo === 'medido' ? 'No teste, este PC foi devagar para exportar vídeo.' : 'Este PC tem poucos núcleos ou pouca memória.'} Com o
      modo PC leve, o app demora um pouco mais, mas o computador não trava enquanto ele trabalha.
    </Aviso>
  )
}
