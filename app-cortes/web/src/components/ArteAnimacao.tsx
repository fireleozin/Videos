import type { IdAnimacao } from '../api/efeitosProntos'
import { cx } from '../lib/formato'

/** Desenho da animação do app (o mesmo traço do vídeo: amarelo #FFE14D, verde #3EE58A, vermelho #FF3B5C), num
 *  quadro 9:16 escuro. Mexe de leve (SMIL) para dar a ideia do movimento; a prévia de verdade é o vídeo gerado. */
export function ArteAnimacao({ id, className, valor = 'R$ 340', animar = true, alvo, cortar }:
  { id: IdAnimacao; className?: string; valor?: string; animar?: boolean; alvo?: { x_pct: number; y_pct: number }; cortar?: boolean }) {
  const ax = ((alvo?.x_pct ?? 50) / 100) * 90
  const ay = ((alvo?.y_pct ?? 55) / 100) * 160
  return (
    <svg viewBox="0 0 90 160" preserveAspectRatio={cortar ? 'xMidYMid slice' : 'xMidYMid meet'} className={cx('block', className)} aria-hidden data-desenho="video">
      <defs>
        <linearGradient id={`fundo-${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#27314f" /><stop offset="1" stopColor="#0b0c12" />
        </linearGradient>
      </defs>
      <rect width="90" height="160" fill={`url(#fundo-${id})`} />
      {/* silhueta de pessoa (só referência de lugar) */}
      <circle cx="45" cy="64" r="15" fill="#ffffff" opacity=".07" />
      <path d="M17 118 Q45 86 73 118 L73 160 L17 160 Z" fill="#ffffff" opacity=".06" />
      {id === 'contador_rs' && (
        <g>
          <rect x="17" y="35" width="56" height="17" rx="5" fill="#141615" stroke="#3EE58A" strokeOpacity=".5" strokeWidth=".6" />
          <text x="45" y="47.5" textAnchor="middle" fontSize="9.5" fontWeight="900" fill="#3EE58A" fontFamily="Inter, sans-serif">{valor}</text>
          {animar && <animateTransform attributeName="transform" type="translate" values="0 3;0 0;0 0" dur="2.4s" repeatCount="indefinite" />}
        </g>
      )}
      {id === 'seta' && (
        <g transform={`translate(${ax} ${ay}) rotate(${ax > 45 ? -32 : 32})`}>
          <g>
            <path d="M-5 -33 L5 -33 L5 -14 L12 -14 L0 0 L-12 -14 L-5 -14 Z" fill="#FFE14D" stroke="#000" strokeWidth="1.2" strokeLinejoin="round" />
            {animar && <animateTransform attributeName="transform" type="translate" values="0 -6;0 0;0 -6" dur=".64s" repeatCount="indefinite" />}
          </g>
        </g>
      )}
      {id === 'circulo' && (
        <circle cx={ax} cy={ay} r="16" fill="none" stroke="#FFE14D" strokeWidth="2.4">
          {animar && <animate attributeName="r" values="11;17;16;17.5;16" dur="2s" repeatCount="indefinite" />}
        </circle>
      )}
      {id === 'curte_segue' && (
        <g>
          <rect x="11" y="86" width="35" height="13" rx="4" fill="#fff" />
          <path d="M17.5 95.5 c-3 -2 -4 -3.4 -4 -5 c0 -1.4 1 -2.3 2.2 -2.3 c0.8 0 1.5 0.5 1.8 1.2 c0.3 -0.7 1 -1.2 1.8 -1.2 c1.2 0 2.2 0.9 2.2 2.3 c0 1.6 -1 3 -4 5 z" fill="#FF3B5C" />
          <text x="34" y="95.2" textAnchor="middle" fontSize="6" fontWeight="900" fill="#111" fontFamily="Inter, sans-serif">CURTE</text>
          <rect x="48.5" y="86" width="30" height="13" rx="4" fill="#FF3B5C" />
          <text x="63.5" y="95.2" textAnchor="middle" fontSize="6" fontWeight="900" fill="#fff" fontFamily="Inter, sans-serif">+ SEGUE</text>
        </g>
      )}
      {id === 'sininho' && (
        <g>
          <g>
            <path d="M45 26 c2 0 3 1 3 2.6 c5.5 1.5 8.6 6.4 8.6 12.6 l0 5.4 c0 2.6 1.6 4.4 3.6 5.6 l0 2 l-30.4 0 l0 -2 c2 -1.2 3.6 -3 3.6 -5.6 l0 -5.4 c0 -6.2 3.1 -11.1 8.6 -12.6 c0 -1.6 1 -2.6 3 -2.6 z M42 55.4 c0 4 6 4 6 0 z"
              fill="#FFE14D" stroke="#000" strokeWidth="1.2" strokeLinejoin="round" />
            {animar && <animateTransform attributeName="transform" type="rotate" values="0 45 26;14 45 26;-12 45 26;8 45 26;0 45 26;0 45 26" dur="1.8s" repeatCount="indefinite" />}
          </g>
          <rect x="21" y="61" width="48" height="10" rx="3.5" fill="#141615" opacity=".85" />
          <text x="45" y="68" textAnchor="middle" fontSize="4.8" fontWeight="900" fill="#fff" fontFamily="Inter, sans-serif">ATIVA O SININHO</text>
        </g>
      )}
      {id === 'moldura_rec' && (
        <g stroke="#fff" strokeOpacity=".85" strokeWidth="1.6" fill="none">
          <path d="M8 30 L8 22 L16 22" /><path d="M74 22 L82 22 L82 30" /><path d="M8 128 L8 136 L16 136" /><path d="M74 136 L82 136 L82 128" />
          <circle cx="14" cy="28" r="1.9" fill="#FF3B5C" stroke="none">
            {animar && <animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.6;.6;1" dur="1s" repeatCount="indefinite" />}
          </circle>
          <text x="18" y="29.8" fontSize="5" fontWeight="900" fill="#fff" stroke="none" fontFamily="Inter, sans-serif">REC</text>
          <text x="77" y="29.8" textAnchor="end" fontSize="5" fontWeight="900" fill="#fff" stroke="none" fontFamily="Inter, sans-serif">00:00:07</text>
        </g>
      )}
    </svg>
  )
}
