import { Botao } from '../../components/ui'
import { useEditor } from './editor'
export function BotaoGerar() { const { largura } = useEditor(); return <Botao variante="primario" tam="sm" className={largura === 'celular' ? 'h-11' : undefined}>{largura === 'celular' ? 'Gerar' : 'Gerar vídeo'}</Botao> }
