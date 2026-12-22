import { useEffect, useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { api } from '../api/client'
import { avisarCanaisMudaram, useApp } from '../lib/contexto'
import { LogoDestaq } from './LogoDestaq'
import { useToast } from './Toast'
import { Botao, Modal } from './ui'

/** 1.7.4 (M5): o que já vem ligado num canal novo (boas-vindas e Novo canal). */
export const AVISO_NOMES = 'Só o nome de outras pessoas já sai com bipe (desligue se você faz entrevista).'

/** 1.7.2: primeira abertura de uma instalação nova (sem lotes, só o "Meu canal" de fábrica). Duas perguntas e pronto
 *  (1.7.4: sem a escolha de tipo; o canal começa neutro): o nome do canal e o nome da pessoa (fica liberado no bipe de nomes, senão o próprio nome sai com bipe).
 *  Dá para pular: tudo isso continua em Configurações › Canal. */
export function BoasVindas() {
  const toast = useToast()
  const { sistema } = useApp()
  const [aberto, setAberto] = useState(false)
  const [nome, setNome] = useState('')
  const [seu, setSeu] = useState('')
  const [salvando, setSalvando] = useState(false)

  useEffect(() => {
    if (!sistema?.versao_instalada) return            // PC antigo: nunca
    let vivo = true
    api.boasVindas().then((r) => { if (vivo && r.mostrar) setAberto(true) }).catch(() => undefined)
    return () => { vivo = false }
  }, [sistema?.versao_instalada])

  async function pular() {
    setAberto(false)
    try { await api.responderBoasVindas({ pular: true }) } catch { /* pergunta de novo na próxima abertura */ }
  }
  async function salvar() {
    if (!nome.trim()) return
    setSalvando(true)
    try {
      await api.responderBoasVindas({ nome_canal: nome.trim(), seu_nome: seu.trim() || undefined })
      toast.ok(`Pronto! “${nome.trim()}” está configurado. O resto fica em Configurações › Canal.`)
      avisarCanaisMudaram()
      setAberto(false)
    } catch (e) { toast.erro(e) } finally { setSalvando(false) }
  }

  return (
    <Modal aberto={aberto} fechar={pular} soNoBotao titulo="Vamos começar" largura="max-w-xl"
      rodape={<>
        <Botao variante="fantasma" onClick={pular}>Pular por agora</Botao>
        <Botao variante="primario" icone={ArrowRight} carregando={salvando} disabled={!nome.trim()} onClick={salvar}>Começar</Botao>
      </>}>
      <div className="-mt-1 mb-4 flex items-center gap-3">
        <LogoDestaq className="h-7 w-auto" />
        <p className="text-[14px] leading-[21px] text-texto2">Duas perguntas para o app já sair com a cara do seu canal.</p>
      </div>
      <label className="rotulo" htmlFor="bv-nome">Nome do canal</label>
      <input id="bv-nome" className="campo" value={nome} maxLength={60} autoFocus placeholder="Ex.: Receitas da Ana"
        onChange={(e) => setNome(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void salvar() }} />
      <label className="rotulo mt-4" htmlFor="bv-seu-nome">Como você se chama? <span className="font-normal text-texto3">(opcional)</span></label>
      <input id="bv-seu-nome" className="campo max-w-xs" value={seu} maxLength={60} placeholder="Ex.: Ana" autoComplete="given-name"
        onChange={(e) => setSeu(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void salvar() }} />
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Escreva o seu nome para ele nunca sair com bipe.</p>
      {/* 1.7.4 (M5): é a única coisa que já vem ligada; quem faz entrevista precisa saber */}
      <div className="mt-4 rounded-xl bg-painel2/60 px-3.5 py-2.5 text-[13px] leading-[19px] text-texto2">
        <p className="font-medium text-texto">{AVISO_NOMES}</p>
        <p className="mt-1">Bipe no palavrão, placas de carro e rostos de outras pessoas começam desligados. Tudo isso fica em Configurações › Canal › Privacidade.</p>
      </div>
    </Modal>
  )
}
