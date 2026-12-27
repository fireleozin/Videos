// Dados de exemplo das rotas da 1.4.1 (?mock=1).
import { ErroApi } from './client'

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))
const HOJE = new Date()
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const ontem = iso(new Date(HOJE.getTime() - 86400000))
const amanha = iso(new Date(HOJE.getTime() + 86400000))

const exportes: Record<string, { inicio: number; total: number; bytes: number; cancelado?: boolean }> = {}

/** QR desenhado só para a foto da tela (não abre nada). */
function qrFalso(): string {
  let s = ''
  let x = 7
  for (let i = 0; i < 29; i++) for (let j = 0; j < 29; j++) {
    x = (x * 1103515245 + 12345) & 0x7fffffff
    const canto = (a: number, b: number) => i >= a && i < a + 7 && j >= b && j < b + 7
    const borda = (a: number, b: number) => canto(a, b) && (i === a || i === a + 6 || j === b || j === b + 6 || (i >= a + 2 && i <= a + 4 && j >= b + 2 && j <= b + 4))
    const emCanto = canto(0, 0) || canto(0, 22) || canto(22, 0)
    if (emCanto ? (borda(0, 0) || borda(0, 22) || borda(22, 0)) : x % 3 === 0) s += `<rect x="${j + 2}" y="${i + 2}" width="1" height="1"/>`
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 33 33"><rect width="33" height="33" fill="#fff"/><g fill="#111">${s}</g></svg>`
}

export async function responderDia(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await espera(120)
  const [rota] = caminho.split('?')
  const c = (corpo ?? {}) as Record<string, unknown>
  if (rota === '/api/diagnostico') return {
    gerado_em: Date.now() / 1000,
    texto: [
      '=== Diagnóstico do Destaq ===', 'Gerado em: 15/12/2026 10:40', 'Versão: 1.4.1',
      'Sistema: Windows 11 (AMD64) · Python 3.12.7', 'Placa de vídeo: AMD Radeon RX 6600 · encoder: h264_amf',
      'Disco do app: D: 612.0 GB livres de 931.5 GB', 'Acesso ao Claude: offline · transcrição: large-v3-turbo', 'Canais: 2', '',
      '--- Lotes recentes ---', '2026-12-14_201500 · cortes · pronto (100%) · avaliador heuristica · 6 vídeo(s)',
      '2026-12-13_190200 · cortes · erro (40%) · avaliador - · 3 vídeo(s) · erro: O processamento parou no meio', '',
      '--- Últimos erros (avisos do app) ---', '13/12 19:44 · Parou com erro: O processamento parou no meio (o PC desligou…)', '',
      '--- Últimos erros (app.log) ---', '[19:44:02] Render: AMF recusou o vídeo, refazendo com libx264 (C:\\Users\\[usuario]\\…)', '',
      '(Este texto não leva chaves, senhas, e-mails nem nomes: o app tira antes de copiar.)',
    ].join('\n'),
  }
  if (rota === '/api/diagnostico/relato') {
    const anexos = ((c.anexos as { nome: string; bytes: number; tipo: string }[] | undefined) ?? [])
      .map((a) => ({ nome: a.nome, bytes: a.bytes, tipo: /^image\//.test(a.tipo) ? 'imagem' : 'arquivo' }))
    const id = 'relato_20261215_104012'
    const lista = anexos.length ? anexos.map((a) => `- anexos/${a.nome}`).join('\n') : '(nenhum)'
    return {
      id, nome: id, zip: `${id}.zip`, pasta: `dados\\relatos\\${id}`, anexos,
      texto: `=== Relato de problema ===\n${c.descricao || '(sem descrição)'}\n\n--- Anexos${anexos.length ? ` (${anexos.length})` : ''} ---\n${lista}`,
    }
  }
  if (/^\/api\/diagnostico\/relato\/[\w-]+\/abrir$/.test(rota)) return { ok: true, caminho: 'D:\\CortesApp\\dados\\relatos\\relato_20261215_104012' }
  if (rota === '/api/escolher_pasta') return { caminho: 'E:\\Cortes do Danilo', videos: 0 }
  if (rota === '/api/exportar' && metodo === 'POST') {
    const id = Math.random().toString(16).slice(2, 12)
    const n = (c.itens as unknown[] | undefined)?.length ?? 1
    exportes[id] = { inicio: Date.now(), total: n, bytes: n * 48_000_000 }
    return estadoExp(id, String(c.destino || ''))
  }
  if (/^\/api\/exportar\/\w+\/abrir$/.test(rota)) return { ok: true, caminho: 'E:\\Cortes do Danilo' }
  const mExp = rota.match(/^\/api\/exportar\/(\w+)$/)
  if (mExp) {
    if (metodo === 'DELETE' && exportes[mExp[1]]) exportes[mExp[1]].cancelado = true
    return estadoExp(mExp[1], 'E:\\Cortes do Danilo')
  }
  if (rota === '/api/previsao') {
    const minutos = Number(new URLSearchParams(caminho.split('?')[1]).get('minutos') || 36)
    return { etapas: [{ etapa: 'transcrevendo', segundos: Math.round(minutos * 22), n: 6 }, { etapa: 'escolhendo', segundos: Math.round(minutos * 2), n: 6 },
      { etapa: 'previas', segundos: Math.round(minutos * 4), n: 6 }, { etapa: 'renderizando', segundos: Math.round(minutos * 18), n: 5 }],
      analise_s: Math.round(minutos * 28), render_s: Math.round(minutos * 18), aprendido: true, execucoes: 23, minutos }
  }
  if (/\/comentario$/.test(rota)) return { comentario_fixar: String(c.texto || 'Chuta aí: quanto eu fiz hoje? O resultado sai no próximo vídeo 👇'), comentario_editado: !!c.texto }
  if (/\/resultado$/.test(rota)) return { resultado_post: { views: Number(c.views) || null, curtidas: Number(c.curtidas) || null, comentarios: Number(c.comentarios) || null, compartilhamentos: null, anotado_em: Date.now() / 1000 } }
  if (rota === '/api/resultados/pendentes') return [
    { lote: '2026-12-05_090000_semana_passada', item_id: 'C2', titulo: 'O passageiro pediu pra parar no drive-thru', miniatura_url: null, postado_ha_dias: 3 },
    { lote: '2026-12-05_090000_semana_passada', item_id: 'C4', titulo: 'Fechei o dia com R$ 412', miniatura_url: null, postado_ha_dias: 2 },
  ]
  if (rota === '/api/celular/dia') {
    const data = String((corpo as { data?: string } | undefined)?.data ?? '')
    const { responderMock } = await import('./mock')
    const lista = (await responderMock('GET', '/api/cortes')) as { dia?: string; descartado?: boolean; titulo: string; descricao?: string; hashtags?: string; comentario_fixar?: string; horario?: string }[]
    const doDia = lista.filter((c) => c.dia === data && !c.descartado).sort((a, b) => (a.horario || '99').localeCompare(b.horario || '99'))
    if (doDia.length) return {
      token: 'exemplo-dia', url: 'http://192.168.0.12:8767/v/Dz81q…', qr_svg: qrFalso(), expira_em: Date.now() / 1000 + 3600, ip: '192.168.0.12', porta: 8767,
      itens: doDia.map((c) => ({ horario: c.horario ?? '', titulo: c.titulo, descricao: c.descricao ?? '', hashtags: c.hashtags ?? '', comentario: c.comentario_fixar ?? '', video_url: '', falta: ['reels', 'tiktok'], lote: 'x', item_id: 'C1' })),
    }
  }
  if (rota === '/api/celular/dia') return {
    token: 'exemplo-dia', url: 'http://192.168.0.12:8767/v/Dz81q…', qr_svg: qrFalso(), expira_em: Date.now() / 1000 + 3600, ip: '192.168.0.12', porta: 8767,
    itens: [
      { horario: '09:00', titulo: 'O passageiro que pediu pra parar no drive-thru', descricao: 'Parada rápida que virou 20 minutos 😂', hashtags: '#uber #motoristadeapp #corrida', comentario: 'Você pararia? 👇', video_url: '' },
      { horario: '12:00', titulo: 'Quanto rende uma manhã de sexta', descricao: 'Das 6h ao meio-dia rodando em Campinas.', hashtags: '#meta30k #uber99', comentario: 'Chuta aí: quanto eu fiz? 👇', video_url: '' },
      { horario: '15:00', titulo: 'A corrida de 4 km que virou 40', descricao: 'O app mandou errado e eu fui junto.', hashtags: '#uber #perrengue', comentario: '', video_url: '' },
      { horario: '18:00', titulo: 'Fechei o dia com R$ 412', descricao: 'Mais um dia rumo aos 30 mil no ano.', hashtags: '#meta30k #disciplina', comentario: 'Onde você investiria isso?', video_url: '' },
      { horario: '21:00', titulo: 'O passageiro que achou que eu era famoso', descricao: 'Ele jurou que me conhecia da TV 😅', hashtags: '#motoristadeapp #historias', comentario: 'Já aconteceu com você?', video_url: '' },
    ],
  }
  if (rota === '/api/celular') return { token: 'exemplo', url: 'http://192.168.0.12:8767/v/Xk3p9…', qr_svg: qrFalso(), expira_em: Date.now() / 1000 + 900, ip: '192.168.0.12', porta: 8767 }
  if (/^\/api\/celular\/[^/]+\/manter$/.test(rota)) return { ativo: true, expira_em: Date.now() / 1000 + 900, baixou: false }
  if (/^\/api\/celular\//.test(rota)) return { ok: true }
  // 1.7.2: no PC novo (?cenario=novo-cliente) o canal do pacote é novo e toma o lugar do "Meu canal" vazio
  const novoPc = (() => { try { return new URLSearchParams(window.location.search).get('cenario') === 'novo-cliente' } catch { return false } })()
  if (rota === '/api/canais/pacote/conferir') return { canal: 'danilo', nome: 'Danilo (motorista de app)', existe: !novoPc, padrao_atual: !novoPc,
    sugerir_padrao: novoPc, substitui_meu_canal: novoPc, regras: true, referencias: 3, estilo: true, logo: true, dias_serie: 12,
    dias_novos: novoPc ? 12 : 2, dias_diferentes: novoPc ? [] : ['2026-12-10'], exportado_em: Date.now() / 1000 - 3600 }
  if (rota === '/api/canais/pacote/importar') return { canal: 'danilo', criado: novoPc, padrao: novoPc, removido: novoPc ? 'meu_canal' : '', referencias: 3, dias_atualizados: 3, logo: false, regras: true }
  if (rota === '/api/agenda/estoque' && metodo === 'GET') return {
    sobras: [{ lote: 'l_ontem', item_id: 'C3', titulo: 'A corrida de 4 km que virou 40', dia: ontem, horario: '21:00' },
      { lote: 'l_ontem', item_id: 'C5', titulo: 'Quanto gasto de combustível por semana', dia: ontem, horario: '12:00' }],
    conflitos: [{ dia: amanha, horario: '18:00', itens: [{ lote: 'l1', item_id: 'C1', titulo: 'Fechei o dia com R$ 412' }, { lote: 'l2', item_id: 'C2', titulo: 'O passageiro esqueceu o brinco' }] }],
    mudancas: [
      { lote: 'l_ontem', item_id: 'C3', titulo: 'A corrida de 4 km que virou 40', motivo: 'sobra', de: { dia: ontem, horario: '21:00' }, para: { dia: amanha, horario: '21:00' } },
      { lote: 'l_ontem', item_id: 'C5', titulo: 'Quanto gasto de combustível por semana', motivo: 'sobra', de: { dia: ontem, horario: '12:00' }, para: { dia: amanha, horario: '15:00' } },
      { lote: 'l2', item_id: 'C2', titulo: 'O passageiro esqueceu o brinco', motivo: 'conflito', de: { dia: amanha, horario: '18:00' }, para: { dia: amanha, horario: '12:00' } },
    ],
    sem_vaga: 0,
  }
  if (rota === '/api/agenda/estoque') return { movidos: (c.mudancas as unknown[] | undefined)?.length ?? 0 }
  if (/^\/api\/lotes\/[^/]+\/valores\//.test(rota)) return {
    sem_transcricao: false,
    itens: [{ video: 'V5', tempo: 812.4, t_no_corte: 41.2, ouvido: 'R$ 412', texto: 'R$ 412', frase: 'fechei o dia com quatrocentos e doze reais', acao: 'manter' },
      { video: 'V5', tempo: 830.1, t_no_corte: 55.0, ouvido: 'R$ 30 mil', texto: 'R$ 30 mil', frase: 'a meta do ano é trinta mil reais', acao: 'manter' }],
  }
  if (/\/valor_ouvido$/.test(rota)) return { ouvido: { valor: 412, texto: 'R$ 412', lote: 'l1', data: iso(HOJE), frase: 'fechei o dia com quatrocentos e doze reais' } }
  if (rota === '/api/disco') return { livre_gb: 612, gb_por_dia: 21.4, dias_medidos: 9, copias_gb: 58.2,
    // ?disco=cheio (exemplo): sem espaço para um dia novo
    dias_restantes: (() => { try { return new URLSearchParams(window.location.search).get('disco') === 'cheio' ? 0 : 27 } catch { return 27 } })(),
    copias: [{ lote: '2026-12-05_090000_semana_passada', nome: 'Semana passada', bytes: 41.6e9, gb: 41.6, tem_cartao: true }, { lote: 'l_04', nome: 'Quinta 04/12', bytes: 16.6e9, gb: 16.6, tem_cartao: false }] }
  if (rota === '/api/disco/apagar_copias') return { gb: 58.2, lotes: c.lotes }
  if (/\/refazer_pedido$/.test(rota)) return { ok: true, pedido: String(c.pedido || '') }
  throw new ErroApi(404, `Exemplo: rota ${metodo} ${rota} sem dados.`)
}

function estadoExp(id: string, destino: string) {
  const x = exportes[id] ?? { inicio: Date.now() - 99999, total: 3, bytes: 3 * 48e6 }
  const p = x.cancelado ? 0.4 : Math.min(1, (Date.now() - x.inicio) / 6000)
  const estado = x.cancelado ? 'cancelado' : p >= 1 ? 'pronto' : 'copiando'
  return { id, estado, destino, total: x.total, feitos: Math.floor(p * x.total), pulados: 0, bytes_total: x.bytes, bytes_feitos: Math.round(p * x.bytes),
    progresso: p, atual: estado === 'copiando' ? 'O passageiro pediu pra parar no drive-thru' : '', erro: null,
    eta_s: estado === 'copiando' ? Math.round((1 - p) * 6) : null }
}
