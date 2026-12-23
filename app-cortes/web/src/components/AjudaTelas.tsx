import { useState } from 'react'
import { Mic } from 'lucide-react'
import { BotaoAjuda, PainelAjuda, TopicoAjuda } from './PainelAjuda'
import type { RecursosCanal } from '../api/types'
import { recursosDo, textoLote, useCanais } from '../lib/contexto'

/** "Como gravar para o app": o que dizer e fazer na gravação para o app montar o dia sozinho (até sem IA).
 *  1.7.2: o roteiro depende do TIPO do canal (o de motorista só no tipo Motorista de app). Sem `gravacao`, o do canal
 *  padrão. */
export function ComoGravar({ gravacao }: { gravacao?: RecursosCanal['gravacao'] }) {
  const canais = useCanais()
  const tipo = gravacao ?? recursosDo(canais.canalDe()).gravacao
  const hdr = <li>Celular gravando em HDR (Galaxy: “Vídeo HDR10+”) funciona: o app corrige a cor sozinho e mostra o selo “Cor do celular corrigida (HDR)”. Se preferir, desligue o HDR na câmera do celular.</li>
  if (tipo === 'motorista') {
    return (
      <TopicoAjuda titulo="Como gravar para o app (funciona até sem IA)">
        <ul className="list-disc space-y-1 pl-4">
          <li>Ao sair, fale a meta do dia (“hoje quero fazer 300”).</li>
          <li>Diga a hora pelo menos 2 vezes no dia (“agora são 8h40”): o app confere o relógio da câmera.</li>
          <li>Antes de mostrar quanto fez, pergunte “chuta aí quanto eu fiz?”.</li>
          <li>No fim do dia, diga o valor (“fechei com 412 reais”).</li>
          <li>Nos momentos bons, aperte o botão HiLight da GoPro (o do lado).</li>
          {hdr}
        </ul>
        <p>Com isso o app monta sozinho o arco do dia (meta → corridas → resultado) e a pergunta do resultado.</p>
      </TopicoAjuda>
    )
  }
  if (tipo === '') {
    return (
      <TopicoAjuda titulo="Vídeos para cortar">
        <p>Para cortes de conversa (podcast, entrevista), basta escolher o vídeo pronto ou colar o link. O app ouve a conversa e escolhe os melhores momentos.</p>
        <p>Corte só vídeos que você pode usar (o seu canal ou com autorização de quem gravou).</p>
      </TopicoAjuda>
    )
  }
  return (
    <TopicoAjuda titulo="Como gravar para o app (funciona até sem IA)">
      <ul className="list-disc space-y-1 pl-4">
        <li>Comece forte: vá direto ao assunto, sem “fala, galera”.</li>
        <li>Diga a hora de vez em quando (“agora são 8h40”): o app confere o relógio da câmera.</li>
        <li>Marque os momentos bons: fale “marca essa” ou aperte o botão HiLight (se usar GoPro).</li>
        <li>Feche cada história com a reação ou o resultado (“no fim deu certo”).</li>
        {hdr}
      </ul>
      <p>Com isso o app acha sozinho os melhores momentos e o fim de cada história.</p>
    </TopicoAjuda>
  )
}

/** Link "Como gravar para o app" que abre a gaveta de ajuda só com esse assunto. */
export function LinkComoGravar({ className }: { className?: string }) {
  const [aberto, setAberto] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setAberto(true)} aria-haspopup="dialog"
        className={className ?? 'inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] font-medium text-primario-claro hover:bg-painel2'}>
        <Mic className="h-3.5 w-3.5" aria-hidden />Como gravar para o app
      </button>
      <PainelAjuda aberto={aberto} fechar={() => setAberto(false)} titulo="Como gravar para o app"><ComoGravar /></PainelAjuda>
    </>
  )
}

/** "Como funciona" da revisão do lote (cortes). */
export function AjudaRevisao({ canal }: { canal?: string }) {
  const canais = useCanais()
  const c = canais.canalDe(canal)
  return (
    <BotaoAjuda titulo="Como funciona a revisão">
      <TopicoAjuda titulo="1. Escolha os cortes">
        <p>Cada cartão é um corte sugerido. Deixe ligado “Usar este corte” nos que vão virar vídeo.</p>
        <p>O rodapé conta quantos estão marcados{(c?.lote?.longos ?? 0) > 0 ? ' e quantos passam de 1 minuto' : ''}: a regra do canal pede {textoLote(c)}.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="2. Confira o gancho e a descrição">
        <p>O gancho é a frase do topo do vídeo. Até 2 linhas lê-se num relance. Em “Detalhes” tem outros ganchos para trocar com um clique.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="3. Veja o que o app fez">
        <p>A linha com a varinha mostra o que o app fez sozinho: repetições tiradas, bipes em endereço ou nome, meme, comentário e abertura forte.</p>
        <p>Em “O que o app fez” dá para ouvir cada parte, devolver o que foi tirado e ligar ou desligar os enfeites. Tudo tem “Desfazer”.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="4. Mais sugestões">
        <p>No fim da lista ficam as reservas e outras ideias, com nota e motivo. “Usar no lugar de…” troca por um corte; “Adicionar” põe a mais.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="5. Prévia e vídeos">
        <p>Mudou tempo ou enquadramento? “Atualizar prévia” mostra como ficou em uns 15 segundos. Quando estiver bom, clique no botão de gerar, no rodapé.</p>
        <p>Suas mudanças são salvas sozinhas.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="6. Opções do lote">
        <p>Música, busca na fala, corte à mão, o seu pedido e o selo ficam no botão “Opções do lote”, em cima dos cortes.</p>
      </TopicoAjuda>
    </BotaoAjuda>
  )
}

/** "Como funciona" do Estúdio (criar um lote). */
export function AjudaEstudio() {
  return (
    <BotaoAjuda titulo="Como funciona o Estúdio">
      <TopicoAjuda titulo="1. Vídeos">
        <p>Escolha a pasta dos vídeos (câmera ou celular), arraste os vídeos ou cole um link. As partes da GoPro (GH01…, GH02…) entram na ordem certa.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="2. O que fazer">
        <p><b className="text-texto">Cortes</b>: vídeos curtos em pé para TikTok, Reels e Shorts. <b className="text-texto">Edição completa</b>: um vídeo longo para o YouTube.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="3. Quem escolhe os momentos">
        <p>Com o Claude, ele escolhe e escreve os ganchos. Sem IA, o app escolhe sozinho pela risada, pelo tom de voz e pelas palavras fortes, sem gastar nada.</p>
      </TopicoAjuda>
      <ComoGravar />
      <TopicoAjuda titulo="4. Analisar">
        <p>O app ouve os vídeos, escolhe os melhores momentos e avisa no sino quando estiver pronto para revisar. Dá para fechar esta tela enquanto isso.</p>
        <p>Nada sai do seu PC, só o texto da fala vai para o Claude (se ligado).</p>
      </TopicoAjuda>
    </BotaoAjuda>
  )
}
