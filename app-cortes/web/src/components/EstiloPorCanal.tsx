import type { Canal } from '../api/types'
import { Selecao, useConfirmar } from './ui'

/** P12 (1.4.1): de qual canal é o estilo que está na tela. Canal sem estilo próprio usa o geral (o de antes). */
export function SeletorCanalEstilo({ canais, valor, mudar, proprio, geral, pendente, voltarAoGeral }:
  { canais: Canal[]; valor: string; mudar: (c: string) => void; proprio: boolean; geral?: boolean; pendente: boolean; voltarAoGeral: () => void }) {
  const confirmar = useConfirmar()
  return (
    <div className="flex items-center gap-2">
      <label className="text-[13px] text-texto2" htmlFor="canal-estilo">Estilo do canal</label>
      <Selecao id="canal-estilo" className="w-[220px]" value={valor} onChange={async (e) => {
        const novo = e.target.value
        if (pendente && !(await confirmar({ titulo: 'Trocar de canal sem salvar?', texto: 'As mudanças neste estilo ainda não foram salvas e vão se perder.', confirmar: 'Trocar sem salvar', perigo: true }))) return
        mudar(novo)
      }}>
        {canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
      </Selecao>
      {geral ? (
        <span className="text-[12px] text-texto3" title="O canal padrão define o estilo geral: vale também para os canais sem estilo próprio">Estilo geral</span>
      ) : proprio ? (
        <button type="button" onClick={async () => {
          if (await confirmar({ titulo: 'Usar o estilo geral neste canal?', texto: 'O estilo próprio deste canal é apagado e ele volta a seguir o estilo geral (o dos outros canais sem estilo próprio).', confirmar: 'Usar o geral' })) voltarAoGeral()
        }} className="h-8 rounded-lg px-2 text-[12px] text-texto2 hover:bg-painel2 hover:text-texto" title="Este canal tem estilo próprio">Estilo próprio · usar o geral</button>
      ) : (
        <span className="text-[12px] text-texto3" title="Ao salvar, este canal passa a ter o próprio estilo; os outros não mudam">Usa o estilo geral</span>
      )}
    </div>
  )
}
