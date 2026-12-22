// Todas as telas, janelas e menus do app no modo de exemplo, na ordem do menu. Usado por medir.mjs.
// Fez uma tela ou janela nova? Some uma linha aqui: { n: nome, r: rota, q: mais no endereço, a: o que clicar, alt: altura da tela }.
// Sem "alt" a página cresce até caber inteira. "a" recebe a página do Playwright e andar(n), que passa o relógio (parado) n × 0,2 s.
const REVISAO = '/lotes/2026-12-13_101500_corridas_sexta'
const EDICAO = '/lotes/2026-12-11_200000_vlog_semana'
const PRONTOS = '/lotes/2026-12-12_091000_novelinha_bebe'
const JANELA = 1500      // altura das cenas de janela: ela aparece inteira
const EDITOR = 1100
const clicar = (papel, nome, i = 0) => async (p, andar) => { await p.getByRole(papel, { name: nome }).nth(i).click(); await andar(8) }
const botao = (nome, i) => clicar('button', nome, i)
const seguido = (...passos) => async (p, andar) => { for (const f of passos) await f(p, andar) }
const lote = (nome) => async (p, andar) => { await p.getByRole('link', { name: nome }).first().click(); await andar(12) }

async function comVideos(p, andar) {
  await botao('Adicionar downloads recentes')(p, andar)
  const janela = p.locator('[role=dialog]')
  for (const i of [0, 1]) await janela.getByRole('checkbox').nth(i).click()
  await janela.getByRole('button', { name: /^Adicionar/ }).last().click(); await andar(8)
}
/** Abre tudo o que nasce fechado na página (Detalhes, Extras opcionais, Outras origens...), menos menus e janelas. */
async function abrirTudo(p, andar) {
  const fechados = p.locator('main details:not([open]) > summary, main [aria-expanded="false"]:not([aria-haspopup]):not([role=combobox]):not([disabled])')
  for (let i = 0; i < 40 && await fechados.count(); i++) { await fechados.first().click(); await andar(2) }
  await andar(6)
}
const editor = (aba, ...passos) => seguido(botao('Editar'), clicar('tab', aba), async (_p, andar) => andar(6), ...passos)
const noEditor = (seletor, i = 0) => async (p, andar) => { await p.locator('[role=dialog]').last().locator(seletor).nth(i).click(); await andar(6) }
const botaoNoEditor = (nome) => async (p, andar) => { await p.locator('[role=dialog]').last().getByRole('button', { name: nome }).first().click(); await andar(6) }

