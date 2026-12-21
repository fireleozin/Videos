import { useState } from 'react'
import { Check, Facebook, Instagram, Music2, Share2, Youtube } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api } from '../api/client'
import type { Config, Modo } from '../api/types'
import { REDES_CORTES_PADRAO, REDES_EDICAO_PADRAO } from '../lib/contexto'
import { cx } from '../lib/formato'
import { useToast } from './Toast'

export interface InfoRede {
  nome: string
  curto: string
  icone: LucideIcon
  url: string
  estudio: string
  dica: string
}

export const REDES: Record<string, InfoRede> = {
  tiktok: {
    nome: 'TikTok', curto: 'TikTok', icone: Music2, url: 'https://www.tiktok.com/tiktokstudio/upload', estudio: 'Abrir o TikTok Studio',
    dica: 'Tudo vai junto na legenda: use “Copiar tudo”. O título fica na primeira linha.',
  },
  reels: {
    nome: 'Instagram Reels', curto: 'Reels', icone: Instagram, url: 'https://www.instagram.com', estudio: 'Abrir o Instagram',
    dica: 'Tudo vai na legenda: use “Copiar tudo”. Até 30 hashtags.',
  },
  shorts: {
    nome: 'YouTube Shorts', curto: 'Shorts', icone: Youtube, url: 'https://studio.youtube.com', estudio: 'Abrir o YouTube Studio',
    dica: 'O YouTube separa os campos: cole o título em “Título” e a descrição com as hashtags em “Descrição”.',
  },
  facebook: {
    nome: 'Facebook Reels', curto: 'Facebook', icone: Facebook, url: 'https://www.facebook.com', estudio: 'Abrir o Facebook',
    dica: 'Tudo vai na legenda: use “Copiar tudo”.',
  },
  youtube: {
    nome: 'YouTube', curto: 'YouTube', icone: Youtube, url: 'https://studio.youtube.com', estudio: 'Abrir o YouTube Studio',
    dica: 'Cole o título em “Título” e a descrição (com os capítulos) em “Descrição”.',
  },
}

export const infoRede = (r: string): InfoRede =>
  REDES[r] ?? { nome: r, curto: r, icone: Share2, url: '', estudio: '', dica: '' }

/** Redes de um vídeo: as que vieram do motor (postado_em) ou as da configuração. */
export function redesDe(postadoEm: Record<string, boolean> | undefined, modo: Modo | undefined, config?: Config): string[] {
  const k = Object.keys(postadoEm ?? {})
  if (k.length) return k
  if (modo === 'edicao') return config?.redes_edicao?.length ? config.redes_edicao : REDES_EDICAO_PADRAO
  return config?.redes_cortes?.length ? config.redes_cortes : REDES_CORTES_PADRAO
}

/** Marca/desmarca uma rede (otimista; desfaz se o motor recusar). */
export function useMarcarRede() {
  const toast = useToast()
  const [salvando, setSalvando] = useState<string | null>(null)
  async function marcar(lote: string, item: string, atual: Record<string, boolean>, rede: string, v: boolean,
    aplicar: (novo: Record<string, boolean>) => void) {
    setSalvando(rede)
    aplicar({ ...atual, [rede]: v })
    try {
      await api.editarCorte(lote, item, { postado_em: { [rede]: v } })
    } catch (e) {
      aplicar(atual)
      toast.erro(e)
    } finally {
      setSalvando(null)
    }
  }
  return { marcar, salvando }
}

/** Um botão-check por rede: "✓ TikTok". */
export function ChecksRedes({ redes, postadoEm, mudar, salvando, tam = 'md', className }: {
  redes: string[]
  postadoEm: Record<string, boolean>
  mudar: (rede: string, v: boolean) => void
  salvando?: string | null
  tam?: 'sm' | 'md'
  className?: string
}) {
  return (
    <div className={cx('flex flex-wrap gap-1.5', className)} role="group" aria-label="Onde já foi postado">
      {redes.map((r) => {
        const info = infoRede(r)
        const ok = !!postadoEm[r]
        const Icone = info.icone
        return (
          <button key={r} type="button" aria-pressed={ok} disabled={salvando === r}
            onClick={() => mudar(r, !ok)}
            title={ok ? `Postado no ${info.nome}. Clique para desmarcar.` : `Marcar como postado no ${info.nome}`}
            className={cx(
              'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border font-medium transition-colors disabled:opacity-60',
              tam === 'sm' ? 'h-7 px-2.5 text-[12px]' : 'h-8 px-3 text-[13px]',
              ok ? 'border-sucesso/40 bg-sucesso/[0.12] text-sucesso' : 'border-linha bg-painel2 text-texto2 hover:border-linha2 hover:text-texto',
            )}>
            <span className={cx('flex h-4 w-4 shrink-0 items-center justify-center rounded-[5px] border',
              ok ? 'border-sucesso bg-sucesso text-fundo' : 'border-contorno-fino')}>
              {ok ? <Check className="h-3 w-3" strokeWidth={3} /> : null}
            </span>
            <Icone className="h-3.5 w-3.5 shrink-0" />
            {info.curto}
          </button>
        )
      })}
    </div>
  )
}

/** "2 de 4 redes" */
export function resumoPostagem(redes: string[], em: Record<string, boolean>): { feitas: number; total: number } {
  return { feitas: redes.filter((r) => em[r]).length, total: redes.length }
}
