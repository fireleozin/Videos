// Roda DENTRO da página (page.evaluate): mede cada letra, ícone e campo que dá para ver e devolve o que está abaixo do mínimo.
// Letra 4,5:1 (grande, 3:1); ícone e borda de campo 3:1; nada roxo. O fundo é o que está pintado de verdade embaixo daquele
// ponto (elementsFromPoint), somando as transparências. Fica fora: o que está em cima de vídeo ou miniatura, dentro da prévia
// do celular (os "palcos", com data-fundo próprio), nos desenhos de como o vídeo sai (data-desenho="video": amostra de legenda
// e de animação, com as cores do vídeo), desligado, coberto por uma janela ou fora da tela.
export function medirNaPagina(minimoLetra = 4.5) {
  const conta = { letras: 0, icones: 0, campos: 0 }, fora = {}, falhas = new Map(), raiz = document.documentElement
  const pula = (motivo) => { fora[motivo] = (fora[motivo] || 0) + 1 }
  const ler = (s) => {
    const m = /^rgba?\(([^)]+)\)/.exec(s || ''); if (!m) return null
    const n = m[1].split(/[\s,/]+/).filter(Boolean).map(Number); return [n[0], n[1], n[2], n[3] === undefined ? 1 : n[3]]
  }
  const por = (cor, atras) => [0, 1, 2].map((i) => cor[i] * cor[3] + atras[i] * (1 - cor[3])).concat(1)
  const luz = (c) => { const [r, g, b] = c.map((x) => { x /= 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4 }); return .2126 * r + .7152 * g + .0722 * b }
  const contraste = (a, b) => { const [x, y] = [luz(a), luz(b)].sort((p, q) => q - p); return (x + .05) / (y + .05) }
  const estilos = new Map(), forcas = new Map()
  const estilo = (e) => { let s = estilos.get(e); if (!s) estilos.set(e, s = getComputedStyle(e)); return s }
  const forca = (e) => { if (!e || e === raiz) return 1; let f = forcas.get(e); if (f === undefined) forcas.set(e, f = Number(estilo(e).opacity) * forca(e.parentElement)); return f }
  const desligado = (e) => !!e.closest('[disabled],[aria-disabled="true"],fieldset[disabled],[inert]') || !!e.closest('label')?.querySelector(':disabled')
  const noPalco = (e) => e.closest('[data-fundo]') !== raiz || !!e.closest('[data-desenho]')
  const IMAGEM = /^(IMG|VIDEO|CANVAS|IFRAME|EMBED|OBJECT)$/

  /** O que está pintado no ponto: { fundos: [uma ou mais cores possíveis] } ou { motivo } quando não dá para medir. `de` = quem está em cima. */
  function atras(x, y, de) {
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return { motivo: 'fora da tela' }
    const pilha = document.elementsFromPoint(x, y)
    let i = pilha.indexOf(de)
    if (i < 0 && de.tagName === 'svg') i = pilha.indexOf(de.parentElement)      // desenho vazado: vale quem está em volta
    if (i < 0) return { motivo: 'fora da tela' }
    for (const e of pilha.slice(0, i)) {
      if (de.contains(e) || forca(e) < .05) continue
      const c = ler(estilo(e).backgroundColor)
      if (IMAGEM.test(e.tagName) || (c && c[3] * forca(e) > .1)) return { motivo: 'coberto por outra coisa' }
    }
    const camadas = []
    for (const e of pilha.slice(i)) {
      if (IMAGEM.test(e.tagName) || e.tagName === 'image') return { motivo: 'em cima de imagem ou vídeo' }
      const s = estilo(e), f = forca(e)
      if (s.backgroundImage !== 'none') {
        if (/url\(/.test(s.backgroundImage)) return { motivo: 'em cima de imagem ou vídeo' }
        const paradas = (s.backgroundImage.match(/rgba?\([^)]+\)/g) || []).map(ler).map((c) => [...c.slice(0, 3), c[3] * f])
        if (paradas.length) camadas.push(paradas)
      }
      const dentroDeSvg = e.ownerSVGElement && e.tagName !== 'text' && e.tagName !== 'tspan'
      const c = ler(dentroDeSvg ? s.fill : s.backgroundColor)
      if (c && c[3] * f > 0 && (!dentroDeSvg || e !== de)) { camadas.push([[...c.slice(0, 3), c[3] * f]]); if (c[3] * f > .995) break }
    }
    let fundos = [[255, 255, 255, 1]]
    for (const opcoes of camadas.reverse()) fundos = fundos.flatMap((b) => opcoes.map((c) => por(c, b))).slice(0, 64)
    return { fundos }
  }
  const nome = (e) => (e.getAttribute('aria-label') || e.closest('[aria-label]')?.getAttribute('aria-label') || e.textContent || e.className?.baseVal || e.tagName).trim().replace(/\s+/g, ' ').slice(0, 48)
  const hex = (c) => '#' + c.slice(0, 3).map((x) => Math.round(x).toString(16).padStart(2, '0')).join('')
  function falhou(tipo, valor, minimo, texto, cor, fundo) {
    const chave = `${tipo} ${hex(cor)} em ${hex(fundo)}: ${valor.toFixed(2)} (mínimo ${minimo})`
    const f = falhas.get(chave) || { chave, vezes: 0, exemplos: [] }; f.vezes++; if (f.exemplos.length < 3 && !f.exemplos.includes(texto)) f.exemplos.push(texto); falhas.set(chave, f)
  }
  function comparar(tipo, e, corCss, x, y, minimo, texto) {
    const cor = ler(corCss); if (!cor) return false
    const r = atras(x, y, e); if (r.motivo) { pula(r.motivo); return false }
    cor[3] *= forca(e)
    let pior = null
    for (const b of r.fundos) { const c = por(cor, b), v = contraste(c, b); if (!pior || v < pior[0]) pior = [v, c, b] }
    if (pior[0] < minimo - .005) falhou(tipo, pior[0], minimo, texto, pior[1], pior[2])
    return true
  }

  // letras: cada pedaço de texto, num ponto da primeira linha que esteja à vista (texto comprido é cortado pela caixa)
  const andar = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  while (andar.nextNode()) {
    const t = andar.currentNode, e = t.parentElement
    if (!t.textContent.trim() || /^(SCRIPT|STYLE|NOSCRIPT|OPTION|TITLE)$/.test(e.tagName)) continue
    const s = estilo(e), faixa = document.createRange(); faixa.selectNodeContents(t)
    const r = [...faixa.getClientRects()].find((q) => q.width > 1 && q.height > 1)
    if (!r || s.visibility !== 'visible' || forca(e) < .05) continue
    if (desligado(e)) { pula('desligado'); continue }
    if (noPalco(e)) { pula('em cima de imagem ou vídeo'); continue }
    const px = parseFloat(s.fontSize), grande = px >= 24 || (px >= 18.66 && Number(s.fontWeight) >= 700)
    if (/^[\p{Extended_Pictographic}\s\uFE0F\u200D]+$/u.test(t.textContent)) continue      // emoji tem a cor dele
    const y = r.top + r.height / 2, x = [r.left + r.width / 2, r.left + Math.min(4, r.width / 2), r.right - Math.min(4, r.width / 2)].find((q) => document.elementsFromPoint(q, y).includes(e))
    if (x === undefined) { pula('fora da tela'); continue }
    if (comparar('letra', e, e.ownerSVGElement ? s.fill : s.color, x, y, grande ? 3 : minimoLetra, t.textContent.trim().slice(0, 48))) conta.letras++
  }
  // texto digitado e texto de exemplo dos campos
  for (const e of document.querySelectorAll('input:not([type=range]):not([type=checkbox]):not([type=radio]):not([type=file]):not([type=hidden]):not([type=color]),textarea,select')) {
    const r = e.getBoundingClientRect(), s = estilo(e)
    if (r.width < 8 || s.visibility !== 'visible' || forca(e) < .05) continue
    if (desligado(e)) { pula('desligado'); continue }
    const x = r.left + Math.min(20, r.width / 2), y = r.top + Math.min(18, r.height / 2)
    if (e.value && comparar('letra digitada', e, s.color, x, y, 4.5, e.value.slice(0, 48))) conta.letras++
    if (!e.value && e.placeholder && comparar('letra de exemplo', e, getComputedStyle(e, '::placeholder').color, x, y, 4.5, e.placeholder.slice(0, 48))) conta.letras++
    // a borda: a do campo ou a da caixa em volta dele
    let caixa = e; for (let k = 0; k < 3 && caixa && parseFloat(estilo(caixa).borderLeftWidth) < 1; k++) caixa = caixa.parentElement
    if (!caixa || parseFloat(estilo(caixa).borderLeftWidth) < 1) continue
    const q = caixa.getBoundingClientRect(), pai = caixa.parentElement
    if (comparar('borda de campo', pai, estilo(caixa).borderLeftColor, q.left - 1.5, q.top + q.height / 2, 3, nome(e) || e.placeholder)) conta.campos++
  }
  // chaves e caixinhas do app
  for (const e of document.querySelectorAll('[role=switch] > span:first-child,[role=checkbox]')) {
    const r = e.getBoundingClientRect(), s = estilo(e)
    if (r.width < 8 || r.width > 60 || parseFloat(s.borderLeftWidth) < 1 || desligado(e) || noPalco(e) || forca(e) < .05) continue
    if (comparar('borda de chave', e.parentElement, s.borderLeftColor, r.left - 1.5, r.top + r.height / 2, 3, nome(e))) conta.campos++
  }
  // ícones
  for (const e of document.querySelectorAll('svg.lucide, svg[class*="lucide"]')) {
    const r = e.getBoundingClientRect(), s = estilo(e)
    if (r.width < 6 || s.visibility !== 'visible' || forca(e) < .05) continue
    if (desligado(e)) { pula('desligado'); continue }
    if (noPalco(e)) { pula('em cima de imagem ou vídeo'); continue }
    if (comparar('ícone', e, s.stroke !== 'none' ? s.stroke : s.color, r.left + r.width / 2, r.top + r.height / 2, 3, nome(e.parentElement))) conta.icones++
  }
  // roxo: em qualquer cor pintada, menos nas que são do vídeo (style com cor própria)
  for (const e of document.querySelectorAll('body *')) {
    if (noPalco(e)) continue
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || forca(e) < .05) continue
    const s = estilo(e), feita = e.getAttribute('style') || ''
    if (/#|rgb\(\d/.test(feita)) continue
    const cores = [s.color, s.backgroundColor, parseFloat(s.borderLeftWidth) ? s.borderLeftColor : '', e.ownerSVGElement ? s.fill : '', e.ownerSVGElement ? s.stroke : '']
    for (const c of cores.map(ler)) {
      if (!c || c[3] < .1) continue
      const [R, G, B] = c.map((x) => x / 255), M = Math.max(R, G, B), m = Math.min(R, G, B), d = M - m
      if (d / (1 - Math.abs(M + m - 1) || 1) < .15) continue
      const h = 60 * (M === R ? ((G - B) / d + 6) % 6 : M === G ? (B - R) / d + 2 : (R - G) / d + 4)
      if (h > 246 && h < 313) falhou('roxo', h, 0, nome(e), c, c)
    }
  }
  return { ...conta, fora, falhas: [...falhas.values()] }
}
