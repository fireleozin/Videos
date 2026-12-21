import { useEditor } from './editor'
export function Previa() { const { relogio } = useEditor(); return <div className="dc-tela flex min-h-0 flex-1 items-center justify-center p-2 max-[999px]:flex-none max-[999px]:p-0"><button type="button" className="dc-quadro rounded-lg bg-painel2" onClick={() => relogio.alternar()}>Prévia</button></div> }
