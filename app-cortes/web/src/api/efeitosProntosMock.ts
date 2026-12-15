// Dados de exemplo dos efeitos prontos (modo de demonstração, ?mock=1). Nomes e licenças como os da lista curada.
import type { Animacao, BibliotecaEfeitos, EfeitoPronto, InfoLogo, RelatorioPack } from './efeitosProntos'
import { ErroApi } from './client'

const AGORA = Math.floor(Date.now() / 1000)

function item(p: Partial<EfeitoPronto> & Pick<EfeitoPronto, 'id' | 'nome' | 'categoria'>): EfeitoPronto {
  const mixkit = p.id.startsWith('mixkit')
  return {
    fonte: mixkit ? 'mixkit' : 'freesound', fonte_nome: mixkit ? 'Mixkit (Envato)' : 'Freesound (Universitat Pompeu Fabra)',
    proprio: false, pack: null, url_pagina: mixkit ? 'https://mixkit.co/free-stock-video/' : 'https://freesound.org/people/x/sounds/1/',
    host: mixkit ? 'assets.mixkit.co' : 'cdn.freesound.org',
    licenca: mixkit ? 'Mixkit Stock Video Free License' : 'CC0 1.0 (domínio público)',
    licenca_url: mixkit ? 'https://mixkit.co/license/#videoFree' : 'https://creativecommons.org/publicdomain/zero/1.0/',
    atribuicao_obrigatoria: false, credito: null, etiquetas: [], duracao: 2, resolucao: mixkit ? '1280x720' : null,
    orientacao: mixkit ? 'horizontal' : null, fundo: mixkit ? 'preto' : 'n.a.', tem_audio: !mixkit,
    modo: p.categoria === 'sons' ? 'som' : 'screen', dica: '', tamanho_bytes: mixkit ? 4_600_000 : 90_000,
    status: 'a_conferir', baixado: false, baixando: null, erro: null, arquivo_url: null, seguranca: null, ...p,
  }
}

const seg = (sha: string, tipo: string, tam: number, lista = false) => ({
  sha256: sha, tamanho: tam, tipo_real: tipo, antivirus: 'Windows Defender: nada encontrado', conferido_em: AGORA - 3600,
  hash_da_lista: lista, host: tipo === 'mp3' ? 'cdn.freesound.org' : 'assets.mixkit.co',
})

