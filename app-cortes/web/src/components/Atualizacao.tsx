import { temMudancaSemSalvar } from '../lib/sairSemSalvar'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpCircle, Download } from 'lucide-react'
import { api, ErroApi } from '../api/client'
import { apiPC } from '../api/pc'
import type { Atualizacao } from '../api/types'
import { useApp } from '../lib/contexto'
import { useFora } from '../lib/hooks'
import { cx } from '../lib/formato'
import { useToast } from './Toast'
import { mostrarAtualizando } from './TelaAtualizando'
import { Botao, Modal, useConfirmar } from './ui'
import { compararVersao } from './ModalNovidades'

/** 1.7.0: a versão que troca o nome do app (Estúdio de Cortes → Destaq) e o ícone. */
const VERSAO_NOME_NOVO = '1.7.0'
/** Aviso para quem vai passar de antes da 1.7.0 para a 1.7.0 ou depois ("versão antiga" = 0.0.0 também conta).
 *  RESERVA: quem está na 1.6.3 (ou antes) roda o código da 1.6.3, que não tem esta função; o que essa pessoa vê ao
 *  atualizar são as "novidades" do versao.json REMOTO (por isso a primeira novidade da 1.7.0 tem que falar do nome
 *  Destaq; tests/unit/test_170_destaq.py confere). Isto só vale para quem sair da 1.7.0+ para uma versão futura
 *  que volte a trocar nome/ícone, ou para testar a lógica no ?cenario=nome-novo. */
export function avisoNomeNovo(atual?: string | null, nova?: string | null): string | null {
  if (!nova || compararVersao(nova, VERSAO_NOME_NOVO) < 0) return null
  if (atual && compararVersao(atual, VERSAO_NOME_NOVO) >= 0) return null
  return 'Na próxima abertura o nome e o ícone mudam para Destaq.'
}

const CHAVE_DISPENSADA = 'atualizacao-dispensada'
const hoje = () => new Date().toISOString().slice(0, 10)

/** "Atualizar agora": confirma, manda instalar e avisa. Usado no chip do cabeçalho e em Configurações. */
export function useInstalarAtualizacao() {
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atividade } = useApp()
  const [instalando, setInstalando] = useState(false)
  // 1.6.2: com trabalho rodando o botão continua valendo (ele pergunta "Atualizar quando terminar?")
  const ocupado = !!atividade?.trabalhos.length

  async function instalar(versao: string | null | undefined, atual?: string | null): Promise<boolean> {
    if (!versao) return false
    const nome = avisoNomeNovo(atual, versao)
    const ok = await confirmar({
      titulo: `Atualizar para a versão ${versao}?`,
      texto: `O app fecha, baixa a versão nova, instala e abre de novo sozinho (leva de 1 a 5 minutos). Seus lotes, vídeos, regras e configurações continuam como estão. ${temMudancaSemSalvar() ? 'Você tem mudanças que ainda não salvou: elas se perdem, salve antes. ' : ''}Se algo der errado, ele volta para a versão atual.${nome ? ` ${nome}` : ''}`,
      confirmar: 'Atualizar agora',
    })
    if (!ok) return false
    setInstalando(true)
    try {
      await api.instalarAtualizacao()
      mostrarAtualizando({ versao, atual })
      return true
    } catch (e) {
      setInstalando(false)
      // 1.6.2: vídeo, análise ou fila da noite no meio: nunca troca o programa agora; oferece esperar
      if (e instanceof ErroApi && e.status === 409 && /quando terminar/i.test(e.message)) {
        const esperar = await confirmar({
          titulo: 'Atualizar quando terminar?',
          texto: `${e.message.replace(/\s*Atualizar quando terminar\?\s*$/i, '')} O app espera terminar e atualiza sozinho (fecha e abre de novo). Nada que está rodando é interrompido.`,
          confirmar: 'Atualizar quando terminar', cancelar: 'Agora não',
        })
        if (!esperar) return false
        try {
          await apiPC.atualizarQuandoTerminar()
          toast.ok('Combinado: o app atualiza sozinho quando terminar o que está rodando.')
          mostrarAtualizando({ versao, atual, esperando: true })
          return true
        } catch (e2) {
          toast.erro(e2)
          return false
        }
      }
      toast.erro(e)
      return false
    }
  }
  return { instalar, instalando, ocupado }
}

/** Chip discreto no cabeçalho quando sai versão nova; ao clicar, mostra o que mudou com "Atualizar agora" e "Lembrar depois".
 *  Também avisa (uma vez) o resultado de uma atualização que acabou de acontecer. */
