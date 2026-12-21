import { Link } from 'react-router-dom'
import { Pagina } from '../components/ui'
import { useTrilha } from '../components/Layout'
import { apiDestaq } from '../api/destaq'
import { useDados } from '../lib/hooks'

export default function DestaqCut() {
  useTrilha([{ rotulo: 'Criar' }, { rotulo: 'Destaq Cut' }])
  const { dados } = useDados(apiDestaq.listar)
  return <Pagina titulo="Destaq Cut">{dados?.projetos.map((p) => <Link key={p.id} to={`/destaq-cut/${encodeURIComponent(p.id)}`} className="cartao block p-4">{p.nome}</Link>)}</Pagina>
}