const itens: EfeitoPronto[] = [
  item({ id: 'freesound_585257', nome: 'Swoosh curtinho', categoria: 'sons', duracao: 0.5, etiquetas: ['whoosh', 'transicao'],
    credito: '"swoosh-1.mp3" por lesaucisson (freesound.org/s/585257) — CC0', autor: 'lesaucisson', status: 'aprovado', baixado: true,
    seguranca: seg('e35d2c364ff8456e1cf205b80fc4c2e3c9811eab621abbfa9ccb5b16da433c70', 'mp3', 13935, true), tamanho_bytes: 13935 }),
  item({ id: 'freesound_653929', nome: 'Suspense', categoria: 'sons', duracao: 6.1, etiquetas: ['suspense', 'gancho'],
    credito: '"Suspense SFX" por OminousPlayer (freesound.org/s/653929) — CC0', autor: 'OminousPlayer', baixado: true,
    seguranca: seg('39b59aabb7e6704d2b1c0e9f3e1a7d55c2aa0f4b8c9d1e2f3a4b5c6d7e8f9a0b', 'mp3', 137036) }),
  item({ id: 'freesound_220192', nome: 'Caixa registradora (ka-ching)', categoria: 'sons', duracao: 1.0, etiquetas: ['dinheiro', 'cash', 'meta'],
    credito: '"Cash register" por Lucish (freesound.org/s/220192) — CC0' }),
  item({ id: 'freesound_350875', nome: 'Pop de bolha', categoria: 'sons', duracao: 0.3, etiquetas: ['pop', 'texto'],
    credito: '"Pop" por Mafon2 (freesound.org/s/350875) — CC0', baixando: 'baixando' }),
  item({ id: 'freesound_611113', nome: 'Risada de plateia', categoria: 'sons', duracao: 2.5, etiquetas: ['risada', 'comedia'],
    credito: '"Laugh track" por x (freesound.org/s/611113) — CC0', baixando: 'fila' }),
  item({ id: 'freesound_879808', nome: 'Trombone triste (deu ruim)', categoria: 'sons', duracao: 1.95, etiquetas: ['fail', 'comedia'],
    credito: '"Sad trombone" por x (freesound.org/s/879808) — CC0', status: 'fora' }),
  item({ id: 'mixkit_v_4407', nome: 'Poeira/partículas brancas', categoria: 'overlays', duracao: 8.4, etiquetas: ['particulas', 'brilho'],
    dica: "Fundo preto: misturar com blend 'screen'; o preto some e só o brilho fica.", status: 'aprovado', baixado: true,
    seguranca: seg('65ec1cb2b6fe5977aa01b2c3d4e5f60718293a4b5c6d7e8f9a0b1c2d3e4f5a6b', 'mp4', 2538486), tamanho_bytes: 2538486 }),
  item({ id: 'mixkit_v_3755', nome: 'Fogo em câmera lenta', categoria: 'overlays', duracao: 19, etiquetas: ['fogo', 'hype'] }),
  item({ id: 'mixkit_v_4064', nome: 'Fogos de artifício coloridos', categoria: 'overlays', duracao: 24, etiquetas: ['celebracao', 'meta'] }),
  item({ id: 'mixkit_v_18305', nome: 'Notas de dinheiro caindo', categoria: 'overlays', duracao: 16, modo: 'colorkey_preto', etiquetas: ['dinheiro'],
    erro: 'Sem conexão com o site agora. Confira a internet e tente de novo.' }),
  item({ id: 'mixkit_v_4111', nome: 'Glitch de tela com chiado e pixels', categoria: 'transicoes', duracao: 11.3, modo: 'screen_rapido', fundo: 'n.a.',
    etiquetas: ['glitch', 'impacto'] }),
  item({ id: 'mixkit_v_3998', nome: 'Papéis abrindo e revelando', categoria: 'transicoes', duracao: 11.5, modo: 'colorkey', fundo: 'verde',
    orientacao: 'vertical', etiquetas: ['revelacao', 'gancho'] }),
  item({ id: 'mixkit_v_51809', nome: 'Explosão de pó colorido', categoria: 'transicoes', duracao: 10.5, etiquetas: ['impacto', 'celebracao'] }),
  item({ id: 'mixkit_v_4327', nome: 'Contagem regressiva em válvula nixie', categoria: 'elementos', duracao: 6, modo: 'sobrepor_inteiro', fundo: 'n.a.',
    etiquetas: ['contador', 'suspense'] }),
  item({ id: 'mixkit_v_42636', nome: 'Mão segurando celular (fundo verde)', categoria: 'elementos', duracao: 8.4, modo: 'colorkey_duplo', fundo: 'verde',
    etiquetas: ['celular', 'print'] }),
  item({ id: 'pack_1a2b3c4d5e6f', nome: 'Whip pan rápido', categoria: 'transicoes', proprio: true, fonte: 'pack', fonte_nome: 'Pack seu',
    pack: 'Pack Transições 2026', licenca: 'Arquivo seu (pack importado)', licenca_url: null, url_pagina: null, host: null,
    credito: 'Pack comprado na loja X', duracao: 0.6, status: 'aprovado', baixado: true, modo: 'screen',
    seguranca: { ...seg('9f8e7d6c5b4a39281706f5e4d3c2b1a09f8e7d6c5b4a39281706f5e4d3c2b1a0', 'mp4', 3_200_000), host: null } }),
  item({ id: 'pack_6f5e4d3c2b1a', nome: 'Seta 3D', categoria: 'elementos', proprio: true, fonte: 'pack', fonte_nome: 'Pack seu',
    pack: 'Pack Transições 2026', licenca: 'Arquivo seu (pack importado)', licenca_url: null, url_pagina: null, host: null,
    credito: '', duracao: null, status: 'aprovado', baixado: true, modo: 'alfa', fundo: 'transparente', resolucao: '600x600',
    seguranca: { ...seg('0a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f9', 'png', 84_000), host: null } }),
]

const animacoes: Animacao[] = [
  { id: 'contador_rs', nome: 'R$ subindo', descricao: 'O valor em reais conta do zero até o número, em verde.', auto: 'No momento em que ele fala um valor em reais (e com esse valor).', dur: 2.4, alvo: false, lugar: true, valor: true },
  { id: 'seta', nome: 'Seta', descricao: 'Seta amarela apontando para alguma coisa, com um pulinho.', auto: 'Numa reação forte (risada, susto) depois do gancho.', dur: 2, alvo: true, lugar: false, valor: false },
  { id: 'circulo', nome: 'Círculo de destaque', descricao: 'Círculo amarelo em volta de um detalhe (o painel, a tela do app, a placa de preço).', auto: 'Numa reação forte (risada, susto) depois do gancho.', dur: 2, alvo: true, lugar: false, valor: false },
  { id: 'curte_segue', nome: 'Curte e segue', descricao: '“CURTE” e “SEGUE” com um coração, para pedir o like e o follow.', auto: 'Perto do fim (termina 2 s antes do último quadro).', dur: 3, alvo: false, lugar: true, valor: false },
  { id: 'sininho', nome: 'Sininho', descricao: 'Sino balançando com “ATIVA O SININHO”.', auto: 'Perto do fim (termina 2 s antes do último quadro).', dur: 2.6, alvo: false, lugar: true, valor: false },
  { id: 'moldura_rec', nome: 'Moldura REC', descricao: 'Cantos de câmera, bolinha vermelha piscando, “REC” e o cronômetro.', auto: 'O vídeo todo.', dur: null, alvo: false, lugar: false, valor: false },
]