export function ChipAtualizacao() {
  const toast = useToast()
  const [info, setInfo] = useState<Atualizacao | null>(null)
  const [aberto, setAberto] = useState(false)
  const ref = useFora<HTMLDivElement>(aberto, () => setAberto(false))
  const { instalar, instalando, ocupado } = useInstalarAtualizacao()

  const [destaque, setDestaque] = useState(false)
  useEffect(() => {
    let vivo = true
    let primeira = true
    // 1.6.2.2: confere logo ao abrir, a cada 2 min e quando a janela volta a ficar ativa (o servidor guarda 2 min)
    const conferir = () => api.atualizacao().then((a) => {
      if (!vivo) return
      let dispensada = ''
      try { dispensada = localStorage.getItem(CHAVE_DISPENSADA) ?? '' } catch { /* sem armazenamento */ }
      const nova = a.ha_nova && a.disponivel ? a : null
      setInfo(nova)
      // aviso no meio da tela; se outra janela estiver aberta (ex.: Novidades), espera a próxima conferência
      if (nova && dispensada !== `${nova.disponivel}|${hoje()}` && !document.querySelector('[role="dialog"]')) setDestaque(true)
      const u = a.ultima
      if (primeira && u && Date.now() / 1000 - u.quando < 3600) {      // acabou de atualizar: avisa uma vez
        const chave = `aviso-atualizacao-${u.quando}`
        let visto = false
        try { visto = !!localStorage.getItem(chave); localStorage.setItem(chave, '1') } catch { /* sem armazenamento */ }
        if (!visto) {
          if (u.ok) toast.ok(`Destaq atualizado para a versão ${u.para}.`)
          else toast.erro(`A atualização não deu certo: ${u.erro}`)
        }
      }
      primeira = false
    }).catch(() => {})
    conferir()
    const t = setInterval(conferir, 120000)
    const aoVoltar = () => { if (document.visibilityState === 'visible') conferir() }
    window.addEventListener('focus', aoVoltar)
    document.addEventListener('visibilitychange', aoVoltar)
    return () => { vivo = false; clearInterval(t); window.removeEventListener('focus', aoVoltar); document.removeEventListener('visibilitychange', aoVoltar) }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  if (!info?.disponivel) return null
  const versao = info.disponivel
  const nomeNovo = avisoNomeNovo(info.atual, versao)

  /** "Depois": o aviso do meio da tela some até amanhã; o selo do topo continua (a versão nova não fica escondida). */
  function lembrarDepois() {
    try { localStorage.setItem(CHAVE_DISPENSADA, `${versao}|${hoje()}`) } catch { /* sem armazenamento */ }
    setAberto(false)
    setDestaque(false)
  }

  return (
    <>
    <Modal aberto={destaque && !aberto} fechar={lembrarDepois} titulo={`Saiu a versão ${versao} do Destaq`} largura="max-w-lg">
      <p className="text-[13px] leading-5 text-texto2">Você está na <span className="num">{info.atual}</span>. Atualizar leva poucos minutos; seus lotes, vídeos e ajustes continuam iguais.</p>
      {nomeNovo && <p className="mt-3 rounded-lg border border-info/30 bg-info/10 px-3 py-2 text-[13px] font-medium leading-5 text-texto">{nomeNovo}</p>}
      {!!info.novidades?.length && (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-[13px] leading-5 text-texto2">
          {info.novidades.slice(0, 6).map((n) => <li key={n}>{n}</li>)}
        </ul>
      )}
      {ocupado && <p className="mt-3 text-[12px] leading-[18px] text-texto2">Tem coisa sendo processada agora: o app pergunta se atualiza quando terminar (nada é interrompido).</p>}
      <div className="mt-5 flex justify-end gap-2">
        <Botao variante="fantasma" onClick={lembrarDepois}>Depois</Botao>
        <Botao variante="primario" icone={Download} carregando={instalando}
          onClick={async () => { if (await instalar(versao, info.atual)) setDestaque(false) }}>Atualizar agora</Botao>
      </div>
    </Modal>
    <div ref={ref} className="relative">
      <button type="button" onClick={() => setAberto(!aberto)} aria-expanded={aberto} aria-haspopup="dialog"
        title="Saiu uma versão nova do Destaq (ainda não instalada). Clique para ver o que mudou."
        className={cx('flex h-8 items-center gap-1.5 rounded-full border px-3 text-[13px] font-medium transition-colors',
          aberto ? 'border-info/50 bg-info/15 text-texto' : 'border-info/30 bg-info/10 text-texto2 hover:border-info/50 hover:text-texto')}>
        <ArrowUpCircle className="h-4 w-4 text-info" />
        <span className="max-[1399px]:sr-only">Nova versão <span className="num">{versao}</span></span>
      </button>
      {aberto && (
        <div role="dialog" aria-label={`Versão ${versao} disponível`}
          className="absolute right-0 top-10 z-50 w-[380px] animate-entra overflow-hidden rounded-2xl border border-linha2 bg-painel shadow-flutua">
          <div className="border-b border-linha px-4 py-3">
            <div className="text-[14px] font-semibold">Versão <span className="num">{versao}</span> disponível</div>
            <div className="mt-0.5 text-[12px] text-texto3">
              Você está na <span className="num">{info.atual}</span>{info.data ? ` · lançada em ${info.data.split('-').reverse().join('/')}` : ''}
            </div>
            {nomeNovo && <div className="mt-1.5 text-[12px] font-medium leading-[18px] text-texto">{nomeNovo}</div>}
          </div>
          {!!info.novidades?.length && (
            <div className="px-4 py-3">
              <div className="text-[12px] font-semibold text-texto3">O que mudou</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-5 text-[13px] leading-5 text-texto2">
                {info.novidades.slice(0, 5).map((n) => <li key={n}>{n}</li>)}
              </ul>
            </div>
          )}
          {ocupado && (
            <p className="mx-4 mb-1 text-[12px] leading-[18px] text-texto2">Tem coisa sendo processada agora: o app pergunta se atualiza quando terminar (nada é interrompido).</p>
          )}
          <div className="flex items-center justify-between gap-2 border-t border-linha px-4 py-3">
            <Link to="/configuracoes?aba=sistema#atualizacoes" onClick={() => setAberto(false)}
              className="inline-flex h-8 items-center whitespace-nowrap rounded-md text-[13px] text-texto2 hover:text-texto hover:underline">Mais detalhes</Link>
            <div className="flex gap-2">
              <Botao tam="sm" variante="fantasma" onClick={lembrarDepois}>Lembrar depois</Botao>
              <Botao tam="sm" variante="primario" icone={Download} carregando={instalando}
                onClick={async () => { if (await instalar(versao, info.atual)) setAberto(false) }}>Atualizar agora</Botao>
            </div>
          </div>
        </div>
      )}
    </div>
    </>
  )
}
