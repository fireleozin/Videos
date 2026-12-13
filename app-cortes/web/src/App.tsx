import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { ProvedorToast } from './components/Toast'
import { ProvedorConfirmacao } from './components/ui'
import { ProvedorApp } from './lib/contexto'
import Estudio from './pages/Estudio'
import Lotes from './pages/Lotes'
import LotePagina from './pages/lote/LotePagina'
import MeusCortes from './pages/MeusCortes'
import Publicar from './pages/Publicar'
import Baixar from './pages/Baixar'
import Referencias from './pages/Referencias'
import AparenciaPagina from './pages/Aparencia'
import Configuracoes from './pages/Configuracoes'
import NaoEncontrada from './pages/NaoEncontrada'

export default function App() {
  return (
    <BrowserRouter>
      <ProvedorToast>
        <ProvedorConfirmacao>
          <ProvedorApp>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<Navigate to="/estudio" replace />} />
                <Route path="estudio" element={<Estudio />} />
                <Route path="baixar" element={<Baixar />} />
                <Route path="lotes" element={<Lotes />} />
                <Route path="lotes/:id" element={<LotePagina />} />
                <Route path="cortes" element={<MeusCortes />} />
                <Route path="publicar" element={<Publicar />} />
                <Route path="referencias" element={<Referencias />} />
                <Route path="aparencia" element={<AparenciaPagina />} />
                <Route path="configuracoes" element={<Configuracoes />} />
                <Route path="*" element={<NaoEncontrada />} />
              </Route>
            </Routes>
          </ProvedorApp>
        </ProvedorConfirmacao>
      </ProvedorToast>
    </BrowserRouter>
  )
}