let logo: InfoLogo = { url: null, largura: null, altura: null }

function biblioteca(): BibliotecaEfeitos {
  const baixando = itens.filter((i) => i.baixando).length
  return {
    itens: structuredClone(itens), pasta: 'D:\\CortesApp\\app\\dados\\efeitos_prontos', categorias: ['sons', 'overlays', 'transicoes', 'elementos'],
    hosts: ['assets.mixkit.co', 'cdn.freesound.org'], defender: true,
    fila: { ativa: baixando > 0, atual: itens.find((i) => i.baixando === 'baixando')?.id ?? null, pendentes: Math.max(0, baixando - 1), total: baixando + 1, feitos: 1, erros: 0 },
    packs: [{ id: 'pk_1', nome: 'Pack Transições 2026', importado_em: AGORA - 86400, n: 2, recusados: 1, licenca_texto: '[LICENCA.txt]\nUso comercial liberado para quem comprou o pack. Não redistribua os arquivos.' }],
  }
}

export async function responderMockEfeitos(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await new Promise((r) => setTimeout(r, 120))
  const rota = caminho.split('?')[0]
  if (rota === '/api/efeitos_prontos' && metodo === 'GET') return biblioteca()
  if (rota === '/api/animacoes') return structuredClone(animacoes)
  if (rota === '/api/aparencia/logo/info') return { ...logo }
  if (rota === '/api/aparencia/logo' && metodo === 'DELETE') { logo = { url: null, largura: null, altura: null }; return { ...logo } }
  if (rota === '/api/efeitos_prontos/baixar') {
    const b = (corpo ?? {}) as { ids?: string[]; categoria?: string; todos?: boolean }
    const alvo = itens.filter((i) => !i.proprio && !i.baixado && i.status !== 'fora' && (b.todos || i.categoria === b.categoria || b.ids?.includes(i.id)))
    alvo.forEach((i, k) => { i.baixando = k === 0 && !itens.some((x) => x.baixando === 'baixando') ? 'baixando' : 'fila'; i.erro = null })
    return { na_fila: alvo.length, fila: biblioteca().fila }
  }
  if (rota === '/api/efeitos_prontos/parar') {
    let n = 0
    itens.forEach((i) => { if (i.baixando === 'fila') { i.baixando = null; n++ } })
    return { tirados: n, fila: biblioteca().fila }
  }
  if (rota === '/api/escolher_pasta') return { caminho: 'D:\\Packs\\Meu pack de transições', videos: 0 }
  if (rota === '/api/efeitos_prontos/importar_pasta') {
    return { ...biblioteca(), relatorio: relatorioExemplo('Meu pack') }
  }
  const m = rota.match(/^\/api\/efeitos_prontos\/([^/]+)$/)
  if (m) {
    const i = itens.find((x) => x.id === decodeURIComponent(m[1]))
    if (!i) throw new ErroApi(404, 'Efeito não encontrado.')
    if (metodo === 'PUT') { Object.assign(i, corpo as object); return structuredClone(i) }
    if (metodo === 'DELETE') {
      if (i.proprio) { itens.splice(itens.indexOf(i), 1); return { item: null } }
      Object.assign(i, { baixado: false, arquivo_url: null, seguranca: null }); return { item: structuredClone(i) }
    }
  }
  throw new ErroApi(404, `Rota de exemplo não encontrada: ${metodo} ${caminho}`)
}

function relatorioExemplo(nome: string): RelatorioPack {
  return {
    pack: nome, importados: [{ arquivo: 'transicoes/whip.mp4', id: 'pack_x1' }, { arquivo: 'sons/pop.wav', id: 'pack_x2' }],
    recusados: [{ arquivo: 'instalar.mp4', motivo: 'é um programa do Windows (.exe) disfarçado de .mp4' }, { arquivo: 'setup.exe', motivo: 'executável, script ou compactado (não é mídia)' }],
    repetidos: 0, ignorados: 1, licenca_texto: 'Uso livre no seu canal.',
  }
}

export function uploadMockEfeitos(rota: string, f: File): unknown {
  if (rota === '/api/aparencia/logo') {
    logo = { url: URL.createObjectURL(f), largura: 600, altura: 300, transparente: true }
    return { ...logo }
  }
  return { ...biblioteca(), relatorio: relatorioExemplo(f.name.replace(/\.zip$/i, '')) }
}
