// Rotas do editor do corte (1.6.0). No modo de demonstração (?mock=1) quem responde é o mockEditor.ts.
import { MOCK, pedir } from './client'
import type { EfeitoPronto, EstadoPlacasIA, Onda, ProcuraPlacas, RespostaMeusTrechos, VistaGoPro, VistasLote } from './tiposEditor'
import type { Trecho } from './types'

const id = encodeURIComponent

export const apiEditor = {
  onda: (lote: string, video: string, ini: number, fim: number, barras = 320) =>
    pedir<Onda>('GET', `/api/lotes/${id(lote)}/onda/${id(video)}?ini=${ini.toFixed(2)}&fim=${fim.toFixed(2)}&barras=${barras}`),
  efeitos: () => pedir<{ efeitos: EfeitoPronto[]; baixados: number }>('GET', '/api/editor/efeitos'),
  vistas: (lote: string) => pedir<VistasLote>('GET', `/api/lotes/${id(lote)}/vistas`),
  salvarVistas: (lote: string, vistas: Partial<Record<'estrada' | 'interior', VistaGoPro | null>>) =>
    pedir<{ vistas: VistasLote['vistas'] }>('PUT', `/api/lotes/${id(lote)}/vistas`, vistas),
  placasIA: () => pedir<EstadoPlacasIA>('GET', '/api/placas_ia'),
  baixarPlacasIA: (variante: 'n' | 's') => pedir<EstadoPlacasIA>('POST', '/api/placas_ia/baixar', { variante, aceito: true }),
  ligarPlacasIA: (ligado: boolean) => pedir<EstadoPlacasIA>('PUT', '/api/placas_ia', { ligado }),
  apagarPlacasIA: () => pedir<EstadoPlacasIA>('DELETE', '/api/placas_ia'),
  /** começa a procura de placas (em segundo plano); clicar de novo não começa outra */
  procurarPlacas: (lote: string, corte: string) => pedir<ProcuraPlacas>('POST', `/api/lotes/${id(lote)}/placas/${id(corte)}`),
  procuraPlacas: (lote: string, corte: string) => pedir<ProcuraPlacas>('GET', `/api/lotes/${id(lote)}/placas/${id(corte)}`),
  meusTrechos: (lote: string, corpo: { trechos: Trecho[]; titulo_gancho?: string; tirar_pausas?: boolean }) =>
    pedir<RespostaMeusTrechos>('POST', `/api/lotes/${id(lote)}/meus_trechos`, corpo),
}

/** Quadro grande (para desenhar o desfoque e o recorte da vista). No modo de demonstração, um desenho. */
export function urlQuadro(lote: string, video: string, t: number, largura = 960): string {
  if (!MOCK) return `/api/lotes/${id(lote)}/quadro?video=${id(video)}&t=${t.toFixed(1)}&largura=${largura}`
  return quadroDeExemplo(video, t)
}

/** Desenho 16:9 de exemplo (estrada ou interior do carro, com uma placa), só para o modo de demonstração. */
function quadroDeExemplo(video: string, t: number): string {
  const interior = (Number(video.replace(/\D/g, '')) || 1) % 2 === 0
  const mexe = Math.round((t * 7) % 40)
  const svg = interior
    ? `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><rect width="960" height="540" fill="#1d2029"/><rect x="0" y="0" width="960" height="210" fill="#3a4a63"/><rect x="40" y="30" width="880" height="170" rx="30" fill="#7fa3c9" opacity=".55"/><path d="M0 540 L0 330 Q480 250 960 330 L960 540Z" fill="#2b2f3a"/><rect x="380" y="250" width="200" height="120" rx="12" fill="#0d1016" stroke="#444a58" stroke-width="4"/><rect x="392" y="262" width="176" height="96" rx="6" fill="#1f8f5f"/><text x="480" y="300" fill="#fff" font-family="Arial" font-size="20" text-anchor="middle">R$ 23,40</text><text x="480" y="330" fill="#dfffe9" font-family="Arial" font-size="15" text-anchor="middle">Aceitar corrida</text><circle cx="${250 + mexe}" cy="300" r="70" fill="#c99a7b"/><rect x="${170 + mexe}" y="370" width="160" height="170" rx="40" fill="#24476b"/><circle cx="${720 - mexe}" cy="320" r="62" fill="#a87a5d"/><rect x="${650 - mexe}" y="384" width="150" height="160" rx="40" fill="#6b2430"/></svg>`
    : `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><defs><linearGradient id="c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2c4d7a"/><stop offset="1" stop-color="#e8a76a"/></linearGradient></defs><rect width="960" height="260" fill="url(#c)"/><rect y="260" width="960" height="280" fill="#3b3d42"/><path d="M450 260 L510 260 L860 540 L100 540Z" fill="#2c2e33"/><path d="M480 268 L480 540" stroke="#ffd34d" stroke-width="8" stroke-dasharray="30 26"/><rect x="${330 + mexe}" y="250" width="300" height="140" rx="18" fill="#9aa3ad"/><rect x="${350 + mexe}" y="262" width="260" height="58" rx="10" fill="#3d4a5c"/><rect x="${430 + mexe}" y="338" width="100" height="32" rx="4" fill="#f4f4f4"/><rect x="${430 + mexe}" y="338" width="100" height="7" fill="#1f3f8f"/><text x="${480 + mexe}" y="366" fill="#111" font-family="Arial" font-weight="700" font-size="18" text-anchor="middle">BRA2E19</text><path d="M0 540 L0 450 Q480 400 960 450 L960 540Z" fill="#101114"/><rect x="380" y="470" width="200" height="50" rx="10" fill="#1a1c22"/></svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}
