// Configurações › Sistema e atualizações › Cores do app: o fundo (escuro, claro ou igual ao Windows) e a cor dos botões.
// As amostras são o próprio app em miniatura: um pedaço da tela com data-tema e data-fundo, desenhado com as cores de verdade.
import { useRef } from 'react'
import type { ReactNode } from 'react'
import { Check } from 'lucide-react'
import type { Config } from '../api/types'
import { cx } from '../lib/formato'
import { useNovo } from '../lib/guardado'
import { setasRadio } from '../lib/teclado'
import { FUNDO_PADRAO, TEMAS, TEMA_PADRAO, aplicarFundo, aplicarTema, segurarCores, useCores } from '../lib/tema'
import type { Fundo, FundoNaTela, Tema } from '../lib/tema'
import { SeloNovo } from './Dica'

type Chave = 'tema_interface' | 'fundo_interface'

/** O app em miniatura: menu, cartão com duas linhas de texto e o botão cheio. */
function Amostra({ tema, fundo, className }: { tema: Tema; fundo: FundoNaTela; className?: string }) {
  return (
    <span aria-hidden data-tema={tema} data-fundo={fundo} className={cx('flex gap-1.5 bg-fundo p-2', className)}>
      <span className="flex w-7 shrink-0 flex-col gap-1 pt-0.5">
        <span className="h-1.5 rounded-full bg-primario-claro" />
        <span className="h-1 rounded-full bg-texto3/50" />
        <span className="h-1 rounded-full bg-texto3/50" />
      </span>
      <span className="flex min-w-0 flex-1 flex-col rounded-md border border-linha bg-painel p-1.5">
        <span className="h-1.5 w-3/5 rounded-full bg-texto" />
        <span className="mt-1 h-1 w-2/5 rounded-full bg-texto3/70" />
        <span className="ml-auto mt-auto h-3 w-9 rounded-[4px] bg-primario shadow-fio" />
      </span>
    </span>
  )
}

function Opcao({ ativo, escolher, teclas, amostra, nome, padrao, children }: {
  ativo: boolean; escolher: () => void; teclas: (e: React.KeyboardEvent) => void; amostra: ReactNode; nome: string; padrao?: boolean; children: ReactNode
}) {
  return (
    <button type="button" role="radio" aria-checked={ativo} tabIndex={ativo ? 0 : -1} onClick={escolher} onKeyDown={teclas}
      className={cx('relative flex flex-col rounded-xl border p-2.5 text-left transition-colors',
        ativo ? 'border-primario-borda bg-primario-fundo shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha bg-painel2/50 hover:border-linha2')}>
      <span className="relative block h-[76px] overflow-hidden rounded-lg border border-linha2">{amostra}</span>
      <span className="mt-2 flex items-center gap-1.5 text-[14px] font-medium">
        {nome}
        {padrao && <span className="text-[12px] font-normal text-texto3">padrão</span>}
        {ativo && <span className="ml-auto flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primario"><Check className="h-3 w-3 text-primario-texto" strokeWidth={3} aria-hidden /></span>}
      </span>
      <span className="mt-0.5 block text-[12px] leading-[17px] text-texto3">{children}</span>
    </button>
  )
}

export function CoresDoApp({ salvar }: {
  /** grava na configuração na hora; false = o motor recusou (aí as cores voltam) */
  salvar: <K extends Chave>(k: K, v: Config[K]) => Promise<boolean>
}) {
  const { tema, fundo, naTela, windows } = useCores()
  const novo = useNovo('fundo-claro')
  // a tela muda no clique; a gravação vai uma por vez, na ordem (as setas do teclado passam rápido pelas opções)
  const fila = useRef(Promise.resolve())
  const faltam = useRef(0)
  const gravado = useRef({ tema, fundo })
  function gravar(k: Chave, v: Tema | Fundo) {
    const soltar = segurarCores()
    faltam.current++
    fila.current = fila.current.then(async () => {
      const ok = await salvar(k, v as Config[Chave]).catch(() => false)
      faltam.current--
      if (ok) gravado.current = k === 'tema_interface' ? { ...gravado.current, tema: v as Tema } : { ...gravado.current, fundo: v as Fundo }
      else if (!faltam.current) { aplicarTema(gravado.current.tema); aplicarFundo(gravado.current.fundo) }
      soltar()
    })
  }
  const mudarTema = (v: Tema) => { if (v !== tema) { aplicarTema(v); gravar('tema_interface', v) } }
  const mudarFundo = (v: Fundo) => { novo.usar(); if (v !== fundo) { aplicarFundo(v); gravar('fundo_interface', v) } }

  const fundos: { id: Fundo; nome: string; amostra: ReactNode; texto: string }[] = [
    { id: 'escuro', nome: 'Escuro', texto: 'Fundo preto e letra clara.', amostra: <Amostra tema={tema} fundo="escuro" className="h-full" /> },
    { id: 'claro', nome: 'Claro', texto: 'Fundo branco e letra escura.', amostra: <Amostra tema={tema} fundo="claro" className="h-full" /> },
    { id: 'windows', nome: 'Igual ao Windows', texto: `Muda junto com ele. Agora: ${windows}.`, amostra: (
      <>
        <Amostra tema={tema} fundo="claro" className="h-full" />
        <Amostra tema={tema} fundo="escuro" className="absolute inset-0 [clip-path:polygon(58%_0,100%_0,100%_100%,42%_100%)]" />
      </>
    ) },
  ]
  return (
    <div className="space-y-6">
      <div>
        <h3 id="cores-fundo" className="mb-2.5 flex items-center gap-2 text-[14px] font-semibold text-texto">Fundo<SeloNovo mostrar={novo.mostrar} /></h3>
        <div role="radiogroup" aria-labelledby="cores-fundo" className="grid grid-cols-3 gap-3">
          {fundos.map((x) => (
            <Opcao key={x.id} nome={x.nome} ativo={x.id === fundo} padrao={x.id === FUNDO_PADRAO} amostra={x.amostra} escolher={() => mudarFundo(x.id)}
              teclas={(e) => setasRadio(e, fundos.map((y) => y.id), fundo, mudarFundo)}>{x.texto}</Opcao>
          ))}
        </div>
      </div>
      <div>
        <h3 id="cores-tema" className="mb-2.5 text-[14px] font-semibold text-texto">Cor dos botões</h3>
        <div role="radiogroup" aria-labelledby="cores-tema" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {TEMAS.map((x) => (
            <Opcao key={x.id} nome={x.nome} ativo={x.id === tema} padrao={x.id === TEMA_PADRAO} amostra={<Amostra tema={x.id} fundo={naTela} className="h-full" />}
              escolher={() => mudarTema(x.id)} teclas={(e) => setasRadio(e, TEMAS.map((y) => y.id), tema, mudarTema)}>{x.texto}</Opcao>
          ))}
        </div>
      </div>
    </div>
  )
}
