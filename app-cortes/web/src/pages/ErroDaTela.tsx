// Uma tela quebrou ao desenhar: diz isso em português e dá saída, em vez da página técnica do roteador.
import { useEffect } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { useLocation, useNavigate, useRouteError } from 'react-router-dom'
import { Botao, Vazio } from '../components/ui'

export default function ErroDaTela() {
  const erro = useRouteError()
  const nav = useNavigate()
  const doDestaq = useLocation().pathname.startsWith('/destaq-cut/')
  useEffect(() => { console.error('Erro ao desenhar a tela:', erro) }, [erro])
  return (
    <div className="flex h-full items-center justify-center p-4">
      <Vazio icone={AlertTriangle} titulo="Esta tela teve um problema" className="w-full max-w-[520px]"
        texto="O que você já fez está guardado. Tente abrir de novo; se continuar, feche e abra o app."
        acao={(
          <div className="flex flex-wrap justify-center gap-2">
            <Botao variante="primario" tam="lg" icone={RotateCcw} onClick={() => window.location.reload()}>Tentar de novo</Botao>
            <Botao tam="lg" onClick={() => nav(doDestaq ? '/destaq-cut' : '/')}>{doDestaq ? 'Voltar aos projetos' : 'Voltar ao começo'}</Botao>
          </div>
        )} />
    </div>
  )
}
