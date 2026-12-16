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
import { Botao, useConfirmar } from './ui'

const CHAVE_DISPENSADA = 'atualizacao-dispensada'

/** "Atualizar agora": confirma, manda instalar e avisa. Usado no chip do cabeçalho e em Configurações. */
export function useInstalarAtualizacao() {
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atividade } = useApp()
  const [instalando, setInstalando] = useState(false)
  // 1.6.2: com trabalho rodando o botão continua valendo (ele pergunta "Atualizar quando terminar?")
  const ocupado = !!atividade?.trabalhos.length

  async function instalar(versao: string | null | undefined): Promise<boolean> {
    if (!versao) return false
    const ok = await confirmar({
      titulo: `Atualizar para a versão ${versao}?`,
      texto: 'O app fecha, baixa a versão nova, instala e abre de novo sozinho (leva de 1 a 5 minutos). Seus lotes, vídeos, regras e configurações continuam como estão. Se algo der errado, ele volta para a versão atual.',
      confirmar: 'Atualizar agora',
    })
    if (!ok) return false
    setInstalando(true)
    try {
      await api.instalarAtualizacao()
      toast.info('Atualizando… o app vai fechar e abrir de novo sozinho em alguns minutos.')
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

  useEffect(() => {
    let vivo = true
    api.atualizacao().then((a) => {
      if (!vivo) return
      let dispensada = ''
      try { dispensada = localStorage.getItem(CHAVE_DISPENSADA) ?? '' } catch { /* sem armazenamento */ }
      if (a.ha_nova && a.disponivel && a.disponivel !== dispensada) setInfo(a)
      const u = a.ultima
      if (u && Date.now() / 1000 - u.quando < 3600) {      // acabou de atualizar: avisa uma vez
        const chave = `aviso-atualizacao-${u.quando}`
        let visto = false
        try { visto = !!localStorage.getItem(chave); localStorage.setItem(chave, '1') } catch { /* sem armazenamento */ }
        if (!visto) {
          if (u.ok) toast.ok(`Estúdio atualizado para a versão ${u.para}.`)
          else toast.erro(`A atualização não deu certo: ${u.erro}`)
        }
      }
    }).catch(() => {})
    return () => { vivo = false }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  if (!info?.disponivel) return null
  const versao = info.disponivel

  function lembrarDepois() {
    try { localStorage.setItem(CHAVE_DISPENSADA, versao) } catch { /* sem armazenamento */ }
    setAberto(false)
    setInfo(null)
  }

  return (
    <div ref={ref} className="relative">
      <button type="button" onClick={() => setAberto(!aberto)} aria-expanded={aberto} aria-haspopup="dialog"
        title="Saiu uma versão nova do Estúdio (ainda não instalada). Clique para ver o que mudou."
        className={cx('flex h-8 items-center gap-1.5 rounded-full border px-3 text-[13px] font-medium transition-colors',
          aberto ? 'border-info/50 bg-info/15 text-texto' : 'border-info/30 bg-info/10 text-texto2 hover:border-info/50 hover:text-texto')}>
        <ArrowUpCircle className="h-4 w-4 text-info" />
        <span className="max-[1279px]:sr-only">Nova versão <span className="num">{versao}</span></span>
      </button>
      {aberto && (
        <div role="dialog" aria-label={`Versão ${versao} disponível`}
          className="absolute right-0 top-10 z-50 w-[380px] animate-entra overflow-hidden rounded-2xl border border-linha2 bg-painel shadow-flutua">
          <div className="border-b border-linha px-4 py-3">
            <div className="text-[14px] font-semibold">Versão <span className="num">{versao}</span> disponível</div>
            <div className="mt-0.5 text-[12px] text-texto3">
              Você está na <span className="num">{info.atual}</span>{info.data ? ` · lançada em ${info.data.split('-').reverse().join('/')}` : ''}
            </div>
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
                onClick={async () => { if (await instalar(versao)) setAberto(false) }}>Atualizar agora</Botao>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
