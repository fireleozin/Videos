import React from 'react'
import ReactDOM from 'react-dom/client'
// fonte de "placa de estrada" (títulos de página e números grandes), instalada pelo npm: o app roda offline
import '@fontsource/barlow-condensed/latin-600.css'
import '@fontsource/barlow-condensed/latin-700.css'
import './index.css'
import App from './App'
import { aplicarTema, temaSalvo } from './lib/tema'

// aplica o tema antes de desenhar (sem piscar a cor errada)
aplicarTema(temaSalvo())

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
