import { ShieldCheck } from 'lucide-react'
import { Selo } from '../../components/ui'
import { useEditor } from './editor'
export function FaixaEstado() { return null }
export function TelaSumiu() { return <p className="p-6 text-texto2">Este projeto não existe mais.</p> }
export function SeloProtecoes() {
  const { protecoes } = useEditor()
  return protecoes.some((p) => p.ligada) ? <Selo icone={ShieldCheck} className="h-6">Proteções ligadas</Selo> : null
}