export const cenas = [
  // telas
  { n: 'hoje', r: '/' },
  { n: 'estudio', r: '/estudio' },
  { n: 'baixar', r: '/baixar' },
  { n: 'lotes', r: '/lotes' },
  { n: 'cortes', r: '/cortes' },
  { n: 'publicar', r: '/publicar' },
  { n: 'memes', r: '/memes' },
  { n: 'voz', r: '/voz' },
  { n: 'voz-voicestudio', r: '/voz', a: clicar('radio', /VoiceStudio/) },
  { n: 'voz-elevenlabs', r: '/voz', a: clicar('radio', /ElevenLabs/) },
  { n: 'voz-nova', r: '/voz', a: botao('Nova voz') },
  { n: 'musica', r: '/musica' },
  { n: 'musica-buscar', r: '/musica', a: clicar('tab', /Buscar no YouTube/) },
  { n: 'musica-livres', r: '/musica', a: clicar('tab', /Músicas livres/) },
  { n: 'efeitos', r: '/efeitos' },
  { n: 'referencias', r: '/referencias' },
  { n: 'referencias-guia', r: '/referencias', a: botao('Ver guia', 1) },
  { n: 'estilo-titulo', r: '/aparencia' },
  { n: 'estilo-legenda', r: '/aparencia', q: 'aba=legenda' },
  { n: 'estilo-identidade', r: '/aparencia', q: 'aba=identidade' },
  { n: 'estilo-memes', r: '/aparencia', a: clicar('tab', /Memes e extras/) },
  { n: 'estilo-botoes-da-rede', r: '/aparencia', a: clicar('radio', 'TikTok') },
  { n: 'config-ia', r: '/configuracoes', q: 'aba=ia' },
  { n: 'config-ia-chave', r: '/configuracoes', q: 'aba=ia', a: clicar('radio', /Chave da API/) },
  { n: 'config-ia-sem', r: '/configuracoes', q: 'aba=ia', a: clicar('radio', /Sem IA/) },
  { n: 'config-canal', r: '/configuracoes', q: 'aba=canal' },
  { n: 'config-canal-extras', r: '/configuracoes', q: 'aba=canal', a: async (p, andar) => { await p.locator('main summary').first().click(); await andar(8) } },
  { n: 'config-canal-modelo', r: '/configuracoes', q: 'aba=canal', a: botao(/Trocar por um modelo/) },
  { n: 'config-lote', r: '/configuracoes', q: 'aba=lote' },
  { n: 'config-lote-mudou', r: '/configuracoes', q: 'aba=lote', alt: 768, a: botao('Mais') },
  { n: 'config-sistema', r: '/configuracoes', q: 'aba=sistema' },
  { n: 'config-cidade', r: '/configuracoes', q: 'aba=sistema', a: botao('Trocar') },
  { n: 'nao-encontrada', r: '/pagina-que-nao-existe' },
  // as mesmas telas com tudo aberto
  { n: 'aberto-estudio', r: '/estudio', a: abrirTudo },
  { n: 'aberto-musica', r: '/musica', a: abrirTudo },
  { n: 'aberto-efeitos', r: '/efeitos', a: abrirTudo },
  { n: 'aberto-referencias', r: '/referencias', a: abrirTudo },
  { n: 'aberto-config-canal', r: '/configuracoes', q: 'aba=canal', a: abrirTudo },
  { n: 'aberto-config-sistema', r: '/configuracoes', q: 'aba=sistema', a: abrirTudo },
  { n: 'aberto-revisao', r: REVISAO, a: abrirTudo },
  { n: 'aberto-edicao', r: EDICAO, a: abrirTudo },
  { n: 'aberto-prontos', r: PRONTOS, a: abrirTudo },
  { n: 'aberto-lote-com-erro', r: '/lotes', a: seguido(lote(/Pasta do Drive/), abrirTudo) },
  // lotes em cada estado
  { n: 'revisao', r: REVISAO },
  { n: 'edicao', r: EDICAO },
  { n: 'prontos', r: PRONTOS },
  { n: 'lote-ouvindo', r: '/lotes', a: lote(/Sábado no aeroporto/) },
  { n: 'lote-gerando', r: '/lotes', a: lote(/Domingo de chuva/) },
  { n: 'lote-com-erro', r: '/lotes', a: lote(/Pasta do Drive/) },
  { n: 'lote-pela-metade', r: '/lotes/2026-12-11_190000_quarta_falhou' },
  { n: 'lote-curto', r: '/lotes/2026-12-20_121500_curto', q: 'cenario=curto' },
  { n: 'lote-travou-revisao', r: '/lotes/2026-12-20_010000_travou_revisao', q: 'cenario=travou' },
  { n: 'lote-travou-cortes', r: '/lotes/2026-12-20_011500_travou_cortes', q: 'cenario=travou' },
  { n: 'lote-travou-edicao', r: '/lotes/2026-12-20_020400_travou_edicao', q: 'cenario=travou' },
  { n: 'lote-mantido-edicao', r: '/lotes/2026-12-20_030000_mantido_edicao', q: 'cenario=travou' },
  { n: 'lote-mantida-curta', r: '/lotes/2026-12-20_033000_mantida_curta', q: 'cenario=travou' },
  // primeiros passos, vazio, sem internet, disco cheio...
  { n: 'novo-cliente-hoje', r: '/', q: 'cenario=novo-cliente' },
  { n: 'vazio-estudio', r: '/estudio', q: 'cenario=novato' },
  { n: 'vazio-lotes', r: '/lotes', q: 'cenario=novato' },
  { n: 'vazio-cortes', r: '/cortes', q: 'cenario=novato' },
  { n: 'vazio-publicar', r: '/publicar', q: 'cenario=novato' },
  { n: 'sem-claude', r: '/configuracoes', q: 'aba=ia&claude=sem' },
  { n: 'sem-login', r: '/configuracoes', q: 'aba=ia&claude=sem_login' },
  { n: 'chave-ilegivel', r: '/configuracoes', q: 'aba=ia&cenario=chave-ilegivel' },
  { n: 'tempo-sem-cidade', r: '/', q: 'clima=sem' },
  { n: 'tempo-com-erro', r: '/', q: 'clima=erro' },
  { n: 'tempo-velho', r: '/', q: 'clima=velho' },
  { n: 'disco-cheio', r: '/', q: 'disco=cheio' },
  { n: 'versao-nao-conferida', r: '/configuracoes', q: 'aba=sistema&cenario=sem-assinatura' },
  { n: 'pc-fraco', r: '/configuracoes', q: 'aba=sistema&pc=fraco' },
  { n: 'desafio-terminou', r: '/', q: 'desafio=fim' },
  { n: 'desafio-novo-ciclo', r: '/configuracoes', q: 'aba=canal&novo_ciclo=1&desafio=fim' },
  { n: 'canal-criado', r: '/configuracoes', q: 'aba=canal', a: async (p, andar) => { await botao('Novo canal')(p, andar); await p.locator('#novo-canal-nome').fill('Receitas da casa'); await p.locator('#novo-canal-nome').press('Enter'); await andar(12) } },
  // menus e avisos que flutuam
  { n: 'menu-trabalhos', r: '/', alt: 768, a: botao(/Gerando vídeo 3 de 4/) },
  { n: 'menu-versao', r: '/', alt: 768, a: botao(/Nova versão/) },
  { n: 'menu-novidades', r: '/', alt: 768, a: botao(/Novidades: 5/) },
  { n: 'menu-ajuda', r: '/', alt: 768, a: async (p, andar) => { await p.locator('aside').getByRole('button', { name: /Ajuda/ }).click(); await andar(6) } },
  { n: 'menu-revisao', r: REVISAO, alt: 768, a: botao('Mais') },
  { n: 'aviso-salvo', r: '/configuracoes', q: 'aba=lote', alt: 768, a: async (p, andar) => { await p.getByRole('switch').nth(1).click(); await andar(2); await p.getByRole('button', { name: 'Salvar configurações' }).click(); await andar(3) } },
  { n: 'aviso-desfazer', r: '/publicar', alt: 768, a: botao('Não vou postar') },
  { n: 'pular-para-o-conteudo', r: '/', alt: 768, a: async (p, andar) => { await p.keyboard.press('Tab'); await andar(4) } },
  // janelas
  { n: 'janela-novidades', r: '/', alt: JANELA, novidades: true },
  { n: 'janela-boas-vindas', r: '/', q: 'cenario=novo-cliente', boasVindas: true, alt: JANELA },
  { n: 'aviso-versao-nova', r: '/', alt: 768, versaoNova: true },
  { n: 'janela-celular-dia', r: '/', alt: JANELA, a: botao('Mandar o dia para o celular') },
  { n: 'janela-celular-um', r: '/cortes', alt: JANELA, a: botao('Mandar para o celular') },
  { n: 'janela-como-gravar', r: '/', alt: JANELA, a: botao('Como gravar para o app') },
  { n: 'janela-reagendar', r: '/', alt: JANELA, a: botao(/Ver e reagendar/) },
  { n: 'janela-anotar', r: '/', alt: JANELA, a: botao('Anotar') },
  { n: 'hoje-atrasados', r: '/', a: clicar('link', /1 vídeo de dias anteriores/) },
  { n: 'janela-assistir', r: '/cortes', alt: JANELA, a: botao(/Assistir Ela jurou/) },
  { n: 'cortes-marcando', r: '/cortes', a: seguido(botao('Selecionar para exportar'), async (p, andar) => { await p.getByRole('button', { name: /^Marcar / }).first().click(); await andar(3) }) },
  { n: 'cortes-edicao', r: '/cortes', a: clicar('radio', 'Edição') },
  { n: 'publicar-editar', r: '/publicar', a: botao('Editar') },
  { n: 'publicar-guia', r: '/publicar', a: botao(/Agendar o dia inteiro/) },
  { n: 'janela-meme-novo', r: '/memes', alt: JANELA, a: botao('Adicionar meme') },
  { n: 'janela-meme-ajustar', r: '/memes', alt: JANELA, a: botao('Ajustar trecho e etiquetas') },
  { n: 'janela-meme-apagar', r: '/memes', alt: 768, a: botao('Apagar este meme') },
  { n: 'janela-canal-novo', r: '/configuracoes', q: 'aba=canal', alt: JANELA, a: botao('Novo canal') },
  { n: 'janela-canal-apagar', r: '/configuracoes', q: 'aba=canal', alt: JANELA, a: botao('Apagar', 1) },
  // Estúdio passo a passo
  { n: 'janela-downloads', r: '/estudio', alt: JANELA, a: botao('Adicionar downloads recentes') },
  { n: 'estudio-com-videos', r: '/estudio', a: comVideos },
  { n: 'estudio-formato', r: '/estudio', a: seguido(comVideos, botao('Continuar')) },
  { n: 'estudio-analise', r: '/estudio', a: seguido(comVideos, botao('Continuar'), botao('Continuar')) },
  { n: 'estudio-edicao', r: '/estudio', a: seguido(botao(/Edição completa/), comVideos, botao('Continuar')) },
  { n: 'estudio-ajuda', r: '/estudio', alt: JANELA, a: botao('Como funciona') },
  // revisão aberta em cada detalhe
  { n: 'revisao-ajuda', r: REVISAO, alt: JANELA, a: botao('Como funciona') },
  { n: 'revisao-detalhes', r: REVISAO, a: botao('Detalhes') },
  { n: 'revisao-mais-ajustes', r: REVISAO, a: botao('Mais ajustes') },
  { n: 'revisao-o-que-o-app-fez', r: REVISAO, a: botao(/O que o app fez/) },
  { n: 'revisao-valores', r: REVISAO, alt: JANELA, a: botao(/conferir/) },
  { n: 'revisao-outro-pedido', r: REVISAO, alt: JANELA, a: botao('Refazer com outro pedido') },
  { n: 'revisao-busca-na-fala', r: REVISAO, a: async (p, andar) => { await p.getByPlaceholder(/Uma palavra ou frase/).fill('acredito'); await andar(8) } },
  { n: 'revisao-mais-sugestoes', r: REVISAO, a: botao('Ver mais sugestões') },
  { n: 'revisao-apagar', r: REVISAO, alt: 768, a: botao('Apagar') },
  { n: 'revisao-gerar-a-noite', r: REVISAO, alt: 768, a: botao('Gerar à noite') },
  { n: 'edicao-o-que-saiu', r: EDICAO, a: botao(/Ver o que saiu/) },
  { n: 'edicao-curta', r: EDICAO, a: clicar('radio', /Reels, TikTok e Shorts/) },
  { n: 'edicao-original', r: EDICAO, a: clicar('radio', 'Vídeo original') },
  // editor do corte
  { n: 'editor-inicio-e-fim', r: REVISAO, alt: EDITOR, a: editor(/Início e fim/) },
  { n: 'editor-legenda', r: REVISAO, alt: EDITOR, a: editor(/^Legenda/) },
  { n: 'editor-efeitos', r: REVISAO, alt: EDITOR, a: editor(/^Efeitos/) },
  { n: 'editor-efeito-escolhido', r: REVISAO, alt: EDITOR, a: editor(/^Efeitos/, noEditor('div[role=button]', 2)) },
  { n: 'editor-transicao', r: REVISAO, alt: EDITOR, a: editor(/^Efeitos/, noEditor('button[aria-label^="Transição antes"], button[aria-label^="Pôr transição"]')) },
  { n: 'editor-efeito-pronto', r: REVISAO, alt: EDITOR, a: editor(/^Efeitos/, botaoNoEditor('Efeito pronto')) },
  { n: 'editor-desfoque', r: REVISAO, alt: EDITOR, a: editor(/^Desfoque/) },
  { n: 'editor-animacoes', r: REVISAO, alt: EDITOR, a: editor(/^Efeitos/, botaoNoEditor('Adicionar'), botaoNoEditor(/Seta|Contador|Roda|Moldura|Inscreva/)) },
  { n: 'editor-sons', r: REVISAO, alt: EDITOR, a: editor(/^Efeitos/, botaoNoEditor('Adicionar'), botaoNoEditor('Sons'), noEditor('li button')) },
  { n: 'janela-meus-trechos', r: REVISAO, alt: EDITOR, a: botao('Meus trechos') },
  { n: 'janela-vistas-da-gopro', r: REVISAO, alt: EDITOR, a: botao('Vistas da GoPro') },
]
