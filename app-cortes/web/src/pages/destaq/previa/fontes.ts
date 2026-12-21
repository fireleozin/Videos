// Fontes citadas no .ass -> arquivos de app-cortes/fontes, servidos em /api/fontes.
const ARQUIVOS: Record<string, string> = {
  'anton': 'Anton-Regular.ttf', 'bangers': 'Bangers-Regular.ttf', 'bebas neue': 'BebasNeue-Regular.ttf', 'instrument serif': 'InstrumentSerif-Italic.ttf',
  'inter': 'Inter-Bold.otf', 'inter bold': 'Inter-Bold.otf', 'inter black': 'Inter-Black.otf', 'inter black italic': 'Inter-BlackItalic.otf',
  'montserrat': 'Montserrat-ExtraBold.ttf', 'montserrat extrabold': 'Montserrat-ExtraBold.ttf', 'montserrat black': 'Montserrat-Black.ttf',
  'poppins': 'Poppins-ExtraBold.ttf', 'poppins semibold': 'Poppins-SemiBold.ttf', 'poppins extrabold': 'Poppins-ExtraBold.ttf', 'poppins black': 'Poppins-Black.ttf',
  'tiktok sans': 'TikTokSans-ExtraBold.ttf', 'tiktok sans extrabold': 'TikTokSans-ExtraBold.ttf', 'tiktok sans semibold': 'TikTokSans-SemiBold.ttf',
}
const arquivo = (nome: string) => ARQUIVOS[nome.trim().replace(/^@/, '').replace(/ 36pt/i, '').replace(/ regular$/i, '').toLowerCase()]

/** Endereços das fontes que o .ass usa. Nome desconhecido fica de fora: a libass troca pela que tiver. */
export function fontesDoAss(ass: string): string[] {
  const nomes = new Set<string>()
  for (const m of ass.matchAll(/^Style:\s*[^,]*,([^,]+),/gm)) nomes.add(m[1])
  for (const m of ass.matchAll(/\\fn([^\\}]+)/g)) nomes.add(m[1])
  const arqs = new Set([...nomes].map(arquivo).filter(Boolean))
  if (!arqs.size) arqs.add('Montserrat-ExtraBold.ttf')
  return [...arqs].sort().map((a) => `/api/fontes/${a}`)
}
