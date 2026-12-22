// Lista de atalhos do teclado (tecla ? ou o evento 'destaq:atalhos'). As teclas são as de useAtalhosEditor.
import { useEffect, useState } from 'react'
import { Modal } from '../../components/ui'

const GRUPOS: { nome: string; itens: [string[], string][] }[] = [
  { nome: 'Assistir', itens: [
    [['Espaço'], 'Tocar ou pausar (K também)'], [['J', 'L'], 'Voltar ou avançar 5 segundos'], [['←', '→'], 'Um quadro para trás ou para a frente'],
    [['Shift + ←', 'Shift + →'], 'Um segundo'], [['Home', 'End'], 'Começo e fim do vídeo'], [['F'], 'Esconder e mostrar os painéis'],
  ] },
  { nome: 'Editar', itens: [
    [['S'], 'Dividir o vídeo no ponto em que ele está'], [['Delete'], 'Apagar o que está escolhido'], [['Ctrl + Z'], 'Desfazer'], [['Ctrl + Y'], 'Refazer (Ctrl + Shift + Z também)'],
    [['Ctrl + C', 'Ctrl + V'], 'Copiar o escolhido e pôr onde o vídeo está'], [['Ctrl + D'], 'Copiar logo depois'], [['Ctrl + S'], 'Ver se está tudo salvo (salva sozinho)'],
  ] },
  { nome: 'Item escolhido', itens: [
    [[',', '.'], 'Empurrar 0,1 segundo (com Shift, 1 segundo)'], [['[', ']'], 'Começar ou terminar no ponto em que o vídeo está'], [['Esc'], 'Soltar o item'],
  ] },
  { nome: 'Linha do tempo', itens: [[['+', '−'], 'Aproximar ou afastar'], [['?'], 'Abrir esta lista']] },
]

export function AtalhosAjuda() {
  const [aberto, setAberto] = useState(false)
  useEffect(() => {
    const abrir = () => setAberto(true)
    window.addEventListener('destaq:atalhos', abrir)
    return () => window.removeEventListener('destaq:atalhos', abrir)
  }, [])
  return (
    <Modal aberto={aberto} fechar={() => setAberto(false)} titulo="Atalhos do teclado" largura="max-w-[760px]">
      <div className="gap-x-8 min-[700px]:columns-2">
        {GRUPOS.map((g) => (
          <section key={g.nome} className="mb-5 break-inside-avoid">
            <h4 className="mb-1.5 text-[13px] font-semibold text-texto2">{g.nome}</h4>
            <dl>
              {g.itens.map(([teclas, oque]) => (
                <div key={oque} className="flex items-center gap-3 border-t border-linha py-2">
                  <dt className="flex w-[132px] shrink-0 flex-wrap gap-1">
                    {teclas.map((t) => <kbd key={t} className="num inline-flex h-6 min-w-6 items-center justify-center whitespace-nowrap rounded-md border border-linha2 bg-painel2 px-1.5 font-sans text-[12px] font-medium text-texto">{t}</kbd>)}
                  </dt>
                  <dd className="min-w-0 text-[13px] leading-5 text-texto2">{oque}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </Modal>
  )
}
