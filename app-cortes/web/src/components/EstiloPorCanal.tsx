import type { Canal } from '../api/types'
import { Selecao, useConfirmar } from './ui'

/** P12 (1.4.1): de qual canal é o estilo que está na tela. Canal sem estilo próprio usa o geral (o de antes). */
export function SeletorCanalEstilo({ canais, valor, mudar, proprio, geral, pendente, voltarAoGeral }:
  { canais: Canal[]; valor: string; mudar: (c: string) => void; proprio: boolean; geral?: boolean; pendente: boolean; voltarAoGeral: () => void }) {
  const confirmar = useConfirmar()
  return (
    <div className="flex flex-col items-start gap-0.5">
      <div className="flex items-center gap-2">
        <label className="text-[13px] text-texto2" htmlFor="canal-estilo">Estilo do canal</label>
        <Selecao id="canal-estilo" className="w-[220px]" aria-describedby="canal-estilo-ajuda" value={valor} onChange={async (e) => {
          const novo = e.target.value
          if (pendente && !(await confirmar({ titulo: 'Trocar de canal sem salvar?', texto: 'As mudanças neste estilo ainda não foram salvas e vão se perder.', confirmar: 'Trocar sem salvar', perigo: true }))) return
          mudar(novo)
        }}>
          {canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
        </Selecao>
      </div>
      {/* a explicação fica à vista (não só no "title") */}
      <p id="canal-estilo-ajuda" className="flex min-h-7 flex-wrap items-center gap-x-1 text-[12px] leading-4 text-texto3">
        {geral ? 'Estilo geral: vale também para os canais que não têm estilo próprio.'
          : proprio ? (
            <>Este canal tem estilo próprio.
              <button type="button" onClick={async () => {
                if (await confirmar({ titulo: 'Usar o estilo geral neste canal?', texto: 'O estilo próprio deste canal é apagado e ele volta a seguir o estilo geral (o dos outros canais sem estilo próprio).', confirmar: 'Usar o geral' })) voltarAoGeral()
              }} className="h-7 rounded-lg px-1.5 font-medium text-texto2 underline-offset-2 hover:bg-painel2 hover:text-texto hover:underline">Voltar ao estilo geral</button>
            </>
          ) : 'Segue o estilo geral. Ao salvar, este canal passa a ter estilo próprio; os outros não mudam.'}
      </p>
    </div>
  )
}
