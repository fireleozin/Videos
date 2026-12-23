import { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle, AudioLines, Check, Cloud, Copy, Cpu, Download, ExternalLink, FileAudio, FolderOpen, History, KeyRound, LogIn, LogOut,
  Loader2, Mic, PlugZap, Plus, RefreshCw, ShieldCheck, Square, Trash2, Upload, Wand2, X,
} from 'lucide-react'
import { api } from '../api/client'
import type { LoteResumo } from '../api/types'
import { apiVoz } from '../api/voz'
import type { ContaEleven, EstadoEleven, EstadoVoiceStudio, EstadoVoiceStudioApp, Estimativa, Formato, ModeloVoiceStudio, MotorVoiceStudio, MotorVoz, PerfilVoz, Provedor, TarefaVoz, TelaVoz } from '../api/voz'
import { useTrilha } from '../components/Layout'
import { garantirVcRedist } from '../components/VcRedist'
import { useToast } from '../components/Toast'
import { abrirSite } from '../lib/abrirSite'
import { Aviso, Barra, Botao, BotaoIcone, Campo, Cartao, Deslizante, ErroCarregar, Esqueleto, Interruptor, Pagina, Segmentado, Selecao, Selo, TituloSecao, Vazio, useConfirmar } from '../components/ui'
import { recursosDo, useCanais } from '../lib/contexto'
import { copiar, cx, dataHora, plural } from '../lib/formato'
import { useDados } from '../lib/hooks'

const num = (n: number, casas = 1) => n.toLocaleString('pt-BR', { maximumFractionDigits: casas, minimumFractionDigits: 0 })
const minutos = (s: number) => (s < 90 ? `${Math.max(1, Math.round(s))} s` : `${Math.round(s / 60)} min`)
const ROTULO_MOTOR: Record<string, string> = { chatterbox: 'Chatterbox', voxcpm2: 'VoxCPM2', elevenlabs: 'ElevenLabs', eleven_multilingual_v2: 'VoiceStudio (modelo ativo)' }

// ------------------------------------------------------------------ aviso de IA (sempre visível)
function AvisoIA({ frase }: { frase: string }) {
  return (
    <Aviso tipo="alerta" icone={ShieldCheck} titulo="Voz feita por IA: marque ao postar">
      TikTok, YouTube e Instagram pedem para marcar conteúdo gerado ou alterado por IA. Ao postar um vídeo com voz clonada,
      ligue a opção de IA da rede (TikTok: “Conteúdo gerado por IA”; YouTube: “Conteúdo alterado ou sintético”; Instagram: “Rótulo de IA”).
      O app já põe na descrição sugerida: <span className="text-texto">“{frase}”</span>
    </Aviso>
  )
}

