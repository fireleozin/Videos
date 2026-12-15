// 1.6.1: componente da Microsoft (Visual C++ Redistributable). Usado pelos modelos de voz, pela transcrição
// (ctranslate2) e pelo detector de placas (onnxruntime). Confirmação compartilhada (tela Voz e tela Hoje) e o aviso do Hoje.
import { useState } from 'react'
import { AlertTriangle, Download } from 'lucide-react'
import { apiVoz } from '../api/voz'
import { MOCK } from '../api/client'
import { useToast } from './Toast'
import { Aviso, Botao, useConfirmar } from './ui'
import { useDados } from '../lib/hooks'

/** Se faltar o Visual C++ da Microsoft, explica, pede confirmação e instala. false = a pessoa não aceitou.
 *  para "voz": antes de instalar um modelo de voz (sem ele o modelo não é instalado). */
export async function garantirVcRedist(confirmar: ReturnType<typeof useConfirmar>, toast: ReturnType<typeof useToast>,
  para: 'voz' | 'geral' = 'voz'): Promise<boolean> {
  let e = await apiVoz.vcredist()
  if (!e.falta) return true
  const ok = await confirmar({
    titulo: 'Falta um componente do Windows',
    confirmar: `Instalar o componente (~${e.tamanho_mb} MB)`,
    texto: (
      <div className="space-y-2">
        <p>{para === 'voz' ? 'Os modelos de voz no PC precisam' : 'A transcrição (ouvir os vídeos), o detector de placas e os modelos de voz precisam'} do <b className="text-texto">Visual C++ Redistributable</b>, um componente pequeno e oficial da Microsoft (~{e.tamanho_mb} MB) que este PC ainda não tem.</p>
        <p>Ele fica no <b className="text-texto">disco C:</b> do Windows, porque o Windows só instala esse componente lá. É o único item fora da pasta do app.</p>
        <p>O app baixa direto da Microsoft, confere a assinatura digital e instala. Se aparecer uma janela do Windows pedindo permissão, é só aceitar.</p>
      </div>
    ),
  })
  if (!ok) {
    toast.info(para === 'voz'
      ? (e.sem_ele || 'O modelo de voz não foi instalado: sem o componente da Microsoft ele não funciona neste PC.')
      : 'Sem o componente da Microsoft, a transcrição e o detector de placas podem não funcionar neste PC. Dá para instalar depois pela tela Hoje.')
    return false
  }
  e = await apiVoz.instalarVcRedist()
  toast.info('Instalando o componente da Microsoft. Se aparecer uma janela do Windows pedindo permissão, aceite.')
  const inicio = Date.now()
  while (e.rodando && Date.now() - inicio < 16 * 60 * 1000) {
    await new Promise((r) => setTimeout(r, 1500))
    e = await apiVoz.vcredist()
  }
  if (e.rodando) throw new Error('O componente da Microsoft ainda está instalando. Espere um pouco e clique em Instalar de novo.')
  if (e.erro) throw new Error(e.erro)
  toast.ok(e.reiniciar ? 'Componente da Microsoft instalado. O Windows recomenda reiniciar o PC quando der; pode continuar usando agora.'
    : 'Componente da Microsoft instalado.')
  return true
}

/** Tela Hoje: só no Windows e só quando falta o componente. */
export function CartaoVcRedist() {
  const { dados, recarregar } = useDados(() => (MOCK ? Promise.resolve(undefined) : apiVoz.vcredist().catch(() => undefined)), [], 120000)
  const confirmar = useConfirmar()
  const toast = useToast()
  const [instalando, setInstalando] = useState(false)
  if (!dados || !dados.windows || !dados.falta) return null
  async function instalar() {
    setInstalando(true)
    try {
      await garantirVcRedist(confirmar, toast, 'geral')
    } catch (e) {
      toast.erro(e)
    } finally {
      setInstalando(false)
      recarregar()
    }
  }
  return (
    <Aviso tipo="alerta" icone={AlertTriangle} titulo="Falta um componente do Windows"
      acao={<Botao tam="sm" variante="primario" icone={Download} carregando={instalando || dados.rodando} onClick={instalar}>Instalar</Botao>}>
      A transcrição (ouvir os vídeos), o detector de placas e os modelos de voz precisam do “Visual C++” da Microsoft
      (~{dados.tamanho_mb} MB, oficial e grátis). Este PC ainda não tem. Clique em Instalar: o app explica antes de baixar.
    </Aviso>
  )
}
