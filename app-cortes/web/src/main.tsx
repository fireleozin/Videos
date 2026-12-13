import React from 'react'
import ReactDOM from 'react-dom/client'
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
