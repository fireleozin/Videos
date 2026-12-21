import { mergeConfig } from 'vite'
import base from '../vite.config'
export default mergeConfig(base, { build: { outDir: '/home/user/wt/rascunho/prova-player/dist', emptyOutDir: false, rollupOptions: { input: { bancada: 'testes/bancada.html', emendas: 'testes/emendas.html', player: 'testes/player.html' } } } })
