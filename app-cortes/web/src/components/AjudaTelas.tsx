import { BotaoAjuda, TopicoAjuda } from './PainelAjuda'

/** "Como funciona" da revisão do lote (cortes). */
export function AjudaRevisao() {
  return (
    <BotaoAjuda titulo="Como funciona a revisão">
      <TopicoAjuda titulo="1. Escolha os cortes">
        <p>Cada cartão é um corte sugerido. Deixe ligado “Usar este corte” nos que vão virar vídeo.</p>
        <p>O rodapé conta quantos estão marcados e quantos passam de 1 minuto: a regra do canal pede 5 cortes e 2 com mais de 1 minuto.</p>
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
    </BotaoAjuda>
  )
}

/** "Como funciona" do Estúdio (criar um lote). */
export function AjudaEstudio() {
  return (
    <BotaoAjuda titulo="Como funciona o Estúdio">
      <TopicoAjuda titulo="1. Vídeos">
        <p>Escolha a pasta da GoPro ou do celular, arraste os vídeos ou cole um link. As partes da GoPro (GH01…, GH02…) entram na ordem certa.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="2. O que fazer">
        <p><b className="text-texto">Cortes</b>: vídeos curtos em pé para TikTok, Reels e Shorts. <b className="text-texto">Edição completa</b>: um vídeo longo para o YouTube.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="3. Quem escolhe os momentos">
        <p>Com o Claude, ele escolhe e escreve os ganchos. Sem IA, o app escolhe sozinho pela risada, pelo tom de voz e pelas palavras fortes, sem gastar nada.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="Como gravar para o app (funciona até sem IA)">
        <ul className="list-disc space-y-1 pl-4">
          <li>Ao sair, fale a meta do dia (“hoje quero fazer 300”).</li>
          <li>Diga a hora pelo menos 2 vezes no dia (“agora são 8h40”): o app confere o relógio da câmera.</li>
          <li>Antes de mostrar quanto fez, pergunte “chuta aí quanto eu fiz?”.</li>
          <li>No fim do dia, diga o valor (“fechei com 412 reais”).</li>
          <li>Nos momentos bons, aperte o botão HiLight da GoPro (o do lado).</li>
        </ul>
        <p>Com isso o app monta sozinho o arco do dia (meta → corridas → resultado) e a pergunta do resultado.</p>
      </TopicoAjuda>
      <TopicoAjuda titulo="4. Analisar">
        <p>O app ouve os vídeos, escolhe os melhores momentos e avisa no sino quando estiver pronto para revisar. Dá para fechar esta tela enquanto isso.</p>
        <p>Nada sai do seu PC, só o texto da fala vai para o Claude (se ligado).</p>
      </TopicoAjuda>
    </BotaoAjuda>
  )
}
