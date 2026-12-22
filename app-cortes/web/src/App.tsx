import { Suspense, lazy } from 'react'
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
import Publicar from './pages/Publicar'
import Baixar from './pages/Baixar'
import Referencias from './pages/Referencias'
import Memes from './pages/Memes'
import Voz from './pages/Voz'
import Musica from './pages/Musica'
import EfeitosProntos from './pages/EfeitosProntos'
import AparenciaPagina from './pages/Aparencia'
import Configuracoes from './pages/Configuracoes'
import ErroDaTela from './pages/ErroDaTela'
import NaoEncontrada from './pages/NaoEncontrada'

// Destaq Cut: só baixa quando a pessoa abre (o editor é grande e as outras telas não precisam dele)
const DestaqCut = lazy(() => import('./pages/DestaqCut'))
const ProjetoDestaq = lazy(() => import('./pages/destaq/Projeto'))
const abrindo = <p role="status" className="p-6 text-[14px] text-texto2">Abrindo…</p>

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
     {/* erro numa tela: o menu continua, e a pessoa sabe o que fazer */}
     <Route errorElement={<ErroDaTela />}>
      <Route index element={<Hoje />} />
      <Route path="hoje" element={<Navigate to="/" replace />} />
      <Route path="estudio" element={<Estudio />} />
      <Route path="destaq-cut" element={<Suspense fallback={abrindo}><DestaqCut /></Suspense>} />
      <Route path="destaq-cut/:id" element={<Suspense fallback={abrindo}><ProjetoDestaq /></Suspense>} />
      <Route path="baixar" element={<Baixar />} />
      <Route path="lotes" element={<Lotes />} />
      <Route path="lotes/:id" element={<LotePagina />} />
      <Route path="cortes" element={<MeusCortes />} />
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
    </Route>
  </Route>,
), {
  future: { v7_relativeSplatPath: true, v7_fetcherPersist: true, v7_normalizeFormMethod: true, v7_partialHydration: true, v7_skipActionErrorRevalidation: true },
})

export default function App() {
  return <RouterProvider router={roteador} future={{ v7_startTransition: true }} />
}
