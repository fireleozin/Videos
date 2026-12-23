import { Navigate, Outlet, Route, RouterProvider, createBrowserRouter, createRoutesFromElements } from 'react-router-dom'
import { Layout } from './components/Layout'
import { ProvedorToast } from './components/Toast'
import { ProvedorConfirmacao } from './components/ui'
import { ProvedorApp } from './lib/contexto'
import Hoje from './pages/Hoje'
import Estudio from './pages/Estudio'
import Lotes from './pages/Lotes'
import LotePagina from './pages/lote/LotePagina'
import MeusCortes from './pages/MeusCortes'
import Biblioteca from './pages/Biblioteca'
import Publicar from './pages/Publicar'
import Baixar from './pages/Baixar'
import Referencias from './pages/Referencias'
import Memes from './pages/Memes'
import Voz from './pages/Voz'
import Musica from './pages/Musica'
import EfeitosProntos from './pages/EfeitosProntos'
import AparenciaPagina from './pages/Aparencia'
import Configuracoes from './pages/Configuracoes'
import NaoEncontrada from './pages/NaoEncontrada'

// Roteador "de dados": permite avisar antes de sair de uma página com mudanças não salvas (useBlocker).
function Provedores() {
  return (
    <ProvedorToast>
      <ProvedorConfirmacao>
        <ProvedorApp>
          <Outlet />
        </ProvedorApp>
      </ProvedorConfirmacao>
    </ProvedorToast>
  )
}

const roteador = createBrowserRouter(createRoutesFromElements(
  <Route element={<Provedores />}>
    <Route element={<Layout />}>
      <Route index element={<Hoje />} />
      <Route path="hoje" element={<Navigate to="/" replace />} />
      <Route path="estudio" element={<Estudio />} />
      <Route path="baixar" element={<Baixar />} />
      <Route path="lotes" element={<Lotes />} />
      <Route path="lotes/:id" element={<LotePagina />} />
      <Route path="cortes" element={<MeusCortes />} />
      <Route path="biblioteca" element={<Biblioteca />} />
      <Route path="publicar" element={<Publicar />} />
      <Route path="memes" element={<Memes />} />
      <Route path="voz" element={<Voz />} />
      <Route path="musica" element={<Musica />} />
      <Route path="efeitos" element={<EfeitosProntos />} />
      <Route path="referencias" element={<Referencias />} />
      <Route path="aparencia" element={<AparenciaPagina />} />
      <Route path="configuracoes" element={<Configuracoes />} />
      <Route path="*" element={<NaoEncontrada />} />
    </Route>
  </Route>,
), {
  future: { v7_relativeSplatPath: true, v7_fetcherPersist: true, v7_normalizeFormMethod: true, v7_partialHydration: true, v7_skipActionErrorRevalidation: true },
})

export default function App() {
  return <RouterProvider router={roteador} future={{ v7_startTransition: true }} />
}
