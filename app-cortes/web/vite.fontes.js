// Fontes dos estilos (app-cortes/fontes, todas OFL) no servidor de desenvolvimento do vite, também sem o motor
// (?mock=1). No app de verdade quem serve é o FastAPI (GET /api/fontes/{arquivo}); nada é copiado para web/ nem
// para o dist. Fica em JS (fora do tsc da interface, que não tem os tipos do Node).
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const PASTA_FONTES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'fontes')

/** @returns {import('vite').Plugin} */
export function fontesNoDev() {
  return {
    name: 'fontes-no-dev',
    apply: 'serve',
    configureServer(server) {
      // registrado direto (antes do proxy de /api): funciona com ou sem o motor rodando
      server.middlewares.use('/api/fontes', async (req, res, next) => {
        const nome = decodeURIComponent((req.url ?? '').replace(/^\//, '').split('?')[0])
        if (!/^[A-Za-z0-9_-]+\.(ttf|otf)$/.test(nome)) return next()
        try {
          const dados = await readFile(path.join(PASTA_FONTES, nome))
          res.setHeader('Content-Type', nome.endsWith('.otf') ? 'font/otf' : 'font/ttf')
          res.setHeader('Cache-Control', 'public, max-age=604800')
          res.end(dados)
        } catch {
          res.statusCode = 404
          res.end()
        }
      })
    },
  }
}
