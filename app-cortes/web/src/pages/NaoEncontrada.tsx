import { Compass } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTrilha } from '../components/Layout'
import { Pagina, Vazio } from '../components/ui'

export default function NaoEncontrada() {
  useTrilha([{ rotulo: 'Página não encontrada' }])
  return (
    <Pagina titulo="Página não encontrada">
      <Vazio icone={Compass} titulo="Esse endereço não existe no app"
        texto="Talvez o lote tenha sido apagado ou o link esteja incompleto."
        acao={<Link to="/estudio" className="text-primario-claro hover:underline">Voltar para o Estúdio</Link>} />
    </Pagina>
  )
}