// ------------------------------------------------------------------ onde gerar: modelo no PC
function CartaoMotor({ m, instalando, progresso, etapa, erro, livre, recarregar }:
  { m: MotorVoz; instalando: boolean; progresso: number; etapa: string; erro: string | null; livre: number | null; recarregar: () => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [ocupado, setOcupado] = useState(false)
  const instalar = async () => {
    const ok = await confirmar({
      titulo: `Instalar o ${m.nome}?`,
      confirmar: `Baixar ~${num(m.tamanho_gb)} GB`,
      texto: (
        <div className="space-y-2">
          <p>Vai ocupar <b className="text-texto">~{num(m.tamanho_gb)} GB</b> na pasta do app{livre != null && <> (há {num(livre)} GB livres)</>}. Com internet boa leva de 10 a 30 minutos; o app continua funcionando enquanto baixa.</p>
          <p>Fica tudo no disco do app (nada no C:). Dá para remover depois, aqui mesmo.</p>
          <p className="text-[13px] text-texto3">Licença: {m.licenca}. Pode usar em vídeos monetizados.</p>
        </div>
      ),
    })
    if (!ok) return
    setOcupado(true)
    try {
      if (!(await garantirVcRedist(confirmar, toast))) return
      await apiVoz.instalarMotor(m.id); recarregar()
    } catch (e) { toast.erro(e) } finally { setOcupado(false) }
  }
  const remover = async () => {
    if (!(await confirmar({ titulo: `Remover o ${m.nome}?`, texto: `Libera ~${num(m.ocupado_gb || m.tamanho_gb)} GB. Suas vozes e falas geradas continuam guardadas.`, confirmar: 'Remover', perigo: true }))) return
    setOcupado(true)
    try { await apiVoz.removerMotor(m.id); toast.ok('Modelo removido.'); recarregar() } catch (e) { toast.erro(e) } finally { setOcupado(false) }
  }
  return (
    <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[14px] font-medium text-texto">{m.nome}</span>
        <span className="text-[12px] text-texto3">{m.autor}</span>
        {m.instalado ? <Selo cor="verde" icone={Check}>Instalado</Selo> : <Selo>Não instalado</Selo>}
      </div>
      <p className="mt-1 text-[13px] leading-5 text-texto">{m.descricao}</p>
      <ul className="mt-1.5 space-y-0.5 text-[12px] leading-[18px] text-texto2">
        <li><span className="text-texto3">Licença:</span> {m.licenca}{m.monetizado && <span className="text-sucesso"> · pode usar em canal monetizado</span>}</li>
        <li><span className="text-texto3">Tamanho:</span> ~{num(m.tamanho_gb)} GB no disco do app</li>
        <li><span className="text-texto3">Velocidade:</span> {m.rtf ? `neste PC, ~${num(m.rtf)} s para cada 1 s de fala` : m.velocidade}</li>
      </ul>
      <p className="mt-1 text-[12px] leading-[18px] text-texto3">{m.nota}</p>
      <div className="mt-2">
        <div className="mb-1 text-[12px] text-texto3">Ouvir exemplo (voz padrão do próprio modelo, sem clonar ninguém)</div>
        {m.exemplo_url ? (
          <audio src={m.exemplo_url} controls preload="none" className="h-8 w-full" aria-label={`Ouvir exemplo do ${m.nome}`} />
        ) : !m.instalado ? (
          <p className="text-[12px] italic text-texto3">O exemplo fica disponível depois de instalar.</p>
        ) : m.exemplo_estado === 'gerando' ? (
          <p className="flex items-center gap-1.5 text-[12px] text-texto2"><Loader2 className="h-3.5 w-3.5 animate-spin" />Gerando o exemplo no seu PC…</p>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <Botao tam="sm" variante="fantasma" icone={AudioLines} onClick={() => apiVoz.gerarExemplo(m.id).then(recarregar).catch(toast.erro)}>Gerar exemplo</Botao>
            {m.exemplo_estado?.startsWith('erro') && <span className="text-[12px] text-erro">Não deu certo: {m.exemplo_estado.slice(6)}</span>}
          </div>
        )}
      </div>
      {instalando && (
        <div className="mt-3">
          <div className="mb-1 flex justify-between text-[12px] text-texto2"><span>{etapa}</span><span className="num">{Math.round(progresso * 100)}%</span></div>
          <Barra valor={progresso} />
        </div>
      )}
      {erro && !instalando && <Aviso tipo="erro" className="mt-3">{erro}</Aviso>}
      <div className="mt-3 flex gap-2">
        {!m.instalado && !instalando && <Botao tam="sm" variante="primario" icone={Download} carregando={ocupado} onClick={instalar}>Instalar (~{num(m.tamanho_gb)} GB)</Botao>}
        {m.instalado && <Botao tam="sm" variante="fantasma" icone={Trash2} carregando={ocupado} onClick={remover}>Remover</Botao>}
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ onde gerar: ElevenLabs
function ContaElevenLabs({ est, mudou }: { est: EstadoEleven; mudou: (e: EstadoEleven) => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [chave, setChave] = useState('')
  const [conta, setConta] = useState<ContaEleven | null>(null)
  const [ocupado, setOcupado] = useState<string | null>(null)
  const espera = useRef<ReturnType<typeof setInterval>>()
  useEffect(() => () => clearInterval(espera.current), [])
  useEffect(() => {
    if (est.tem_chave && est.chave_ok !== false) apiVoz.saldo().then(setConta).catch(() => setConta(null))
  }, [est.tem_chave, est.chave_ok])

  const acao = async (nome: string, f: () => Promise<void>) => {
    setOcupado(nome)
    try { await f() } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  const salvar = () => acao('salvar', async () => {
    const e = await apiVoz.salvarChave(chave)
    setChave('')
    mudou(e)
    const t = await apiVoz.testarChave()
    mudou(t)
    setConta(t.conta)
    toast.ok('Chave da ElevenLabs funcionando.')
  })
  const testar = () => acao('testar', async () => { const t = await apiVoz.testarChave(); mudou(t); setConta(t.conta); toast.ok('A chave está funcionando.') })
  const remover = () => acao('remover', async () => {
    if (!(await confirmar({ titulo: 'Remover a chave da ElevenLabs?', texto: 'Ela é apagada deste PC. As vozes criadas continuam na sua conta.', confirmar: 'Remover', perigo: true }))) return
    mudou(await apiVoz.removerChave()); setConta(null)
  })
  const entrar = () => acao('entrar', async () => {
    const { url } = await apiVoz.entrar()
    await abrirSite(url)
    toast.info('Entre na sua conta no navegador que abriu (se não apareceu, veja na barra de tarefas). Depois é só voltar para cá.')
    clearInterval(espera.current)
    const ate = Date.now() + 5 * 60_000
    espera.current = setInterval(async () => {
      try {
        const e = await apiVoz.eleven()
        if (e.logado || Date.now() > ate) { clearInterval(espera.current); mudou(e); if (e.logado) toast.ok('Conta ElevenLabs conectada.') }
      } catch { /* app fechado: tenta de novo */ }
    }, 2000)
  })
  const sair = () => acao('sair', async () => { mudou(await apiVoz.sair()); toast.ok('Você saiu da conta ElevenLabs neste PC.') })

  return (
    <div className="space-y-3">
      <Aviso tipo="info" icone={Cloud}>
        Paga, na <b className="text-texto">sua</b> conta ElevenLabs: a gravação da sua voz e o texto vão para os servidores deles. Clonar voz exige plano pago (a partir do Starter).
        Gerar gasta ~1 crédito por letra.
      </Aviso>

      <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <LogIn className="h-4 w-4 text-texto2" /><span className="text-[14px] font-medium">Entrar com a conta</span>
          {est.logado ? <Selo cor="verde" icone={Check}>Conectada</Selo> : <Selo>Desconectada</Selo>}
        </div>
        <p className="mt-1 text-[13px] leading-5 text-texto2">{est.tem_chave && !est.logado ? 'Não precisa: sua chave de API já está conectada e faz tudo por aqui.' : 'O jeito mais fácil: entra pelo site da ElevenLabs, sem copiar chave. Pelo login dá para gerar fala com as vozes da sua conta.'}</p>
        {est.logado && est.mcp_clona === false && (
          <p className="mt-1.5 text-[12px] leading-[18px] text-atencao">Para clonar uma voz nova pela conta logada, adicione também sua chave de API abaixo (a ElevenLabs ainda não deixa clonar só com o login).</p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          {est.logado
            ? <Botao tam="sm" variante="fantasma" icone={LogOut} carregando={ocupado === 'sair'} onClick={sair}>Sair da conta</Botao>
            : <Botao tam="sm" variante={est.tem_chave ? 'secundario' : 'primario'} icone={LogIn} carregando={ocupado === 'entrar'} disabled={!est.login_disponivel} onClick={entrar}>Entrar com ElevenLabs</Botao>}
        </div>
      </div>

      <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <KeyRound className="h-4 w-4 text-texto2" /><span className="text-[14px] font-medium">Chave de API</span>
          {est.tem_chave
            ? est.chave_ok === false ? <Selo cor="vermelho">Recusada</Selo> : <Selo cor="verde" icone={Check}>{est.chave_mascarada}</Selo>
            : <Selo>Sem chave</Selo>}
        </div>
        <p className="mt-1 text-[13px] leading-5 text-texto2">Com a chave o app também <b className="text-texto">clona a voz aqui dentro</b> e mostra o saldo. No site: Perfil › API Keys › Criar chave, e cole abaixo. A chave fica só neste PC.</p>
        {!est.tem_chave && (
          <div className="mt-3 flex flex-wrap gap-2">
            <input type="password" autoComplete="off" spellCheck={false} className="campo min-w-[220px] flex-1" placeholder="sk_…"
              aria-label="Chave da API da ElevenLabs" value={chave} onChange={(e) => setChave(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && chave.trim() && salvar()} />
            <Botao tam="md" variante="primario" carregando={ocupado === 'salvar'} disabled={!chave.trim()} onClick={salvar}>Salvar e testar</Botao>
          </div>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <a href={est.pagina_chaves} target="_blank" rel="noreferrer" className="inline-flex h-8 items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto hover:border-linha2 hover:bg-painel3">
            <ExternalLink className="h-4 w-4" />Abrir minha conta ElevenLabs
          </a>
          {est.tem_chave && <>
            <Botao tam="sm" carregando={ocupado === 'testar'} onClick={testar}>Testar chave</Botao>
            <Botao tam="sm" variante="fantasma" icone={Trash2} carregando={ocupado === 'remover'} onClick={remover}>Remover</Botao>
          </>}
        </div>
        {conta && (
          <div className="mt-3">
            <div className="mb-1 flex justify-between text-[12px] text-texto2">
              <span>Plano {conta.plano || '—'} · {conta.pode_clonar ? 'pode clonar voz' : 'sem clonagem de voz'}</span>
              <span className="num">{conta.restantes.toLocaleString('pt-BR')} de {conta.limite.toLocaleString('pt-BR')} créditos</span>
            </div>
            <Barra valor={conta.limite ? conta.restantes / conta.limite : 0} cor={conta.restantes < 1000 ? 'bg-atencao' : 'bg-primario'} />
            {conta.renova_em && <p className="mt-1 text-[12px] text-texto3">Renova em {dataHora(conta.renova_em)}</p>}
          </div>
        )}
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ onde gerar: VoiceStudio (app grátis à parte)
const SELO_LICENCA = (c: boolean | null) =>
  c === true ? <Selo cor="verde" icone={Check}>Pode em canal monetizado</Selo>
    : c === false ? <Selo cor="vermelho">Só uso NÃO comercial</Selo> : <Selo cor="amarelo">Licença desconhecida</Selo>

function ContaVoiceStudio({ est, app, mudou, motores, setMotores, recarregar }:
  { est: EstadoVoiceStudio; app: EstadoVoiceStudioApp; mudou: (e: EstadoVoiceStudio) => void; motores: MotorVoiceStudio[] | null
    setMotores: (m: MotorVoiceStudio[] | null) => void; recarregar: () => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [gpu, setGpu] = useState(false)
  const [ocupado, setOcupado] = useState<string | null>(null)
  const [modelos, setModelos] = useState<ModeloVoiceStudio[] | null>(null)
  const [aParte, setAParte] = useState(!app.instalado && est.configurado && !est.gerenciado)
  const acao = async (nome: string, f: () => Promise<unknown>) => {
    setOcupado(nome)
    try { await f(); recarregar() } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  const instalar = () => acao('instalar', async () => {
    if (!(await confirmar({ titulo: 'Instalar o VoiceStudio dentro do app?', confirmar: `Baixar (~${num(app.tamanho_gb)} GB)`,
      texto: <div className="space-y-2">
        <p>O app baixa o VoiceStudio {app.tag} direto do GitHub oficial e instala o motor dele na pasta do app (nada no C:). São uns <b className="text-texto">{num(app.tamanho_gb)} GB</b>, mais cada modelo de voz que você escolher (3 a 5 GB cada). Com internet boa, de 20 a 40 minutos.</p>
        <p>Depois ele liga e desliga sozinho, escondido: você não precisa abrir outro programa.</p>
        {gpu && <p className="text-atencao">Placa de vídeo (experimental): se a AMD não funcionar, o app instala para o processador sozinho.</p>}
      </div> }))) return
    if (!(await garantirVcRedist(confirmar, toast))) return
    await apiVoz.instalarVoiceStudio(gpu)
  })
  const verModelos = () => acao('modelos', async () => setModelos((await apiVoz.modelosVoiceStudio()).modelos))
  const instalarModelo = (m: ModeloVoiceStudio) => acao(`m-${m.repo_id}`, async () => {
    if (m.comercial !== true && !(await confirmar({ titulo: 'Modelo sem licença comercial', focoCancelar: true, confirmar: 'Instalar mesmo assim',
      texto: `${m.nome}: ${m.licenca}. Não use as falas dele em vídeo monetizado.` }))) return
    try { await apiVoz.instalarModeloVS(m.repo_id, false) } catch (e) {
      if ((e as { status?: number }).status !== 428) throw e
      if (!(await confirmar({ titulo: 'Aceitar a licença do modelo?', confirmar: 'Li e aceito', texto: (e as Error).message.replace(' Confirme para continuar.', '') }))) return
      await apiVoz.instalarModeloVS(m.repo_id, true)
    }
    toast.ok('Baixando o modelo no VoiceStudio. Pode levar alguns minutos.')
    setModelos((await apiVoz.modelosVoiceStudio()).modelos)
  })
  const inst = app.instalacao
  return (
    <div className="space-y-3">
      <Aviso tipo="alerta" icone={AlertTriangle} titulo="Atenção à licença">{est.aviso_padrao}</Aviso>
      <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-4 w-4 text-texto2" /><span className="text-[14px] font-medium">VoiceStudio dentro do app</span>
          {app.instalado ? (app.ligado ? <Selo cor="verde" icone={Check}>Ligado{app.dispositivo ? ` · ${app.dispositivo}` : ''}</Selo>
            : app.iniciando ? <Selo cor="amarelo" icone={Loader2}>Ligando…</Selo> : <Selo>Desligado (liga sozinho ao gerar)</Selo>) : <Selo>Não instalado</Selo>}
        </div>
        <p className="mt-1 text-[13px] leading-5 text-texto2">
          Vários modelos de voz grátis num lugar só (VoiceStudio, código aberto). O app instala, liga quando você gera e desliga depois de 10 min parado.
        </p>
        {inst.rodando && (
          <div className="mt-3">
            <div className="mb-1 flex justify-between text-[12px] text-texto2"><span>{inst.etapa}</span><span className="num">{Math.round(inst.progresso * 100)}%</span></div>
            <Barra valor={inst.progresso} />
          </div>
        )}
        {inst.erro && !inst.rodando && <Aviso tipo={app.instalado ? 'alerta' : 'erro'} className="mt-3">{inst.erro}</Aviso>}
        {app.erro && <Aviso tipo="erro" className="mt-3">{app.erro}</Aviso>}
        {!app.instalado && !inst.rodando && (
          <div className="mt-3 space-y-2">
            <Interruptor ligado={gpu} mudar={setGpu} compacto rotulo="Usar a placa de vídeo AMD (experimental)"
              descricao="Se não der certo, o app usa o processador sozinho." />
            <Botao tam="sm" variante="primario" icone={Download} carregando={ocupado === 'instalar'} onClick={instalar}>Instalar VoiceStudio (~{num(app.tamanho_gb)} GB)</Botao>
          </div>
        )}
        {app.instalado && (
          <div className="mt-3 flex flex-wrap gap-2">
            {app.ligado
              ? <Botao tam="sm" variante="fantasma" icone={Square} carregando={ocupado === 'desligar'} onClick={() => acao('desligar', apiVoz.desligarVoiceStudio)}>Desligar agora</Botao>
              : <Botao tam="sm" icone={PlugZap} carregando={ocupado === 'ligar' || app.iniciando} onClick={() => acao('ligar', apiVoz.ligarVoiceStudio)}>Ligar agora</Botao>}
            <Botao tam="sm" icone={Download} carregando={ocupado === 'modelos'} onClick={verModelos}>Modelos de voz</Botao>
            <Botao tam="sm" variante="fantasma" icone={Trash2} carregando={ocupado === 'remover'}
              onClick={() => acao('remover', async () => { if (await confirmar({ titulo: 'Remover o VoiceStudio do app?', texto: 'Apaga o motor e os modelos dele da pasta do app. As falas geradas continuam.', confirmar: 'Remover', perigo: true })) await apiVoz.removerVoiceStudio() })}>Remover</Botao>
          </div>
        )}
        {modelos && (
          <div className="mt-3 space-y-1.5">
            {modelos.length === 0 && <p className="text-[12px] text-texto3">O VoiceStudio não listou nenhum modelo.</p>}
            {modelos.map((m) => (
              <div key={m.repo_id} className="flex flex-wrap items-center gap-2 rounded-lg border border-linha p-2.5 text-[13px]">
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-2"><span className="font-medium text-texto">{m.nome}</span>{SELO_LICENCA(m.comercial)}</span>
                  <span className="mt-0.5 block text-[12px] text-texto3">Licença: {m.licenca}{m.tamanho_gb ? ` · ~${num(m.tamanho_gb)} GB` : ''}</span>
                </span>
                {m.instalado ? <Selo cor="verde" icone={Check}>Instalado</Selo> : m.suportado
                  ? <Botao tam="sm" icone={Download} carregando={ocupado === `m-${m.repo_id}`} onClick={() => instalarModelo(m)}>Instalar</Botao>
                  : <Selo>Não roda neste PC</Selo>}
              </div>
            ))}
          </div>
        )}
      </div>
      {(app.instalado || est.gerenciado) && (
        <ConexaoVoiceStudio est={est} mudou={mudou} motores={motores} setMotores={setMotores} soModelo />
      )}
      <button type="button" className="text-[12px] text-texto3 underline underline-offset-2 hover:text-texto2" onClick={() => setAParte((v) => !v)}>
        {aParte ? 'Esconder opções avançadas' : 'Já uso o VoiceStudio aberto à parte (avançado)'}
      </button>
      {aParte && <ConexaoVoiceStudio est={est} mudou={mudou} motores={motores} setMotores={setMotores} />}
    </div>
  )
}

function ConexaoVoiceStudio({ est, mudou, motores, setMotores, soModelo }:
  { est: EstadoVoiceStudio; mudou: (e: EstadoVoiceStudio) => void; motores: MotorVoiceStudio[] | null; setMotores: (m: MotorVoiceStudio[] | null) => void; soModelo?: boolean }) {
  const toast = useToast()
  const [url, setUrl] = useState(est.url)
  const [chave, setChave] = useState('')
  const [ocupado, setOcupado] = useState<string | null>(null)
  const testar = async () => {
    setOcupado('testar')
    try {
      const e = await apiVoz.configurarVoiceStudio({ url, ...(chave.trim() ? { chave: chave.trim() } : {}) })
      mudou(e)
      setChave('')
      const t = await apiVoz.testarVoiceStudio()
      mudou(t)
      setMotores(t.motores)
      toast.ok(`VoiceStudio conectado: ${t.motores.length} modelo(s), ${t.vozes.length} voz(es).`)
    } catch (e) { toast.erro(e); setMotores(null) } finally { setOcupado(null) }
  }
  const escolher = async (id: string) => {
    try { mudou(await apiVoz.configurarVoiceStudio({ motor: id })) } catch (e) { toast.erro(e) }
  }
  const listar = async () => {
    setOcupado('testar')
    try { const t = await apiVoz.testarVoiceStudio(); mudou(t); setMotores(t.motores) } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  const lista = motores && (
    <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
      <div className="mb-2 text-[14px] font-medium">Modelo para gerar</div>
      {motores.length === 0 && <p className="text-[13px] text-texto3">Nenhum modelo instalado no VoiceStudio. Instale um em “Modelos de voz”.</p>}
      <div className="space-y-1.5" role="radiogroup" aria-label="Modelo do VoiceStudio">
        {motores.map((m) => (
          <label key={m.id} className={cx('flex cursor-pointer items-start gap-2.5 rounded-lg border p-2.5 text-[13px]', est.motor === m.id ? 'border-primario-borda bg-primario-fundo' : 'border-linha')}>
            <input type="radio" name="vs-motor" className="mt-0.5 accent-primario" checked={est.motor === m.id} onChange={() => escolher(m.id)} />
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-2"><span className="font-medium text-texto">{m.nome}</span>{SELO_LICENCA(m.comercial)}</span>
              <span className="mt-0.5 block text-[12px] text-texto3">Licença: {m.licenca}</span>
            </span>
          </label>
        ))}
      </div>
    </div>
  )
  if (soModelo) {
    return (
      <div className="space-y-2">
        {!motores && <Botao tam="sm" icone={Wand2} carregando={ocupado === 'testar'} onClick={listar}>Escolher o modelo para gerar</Botao>}
        {lista}
      </div>
    )
  }
  return (
    <div className="space-y-3">
      <p className="text-[13px] leading-5 text-texto2">
        O VoiceStudio é um app grátis à parte (código aberto, AGPL-3.0) que roda vários modelos de voz no seu PC, inclusive
        na placa AMD. Instale e deixe aberto: o Destaq conversa com ele pelo endereço abaixo. A sua voz fica no seu PC.
      </p>
      <a href={est.pagina_download} target="_blank" rel="noreferrer" className="inline-flex h-8 items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto hover:border-linha2 hover:bg-painel3">
        <ExternalLink className="h-4 w-4" />Baixar o VoiceStudio
      </a>
      <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <PlugZap className="h-4 w-4 text-texto2" /><span className="text-[14px] font-medium">Conectar</span>
          {est.ok === true ? <Selo cor="verde" icone={Check}>Conectado</Selo> : est.ok === false ? <Selo cor="vermelho">Sem resposta</Selo> : <Selo>Não testado</Selo>}
        </div>
        <Campo className="mt-2" rotulo="Endereço" htmlFor="vs-url" ajuda="Padrão do VoiceStudio neste PC: http://127.0.0.1:3900">
          <input id="vs-url" className="campo" value={url} onChange={(e) => setUrl(e.target.value)} spellCheck={false} />
        </Campo>
        <Campo className="mt-2" rotulo={<>Chave de API {est.tem_chave && <span className="font-normal text-texto3">({est.chave_mascarada})</span>}</>} htmlFor="vs-chave"
          ajuda="Só precisa se o VoiceStudio roda em OUTRO aparelho (a OMNIVOICE_API_KEY dele). Neste mesmo PC, deixe em branco.">
          <input id="vs-chave" type="password" autoComplete="off" spellCheck={false} className="campo" placeholder={est.tem_chave ? 'Já guardada (digite para trocar)' : 'opcional'}
            value={chave} onChange={(e) => setChave(e.target.value)} />
        </Campo>
        <div className="mt-3 flex flex-wrap gap-2">
          <Botao tam="sm" variante="primario" icone={PlugZap} carregando={ocupado === 'testar'} onClick={testar}>Testar conexão</Botao>
          {est.tem_chave && <Botao tam="sm" variante="fantasma" icone={Trash2} onClick={() => apiVoz.configurarVoiceStudio({ chave: '' }).then(mudou).catch(toast.erro)}>Remover chave</Botao>}
        </div>
      </div>
      {lista}
    </div>
  )
}

// ------------------------------------------------------------------ gravar no próprio app
function useGravador(max: number) {
  const [gravando, setGravando] = useState(false)
  const [seg, setSeg] = useState(0)
  const rec = useRef<MediaRecorder | null>(null)
  const relogio = useRef<ReturnType<typeof setInterval>>()
  const parar = () => { rec.current?.state === 'recording' && rec.current.stop() }
  const comecar = async (pronto: (f: File) => void, erro: (m: string) => void) => {
    let fluxo: MediaStream
    try {
      fluxo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: true, autoGainControl: true } })
    } catch {
      return erro('Não consegui usar o microfone. Libere o microfone para o app (ícone do cadeado na barra do navegador) ou envie um arquivo.')
    }
    const pedacos: Blob[] = []
    const r = new MediaRecorder(fluxo)
    r.ondataavailable = (e) => e.data.size && pedacos.push(e.data)
    r.onstop = () => {
      clearInterval(relogio.current)
      fluxo.getTracks().forEach((t) => t.stop())
      setGravando(false)
      const tipo = r.mimeType || 'audio/webm'
      pronto(new File(pedacos, `gravacao.${tipo.includes('ogg') ? 'ogg' : tipo.includes('mp4') ? 'm4a' : 'webm'}`, { type: tipo }))
    }
    rec.current = r
    r.start(250)
    setSeg(0)
    setGravando(true)
    const t0 = Date.now()
    relogio.current = setInterval(() => {
      const s = (Date.now() - t0) / 1000
      setSeg(s)
      if (s >= max) parar()
    }, 200)
  }
  useEffect(() => () => { clearInterval(relogio.current); parar() }, [])
  return { gravando, seg, comecar, parar }
}

// 1.7.2: roteiro neutro (rico em sons do português, sem tema de nenhum canal)
const ROTEIRO = 'Olá! Hoje eu vou contar uma história que aconteceu comigo. Saí cedo de casa, peguei chuva no caminho, ' +
  'mas no fim deu tudo certo. Foram vinte minutos de risada e uma surpresa no final. Se gostou, fica por aqui que amanhã tem mais!'

function NovaVoz({ consentimento, limites, criada, fechar }:
  { consentimento: string; limites: TelaVoz['limites']; criada: (p: PerfilVoz) => void; fechar?: () => void }) {
  const toast = useToast()
  const [nome, setNome] = useState('')
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [aceito, setAceito] = useState(false)
  const [enviando, setEnviando] = useState<number | null>(null)
  const grav = useGravador(limites.ref_max)
  const urlPrevia = useMemo(() => (arquivo ? URL.createObjectURL(arquivo) : null), [arquivo])
  useEffect(() => () => { if (urlPrevia) URL.revokeObjectURL(urlPrevia) }, [urlPrevia])
  const enviar = async () => {
    if (!arquivo) return
    setEnviando(0)
    try {
      const p = await apiVoz.criarPerfil(arquivo, nome.trim(), aceito, (x) => setEnviando(x)).promessa
      toast.ok(`Voz “${p.nome}” criada.`)
      criada(p)
      setNome(''); setArquivo(null); setAceito(false)
    } catch (e) { toast.erro(e) } finally { setEnviando(null) }
  }
  return (
    <div className="space-y-4">
      <Campo rotulo="Nome da voz" htmlFor="voz-nome">
        <input id="voz-nome" className="campo" maxLength={60} placeholder="Ex.: Minha voz" value={nome} onChange={(e) => setNome(e.target.value)} />
      </Campo>
      <div>
        <div className="rotulo">Gravação de referência</div>
        <p className="mb-2 text-[12px] leading-[18px] text-texto3">
          De {limites.ref_min} a {limites.ref_max} s falando normal, num lugar silencioso, sem música nem outra pessoa (ideal: 15 a 25 s). Pode gravar aqui ou enviar um áudio.
        </p>
        {grav.gravando ? (
          <div className="rounded-xl border border-erro/30 bg-erro/[0.06] p-3">
            <div className="flex items-center gap-2 text-[13px] text-texto">
              <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-erro" aria-hidden />Gravando… <span className="num">{Math.floor(grav.seg)} s de {limites.ref_max} s</span>
              <Botao tam="sm" className="ml-auto" icone={Square} onClick={grav.parar}>Parar</Botao>
            </div>
            <Barra className="mt-2" valor={grav.seg / limites.ref_max} cor="bg-erro" />
            <p className="mt-2 text-[13px] leading-5 text-texto2">Leia em voz alta, do seu jeito: <span className="text-texto">“{ROTEIRO}”</span></p>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Botao tam="sm" icone={Mic} onClick={() => grav.comecar(setArquivo, (m) => toast.erro(m))}>Gravar agora</Botao>
            <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-[10px] border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto hover:border-linha2 hover:bg-painel3">
              <Upload className="h-4 w-4" />Enviar áudio
              <input type="file" className="sr-only" accept="audio/*,video/*,.m4a,.wav,.mp3,.ogg,.opus,.flac,.webm"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) { if (f.size > limites.upload_mb * 1024 * 1024) toast.erro(`Arquivo grande demais (máximo ${limites.upload_mb} MB).`); else setArquivo(f) } e.target.value = '' }} />
            </label>
          </div>
        )}
        {arquivo && !grav.gravando && urlPrevia && (
          <div className="mt-2 flex items-center gap-2 rounded-xl border border-linha bg-painel2/60 p-2">
            <FileAudio className="h-4 w-4 shrink-0 text-texto2" />
            <audio src={urlPrevia} controls preload="metadata" className="h-8 min-w-0 flex-1" />
            <BotaoIcone icone={X} rotulo="Tirar a gravação" onClick={() => setArquivo(null)} />
          </div>
        )}
      </div>
      <label className={cx('flex cursor-pointer gap-3 rounded-xl border p-3 text-[13px] leading-5 transition-colors', aceito ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/60')}>
        <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0 accent-primario" checked={aceito} onChange={(e) => setAceito(e.target.checked)} />
        <span><b className="text-texto">{consentimento}.</b> <span className="text-texto2">Clonar a voz de alguém sem autorização é proibido e pode ser crime. O app guarda a data em que você marcou.</span></span>
      </label>
      {enviando != null && <Barra valor={enviando} />}
      <div className="flex justify-end gap-2">
        {fechar && <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>}
        <Botao variante="primario" icone={Plus} disabled={!arquivo || !aceito || !nome.trim() || grav.gravando} carregando={enviando != null} onClick={enviar}>Criar voz</Botao>
      </div>
    </div>
  )
}

/** Manda a gravação para a conta ElevenLabs da pessoa: o botão do quadro da voz e o que fica ao lado de "Gerar fala". */
function useCriarNaEleven(p: PerfilVoz | undefined, mudou: (p: PerfilVoz) => void) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [criando, setCriando] = useState(false)
  const criar = async () => {
    if (!p || !(await confirmar({ titulo: 'Criar esta voz na ElevenLabs?', confirmar: 'Enviar e criar',
      texto: 'A gravação de referência vai para a sua conta ElevenLabs (clonagem instantânea, precisa de plano pago). Você pode apagar a voz lá quando quiser.' }))) return
    setCriando(true)
    try { const r = await apiVoz.criarNaEleven(p.id); mudou(r); toast.ok(`Voz criada na ElevenLabs (pela ${r.via === 'chave' ? 'chave de API' : 'conta logada'}).`) }
    catch (e) { toast.erro(e) } finally { setCriando(false) }
  }
  return { criar, criando }
}

function CartaoPerfil({ p, provedor, precisaTexto, eleven, mudou, apagado }:
  { p: PerfilVoz; provedor: Provedor; precisaTexto: boolean; eleven: EstadoEleven; mudou: (p: PerfilVoz) => void; apagado: () => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [texto, setTexto] = useState(p.ref_texto)
  const [ocupado, setOcupado] = useState<string | null>(null)
  useEffect(() => setTexto(p.ref_texto), [p.ref_texto])
  const { criar: criarEleven, criando } = useCriarNaEleven(p, mudou)
  const apagar = async () => {
    if (!(await confirmar({ titulo: `Apagar a voz “${p.nome}”?`, texto: 'A gravação de referência sai deste PC. As falas já geradas e o histórico continuam.', confirmar: 'Apagar', perigo: true }))) return
    setOcupado('apagar')
    try { const r = await apiVoz.apagarPerfil(p.id); if (r.aviso) toast.info(r.aviso); apagado() } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  const [vozes, setVozes] = useState<{ voice_id: string; nome: string }[] | null>(null)
  const carregarVozes = async () => {
    setOcupado('vozes')
    try { setVozes(await apiVoz.vozesDaConta()) } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  const escolherVoz = async (vid: string) => {
    try { mudou(await apiVoz.editarPerfil(p.id, { elevenlabs_voice_id: vid })); setVozes(null); toast.ok('Voz da conta ligada a este perfil.') }
    catch (e) { toast.erro(e) }
  }
  const salvarTexto = async () => {
    if (texto === p.ref_texto) return
    try { mudou(await apiVoz.editarPerfil(p.id, { ref_texto: texto })) } catch (e) { toast.erro(e) }
  }
  return (
    <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
      <div className="flex flex-wrap items-center gap-2">
        <AudioLines className="h-4 w-4 text-texto2" />
        <span className="text-[14px] font-medium text-texto">{p.nome}</span>
        <span className="num text-[12px] text-texto3">{num(p.duracao)} s</span>
        {p.consentimento?.marcado && <Selo cor="verde" icone={ShieldCheck} titulo={`${p.consentimento.texto} — marcado em ${p.consentimento.em}`}>Autorizada</Selo>}
        {p.elevenlabs && <Selo cor="violeta" icone={Cloud}>Na ElevenLabs</Selo>}
        <BotaoIcone className="ml-auto" icone={Trash2} rotulo={`Apagar a voz ${p.nome}`} disabled={ocupado === 'apagar'} onClick={apagar} />
      </div>
      {p.audio_url && <audio src={p.audio_url} controls preload="none" className="mt-2 h-8 w-full" aria-label={`Ouvir a gravação de ${p.nome}`} />}
      {p.aviso && <p className="mt-1.5 text-[12px] leading-[18px] text-atencao">{p.aviso}</p>}
      {provedor === 'local' && precisaTexto && (
        <Campo className="mt-2" rotulo="O que foi falado na gravação" ajuda={p.transcrevendo ? 'Transcrevendo a gravação…' : 'O VoxCPM2 usa isso para ficar mais parecido. Confira e corrija se o app ouviu errado.'}>
          <textarea className="campo min-h-[64px] py-2 text-[13px]" value={texto} disabled={p.transcrevendo} onChange={(e) => setTexto(e.target.value)} onBlur={salvarTexto} />
        </Campo>
      )}
      {provedor === 'elevenlabs' && !p.elevenlabs && (
        <div className="mt-2 space-y-2">
          <div className="flex flex-wrap gap-2">
            <Botao tam="sm" icone={Cloud} carregando={criando} disabled={!eleven.tem_chave && !eleven.logado} onClick={criarEleven}>Criar na ElevenLabs</Botao>
            {(eleven.tem_chave || eleven.logado) && !vozes && (
              <Botao tam="sm" variante="fantasma" carregando={ocupado === 'vozes'} onClick={carregarVozes}>Usar uma voz da minha conta</Botao>
            )}
          </div>
          {vozes && (
            <Selecao aria-label="Voz da conta ElevenLabs" value="" onChange={(e) => e.target.value && escolherVoz(e.target.value)}>
              <option value="">{vozes.length ? 'Escolha a voz criada no site…' : 'Nenhuma voz na conta'}</option>
              {vozes.map((v) => <option key={v.voice_id} value={v.voice_id}>{v.nome}</option>)}
            </Selecao>
          )}
          {!eleven.tem_chave && eleven.logado && (
            <p className="text-[12px] leading-[18px] text-texto3">
              Para clonar pela conta logada, adicione também sua chave de API (ao lado), ou crie a voz clonada no
              {' '}<a className="text-primario-claro underline underline-offset-2" href={eleven.pagina_vozes} target="_blank" rel="noreferrer">site da ElevenLabs</a> e escolha aqui.
            </p>
          )}
        </div>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ resultado de uma geração
function CartaoTarefa({ t, lotes, refazer, aoExcluir }: { t: TarefaVoz; lotes: LoteResumo[]; refazer?: (t: TarefaVoz) => void; aoExcluir: () => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [excluindo, setExcluindo] = useState(false)
  const excluir = async () => {
    if (t.estado === 'pronto' && !(await confirmar({ titulo: 'Excluir esta fala?', confirmar: 'Excluir', perigo: true,
      texto: 'O áudio sai do seu PC e não dá para desfazer. A voz clonada continua, e você pode gerar o mesmo texto de novo.' }))) return
    setExcluindo(true)                    // tira o tocador da tela: no Windows, arquivo tocando não sai
    try { await apiVoz.excluir(t.id); aoExcluir(); toast.ok(t.estado === 'pronto' ? 'Fala excluída.' : 'Tirada da lista.') }
    catch (e) { toast.erro(e); setExcluindo(false) }
  }
  const [lote, setLote] = useState(t.lote ?? '')
  const [narr, setNarr] = useState<string | null>(null)
  const rodando = t.estado === 'na_fila' || t.estado === 'gerando'
  const usar = async () => {
    if (!t.arquivo) return
    try { const r = await apiVoz.usarComoNarracao(t.arquivo, lote || undefined); setNarr(r.como); await copiar(r.caminho); toast.ok('Caminho do arquivo copiado.') }
    catch (e) { toast.erro(e) }
  }
  return (
    <div className="rounded-xl border border-linha bg-painel2/60 p-3.5">
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-texto3">
        <span className="font-medium text-texto2">{t.perfil_nome}</span>·<span>{ROTULO_MOTOR[t.motor] ?? t.motor}{t.via ? ` (${t.via === 'chave' ? 'chave' : 'login'})` : ''}</span>·
        <span>{dataHora(t.criado)}</span>
        {t.estado === 'pronto' && <Selo cor="verde" icone={Check} className="ml-auto">Pronta</Selo>}
        {t.estado === 'erro' && <Selo cor="vermelho" className="ml-auto">Falhou</Selo>}
        {t.estado === 'cancelado' && <Selo className="ml-auto">Cancelada</Selo>}
      </div>
      <p className="mt-1.5 line-clamp-2 text-[13px] leading-5 text-texto">“{t.texto}”</p>
      {rodando && (
        <div className="mt-2">
          <div className="mb-1 flex items-center justify-between gap-2 text-[12px] text-texto2">
            <span>{t.mensagem}</span>
            <Botao tam="sm" variante="fantasma" icone={X} onClick={() => apiVoz.cancelar(t.id).catch(toast.erro)}>Cancelar</Botao>
          </div>
          <Barra valor={t.progresso} indeterminada={t.estado === 'na_fila'} />
        </div>
      )}
      {t.erro && <Aviso tipo="erro" className="mt-2">{t.erro}</Aviso>}
      {(t.estado === 'erro' || t.estado === 'cancelado') && (
        <Botao tam="sm" variante="fantasma" icone={Trash2} carregando={excluindo} onClick={excluir} className="mt-2">Tirar da lista</Botao>
      )}
      {t.estado === 'pronto' && (
        <>
          {t.licenca?.aviso && (
            <Aviso tipo="erro" className="mt-2" titulo="Não use em vídeo monetizado">{t.licenca.aviso} Licença: {t.licenca.texto}.</Aviso>
          )}
          {t.conferencia?.aviso && (
            <Aviso tipo="alerta" className="mt-2" titulo="A voz pulou ou acrescentou palavras: ouça antes de usar"
              acao={refazer && <Botao tam="sm" icone={RefreshCw} onClick={() => refazer(t)}>Gerar de novo</Botao>}>
              {t.conferencia.faltou.length > 0 && <>Faltou: <b className="text-texto">“{t.conferencia.faltou.join('”, “')}”</b>. </>}
              {t.conferencia.sobrou.length > 0 && <>Sobrou: <b className="text-texto">“{t.conferencia.sobrou.join('”, “')}”</b>. </>}
              Gerar de novo faz outra leitura do mesmo texto.
            </Aviso>
          )}
          {t.conferencia && !t.conferencia.aviso && (
            <p className="mt-2 flex items-center gap-1.5 text-[12px] text-sucesso"><Check className="h-3.5 w-3.5" />O app ouviu a fala e confere com o texto.</p>
          )}
          {t.url && !excluindo && <audio src={t.url} controls preload="metadata" className="mt-2 h-8 w-full" />}
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {t.arquivo && <Botao tam="sm" icone={FolderOpen} onClick={() => apiVoz.mostrar(t.arquivo!).catch(toast.erro)}>Mostrar na pasta</Botao>}
            {t.arquivo && <Botao tam="sm" variante="fantasma" icone={Copy} onClick={async () => { if (await copiar(t.arquivo!)) toast.ok('Caminho copiado.') }}>Copiar caminho</Botao>}
            <Selecao className="w-[200px]" aria-label="Lote para a narração" value={lote} onChange={(e) => setLote(e.target.value)}>
              <option value="">Sem lote (só o arquivo)</option>
              {lotes.map((l) => <option key={l.id} value={l.id}>{l.nome}</option>)}
            </Selecao>
            <Botao tam="sm" variante="suave" icone={Wand2} onClick={usar}>Usar como narração</Botao>
            <Botao tam="sm" variante="fantasma" icone={Trash2} carregando={excluindo} onClick={excluir} className="ml-auto">Excluir</Botao>
          </div>
          {narr && <p className="mt-2 text-[12px] leading-[18px] text-texto2">{narr}</p>}
        </>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ página
export default function Voz() {
  useTrilha([{ rotulo: 'Extras' }, { rotulo: 'Clonar voz' }])
  const toast = useToast()
  const confirmar = useConfirmar()
  const canais = useCanais()
  const motorista = recursosDo(canais.canalDe()).motorista
  const { dados, setDados, erro, carregando, recarregar } = useDados(apiVoz.tela, [],
    (d) => (d?.motor.instalacao.rodando || d?.voicestudio_app?.instalacao.rodando || d?.voicestudio_app?.iniciando || d?.motor.motores.some((m) => m.exemplo_estado === 'gerando') || d?.tarefas.some((t) => t.estado === 'na_fila' || t.estado === 'gerando') || d?.perfis.some((p) => p.transcrevendo) ? 1500 : 0))
  const { dados: lotes } = useDados(() => api.lotes().catch(() => [] as LoteResumo[]), [])
  const [provedor, setProvedor] = useState<Provedor>('local')
  const [perfil, setPerfil] = useState('')
  const mudouPerfil = (n: PerfilVoz) => setDados((d) => d && { ...d, perfis: d.perfis.map((x) => (x.id === n.id ? n : x)) })
  const naEleven = useCriarNaEleven(dados?.perfis.find((p) => p.id === perfil), mudouPerfil)
  const [texto, setTexto] = useState('')
  const [vel, setVel] = useState(100)
  const [formato, setFormato] = useState<Formato>('m4a')
  const [destino, setDestino] = useState('downloads')
  const [est, setEst] = useState<Estimativa | null>(null)
  const [gerando, setGerando] = useState(false)
  const [novaAberta, setNovaAberta] = useState(false)
  const [verRegistro, setVerRegistro] = useState(false)
  const [todasFalas, setTodasFalas] = useState(false)
  const [motoresVS, setMotoresVS] = useState<MotorVoiceStudio[] | null>(null)
  const iniciou = useRef(false)

  useEffect(() => {
    if (!dados || iniciou.current) return
    iniciou.current = true
    setProvedor(dados.preferencias.provedor)
    setFormato(dados.preferencias.formato)
    setVel(Math.round(dados.preferencias.velocidade * 100))
    setPerfil(dados.perfis[0]?.id ?? '')
    setNovaAberta(dados.perfis.length === 0)
  }, [dados])

  const motorUsado = dados?.motor.motores.find((m) => m.instalado && m.id === dados.preferencias.motor) ?? dados?.motor.motores.find((m) => m.instalado)
  useEffect(() => {
    if (!texto.trim()) { setEst(null); return }
    const t = setTimeout(() => apiVoz.estimar(provedor, provedor === 'voicestudio' ? (dados?.voicestudio.motor ?? '') : motorUsado?.id ?? 'chatterbox', texto).then(setEst).catch(() => setEst(null)), 350)
    return () => clearTimeout(t)
  }, [texto, provedor, motorUsado?.id, dados?.voicestudio.motor])

  if (!dados) {
    return (
      <Pagina titulo="Clonar voz">
        {carregando ? <div className="space-y-3"><Esqueleto className="h-24" /><Esqueleto className="h-64" /></div>
          : <ErroCarregar erro={erro} tentar={recarregar} />}
      </Pagina>
    )
  }
  const el = dados.elevenlabs
  const perfilSel = dados.perfis.find((p) => p.id === perfil)
  const vsEst = dados.voicestudio
  const pronto = provedor === 'local' ? !!motorUsado : provedor === 'voicestudio' ? vsEst.configurado
    : (el.tem_chave || el.logado) && !!perfilSel?.elevenlabs
  const faltaCriar = provedor === 'elevenlabs' && (el.tem_chave || el.logado) && !!perfilSel && !perfilSel.elevenlabs
  const motivo = !perfilSel ? 'Crie ou escolha uma voz.'
    : faltaCriar ? `Falta criar a voz “${perfilSel.nome}” na ElevenLabs (só na primeira vez).` : !texto.trim() ? 'Escreva o texto.'
    : provedor === 'local' && !motorUsado ? 'Instale um modelo de voz (ao lado).'
    : provedor === 'voicestudio' && !vsEst.configurado ? 'Instale o VoiceStudio (ao lado) ou conecte um que já esteja aberto.'
    : provedor === 'elevenlabs' && !(el.tem_chave || el.logado) ? 'Entre com a ElevenLabs ou cole sua chave (ao lado).' : null


  const mudarProvedor = (p: Provedor) => { setProvedor(p); apiVoz.preferencias({ provedor: p }).catch(() => {}) }
  const gerar = async (confirmado = false, cienteLicenca = false) => {
    if (!perfilSel) return
    setGerando(true)
    try {
      const t = await apiVoz.gerar({ perfil: perfilSel.id, texto, provedor, motor: motorUsado?.id, formato, velocidade: vel / 100, destino, confirmado,
        ...(provedor === 'voicestudio' ? { motor_vs: vsEst.motor || undefined, ciente_licenca: cienteLicenca } : {}) })
      setDados((d) => d && { ...d, tarefas: [t, ...d.tarefas] })
      recarregar()
      toast.ok(provedor === 'local' ? 'Gerando no seu PC. Pode continuar usando o app.' : provedor === 'voicestudio' ? 'Gerando no VoiceStudio.' : 'Gerando na ElevenLabs.')
    } catch (e) {
      const m = e instanceof Error ? e.message : String(e)
      const status = (e as { status?: number })?.status
      if (provedor === 'elevenlabs' && /Confirme para continuar/.test(m) && !confirmado) {
        if (await confirmar({ titulo: 'Gastar créditos da ElevenLabs?', texto: m.replace(' Confirme para continuar.', ''), confirmar: 'Gerar mesmo assim' })) {
          setGerando(false)
          return gerar(true)
        }
      } else if (provedor === 'voicestudio' && status === 428 && !cienteLicenca) {
        if (await confirmar({ titulo: 'Modelo sem licença comercial', focoCancelar: true, confirmar: 'Entendi: não vou usar em vídeo monetizado',
          texto: <div className="space-y-2"><p>{m.replace(' Confirme para continuar.', '')}</p><p>Use esta fala só em rascunho ou vídeo sem monetização. O aviso fica anotado no histórico.</p></div> })) {
          setGerando(false)
          return gerar(confirmado, true)
        }
      } else toast.erro(e)
    } finally { setGerando(false) }
  }

  const refazer = async (t: TarefaVoz) => {
    try {
      const n = await apiVoz.gerar({ perfil: t.perfil, texto: t.texto, provedor: t.provedor, motor: t.provedor === 'local' ? t.motor : undefined,
        ...(t.provedor === 'voicestudio' ? { motor_vs: t.motor, ciente_licenca: true } : {}),
        formato: t.formato, velocidade: t.velocidade, destino: t.lote ? `lote:${t.lote}` : 'downloads', confirmado: true,
        semente: (t.semente || 7) + 1 + Math.floor(Math.random() * 1000) })
      setDados((d) => d && { ...d, tarefas: [n, ...d.tarefas] })
      recarregar()
    } catch (e) { toast.erro(e) }
  }
  const escolherMotor = (id: MotorVoz['id']) => {
    setDados((d) => d && { ...d, preferencias: { ...d.preferencias, motor: id } })
    apiVoz.preferencias({ motor: id }).catch(toast.erro)
  }
  const instalados = dados.motor.motores.filter((m) => m.instalado)
  const precisaTexto = provedor === 'local' && !!motorUsado?.precisa_texto_ref
  const inst = dados.motor.instalacao

  return (
    <Pagina titulo="Clonar voz" larga
      descricao="Gere narração a partir de um texto, com a sua própria voz: para consertar uma palavra errada, dizer de novo uma frase ou narrar um vlog sem gravar.">
      <AvisoIA frase={dados.aviso_descricao} />

      <div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1fr)_420px]">
        <div className="space-y-5">
          {/* 1. vozes */}
          <Cartao className="p-5">
            <TituloSecao icone={AudioLines} titulo="1. Sua voz"
              descricao="Uma gravação curta da pessoa (10 a 30 s). Fica só neste PC."
              acao={!novaAberta && <Botao tam="sm" icone={Plus} onClick={() => setNovaAberta(true)}>Nova voz</Botao>} />
            {novaAberta && (
              <div className="mb-4 rounded-xl border border-linha2 p-4">
                <NovaVoz consentimento={dados.consentimento} limites={dados.limites}
                  fechar={dados.perfis.length ? () => setNovaAberta(false) : undefined}
                  criada={(p) => { setDados((d) => d && { ...d, perfis: [p, ...d.perfis] }); setPerfil(p.id); setNovaAberta(false); recarregar() }} />
              </div>
            )}
            {dados.perfis.length === 0 && !novaAberta
              ? <Vazio icone={Mic} titulo="Nenhuma voz ainda" texto="Grave ou envie 10 a 30 s da sua voz para começar." />
              : (
                <div className="grid gap-3 lg:grid-cols-2">
                  {dados.perfis.map((p) => (
                    <CartaoPerfil key={p.id} p={p} provedor={provedor} precisaTexto={precisaTexto} eleven={el}
                      mudou={mudouPerfil}
                      apagado={() => { setDados((d) => d && { ...d, perfis: d.perfis.filter((x) => x.id !== p.id) }); if (perfil === p.id) setPerfil(''); recarregar() }} />
                  ))}
                </div>
              )}
          </Cartao>

          {/* 2. texto */}
          <Cartao className="p-5">
            <TituloSecao icone={Wand2} titulo="2. O que a voz vai falar"
              descricao="Escreva do jeito que se fala. Números por extenso ficam mais naturais (“trezentos e quarenta reais”)." />
            <div className="grid gap-4 md:grid-cols-[220px_minmax(0,1fr)]">
              <Campo rotulo="Voz" htmlFor="voz-perfil">
                <Selecao id="voz-perfil" value={perfil} onChange={(e) => setPerfil(e.target.value)}>
                  {!dados.perfis.length && <option value="">Nenhuma voz</option>}
                  {dados.perfis.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
                </Selecao>
              </Campo>
              <Campo rotulo="Destino" htmlFor="voz-destino" ajuda={destino === 'downloads' ? 'Pasta de downloads do app › “Voz clonada”.' : 'Dentro do lote (pasta voz_ia). O aviso de IA entra na descrição do lote.'}>
                <Selecao id="voz-destino" value={destino} onChange={(e) => setDestino(e.target.value)}>
                  <option value="downloads">Pasta de downloads</option>
                  {(lotes ?? []).map((l) => <option key={l.id} value={`lote:${l.id}`}>Lote: {l.nome}</option>)}
                </Selecao>
              </Campo>
            </div>
            {provedor === 'local' && instalados.length > 1 && motorUsado && (
              <Campo className="mt-4" rotulo="Modelo desta fala">
                <Segmentado valor={motorUsado.id} mudar={escolherMotor} opcoes={instalados.map((m) => ({ valor: m.id, rotulo: m.nome }))} />
              </Campo>
            )}
            <Campo className="mt-4" rotulo={<span className="flex justify-between"><span>Texto</span><span className={cx('num font-normal', texto.length > dados.limites.texto ? 'text-erro' : 'text-texto3')}>{texto.length.toLocaleString('pt-BR')} / {dados.limites.texto.toLocaleString('pt-BR')}</span></span>} htmlFor="voz-texto">
              <textarea id="voz-texto" className="campo min-h-[140px] py-2.5 leading-6" maxLength={dados.limites.texto + 500}
                placeholder={motorista ? 'Fala rapaziada! Hoje rodei oitenta e seis quilômetros em cinco horas e fiz trezentos e quarenta reais…' : 'Oi, gente! Hoje eu vou mostrar como ficou o resultado depois de três semanas de trabalho…'}
                value={texto} onChange={(e) => setTexto(e.target.value)} />
            </Campo>
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <Deslizante rotulo="Velocidade da fala" valor={vel} mudar={setVel} min={Math.round(dados.limites.vel_min * 100)} max={Math.round(dados.limites.vel_max * 100)} passo={5} />
              <Campo rotulo="Formato">
                <Segmentado valor={formato} mudar={setFormato} opcoes={[{ valor: 'm4a', rotulo: 'M4A (menor)' }, { valor: 'wav', rotulo: 'WAV (sem perda)' }]} />
              </Campo>
            </div>
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-linha pt-4">
              <div className="text-[13px] text-texto2">
                {est ? (
                  <>~{minutos(est.fala_s)} de fala
                    {est.tempo_s != null && <> · leva ~{minutos(est.tempo_s)} no seu PC</>}
                    {est.creditos != null && <> · <span className={cx(est.confirmar && 'text-atencao')}>~{est.creditos.toLocaleString('pt-BR')} créditos da ElevenLabs</span></>}
                    {provedor === 'voicestudio' && est.licenca && <> · <span className={cx(est.comercial !== true && 'text-atencao')}>licença do modelo: {est.licenca}</span></>}
                  </>
                ) : motivo}
                {est && motivo && <span className="ml-2 text-atencao">{motivo}</span>}
              </div>
              {faltaCriar ? (
                <Botao variante="primario" tam="lg" icone={Cloud} carregando={naEleven.criando} onClick={naEleven.criar}>Criar a voz na ElevenLabs</Botao>
              ) : (
                <Botao variante="primario" tam="lg" icone={AudioLines} carregando={gerando} disabled={!!motivo || !pronto || texto.length > dados.limites.texto} onClick={() => gerar()}>
                  Gerar fala {provedor === 'local' ? 'no meu PC' : provedor === 'voicestudio' ? 'no VoiceStudio' : 'na ElevenLabs'}
                </Botao>
              )}
            </div>
          </Cartao>

          {/* 3. resultados */}
          {dados.tarefas.length > 0 && (
            <Cartao className="p-5">
              <TituloSecao icone={FileAudio} titulo="3. Falas geradas" descricao="Ouça, mostre na pasta ou use como narração de um lote." />
              <div className="space-y-3">{dados.tarefas.slice(0, todasFalas ? undefined : 5).map((t) => <CartaoTarefa key={t.id} t={t} lotes={lotes ?? []} refazer={refazer}
                aoExcluir={() => { setDados((d) => d && { ...d, tarefas: d.tarefas.filter((x) => x.id !== t.id) }); recarregar() }} />)}</div>
              {dados.tarefas.length > 5 && !todasFalas && (
                <Botao tam="sm" variante="fantasma" className="mt-3" onClick={() => setTodasFalas(true)}>Ver mais {dados.tarefas.length - 5}</Botao>
              )}
            </Cartao>
          )}
        </div>

        {/* onde gerar */}
        <div className="space-y-5">
          <Cartao className="p-5">
            <TituloSecao icone={provedor === 'elevenlabs' ? Cloud : Cpu} titulo="Onde gerar" />
            <Segmentado className="mb-4 w-full" valor={provedor} mudar={mudarProvedor}
              opcoes={[{ valor: 'local', rotulo: 'No meu PC (grátis)', icone: Cpu }, { valor: 'voicestudio', rotulo: 'VoiceStudio (app grátis à parte)', icone: PlugZap },
                { valor: 'elevenlabs', rotulo: 'ElevenLabs (pago, sua chave)', icone: Cloud }]} />
            {provedor === 'local' ? (
              <div className="space-y-3">
                <p className="text-[13px] leading-5 text-texto2">Modelo aberto que roda no processador, sem internet depois de instalado. É mais lento que a ElevenLabs, mas não gasta nada.</p>
                {dados.motor.motores.map((m) => (
                  <CartaoMotor key={m.id} m={m} livre={dados.motor.livre_gb} recarregar={recarregar}
                    instalando={inst.rodando && inst.motor === m.id} progresso={inst.progresso} etapa={inst.etapa}
                    erro={inst.motor === m.id ? inst.erro : null} />
                ))}
                <p className="text-[12px] leading-[18px] text-texto3">Pode instalar um ou os dois. Com os dois, você escolhe qual usar em cada fala (em “2. O que a voz vai falar”).</p>
              </div>
            ) : provedor === 'voicestudio' ? (
              <ContaVoiceStudio est={vsEst} app={dados.voicestudio_app} motores={motoresVS} setMotores={setMotoresVS} recarregar={recarregar}
                mudou={(e) => setDados((d) => d && { ...d, voicestudio: { ...d.voicestudio, ...e } })} />
            ) : (
              <ContaElevenLabs est={el} mudou={(e) => setDados((d) => d && { ...d, elevenlabs: { ...d.elevenlabs, ...e } })} />
            )}
          </Cartao>

          <Cartao className="p-5">
            <TituloSecao icone={History} titulo="Histórico" descricao="Tudo o que foi gerado com voz clonada neste PC (texto e data), para conferir depois."
              acao={<Botao tam="sm" variante="fantasma" onClick={() => setVerRegistro((v) => !v)}>{verRegistro ? 'Esconder' : 'Ver'}</Botao>} />
            {verRegistro && <Registro />}
          </Cartao>

          <Aviso tipo="info" icone={AlertTriangle} titulo="Use com responsabilidade">
            Só clone a sua voz ou a de quem autorizou por escrito. Nunca use para enganar alguém, se passar por outra pessoa ou fingir que alguém disse algo.
          </Aviso>
        </div>
      </div>
    </Pagina>
  )
}

function Registro() {
  const { dados, erro, recarregar } = useDados(apiVoz.registro, [])
  if (erro) return <ErroCarregar erro={erro} tentar={recarregar} compacto />
  if (!dados) return <Esqueleto className="h-20" />
  const itens = dados.filter((r) => r.acao === 'gerado' || r.acao === 'perfil_criado')
  if (!itens.length) return <p className="text-[13px] text-texto3">Nada gerado ainda.</p>
  return (
    <ul className="max-h-[360px] space-y-2 overflow-y-auto pr-1">
      {itens.slice(0, 100).map((r, i) => (
        <li key={i} className="rounded-lg border border-linha bg-painel2/50 px-3 py-2 text-[12px] leading-[18px]">
          <div className="text-texto3">{r.em} · {r.acao === 'gerado' ? `${r.nome} · ${ROTULO_MOTOR[r.motor ?? ''] ?? r.motor}${r.caracteres ? ` · ${plural(r.caracteres, 'letra', 'letras')}` : ''}` : `voz “${r.nome}” criada com autorização`}</div>
          {r.texto && <div className="mt-0.5 line-clamp-2 text-texto2">“{r.texto}”</div>}
        </li>
      ))}
    </ul>
  )
}
