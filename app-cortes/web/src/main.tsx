import React from 'react'
import ReactDOM from 'react-dom/client'
// Sora (títulos, números grandes e horários, como no protótipo Rolo), instalada pelo npm: o app roda offline
import '@fontsource/sora/latin-600.css'
import '@fontsource/sora/latin-700.css'
import '@fontsource/sora/latin-800.css'
import './index.css'
import App from './App'
import { ouvirLinksDeFora } from './lib/abrirSite'
import { iniciarCores } from './lib/tema'

// o <script> do index.html já pintou a página antes do CSS; aqui só continua dali (e passa a ouvir o Windows)
iniciarCores()
ouvirLinksDeFora()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
