# Entrega da equipe chat: o que muda nos lotes de hoje

Para quem já usa Cortes e Edição completa. Os testes citados estão em `tests/unit/test_destaq_ia_camada.py`, salvo indicação.

| Muda | Teste |
|---|---|
| Telefone, placa, endereço e nome de passageiro na fala, no pedido e nas regras vão para a IA como DADO1, DADO2… | `test_lote_sai_sem_dado_e_volta_com_ele`, `test_telefone_partido_em_duas_frases_nao_sai_pela_metade` |
| Na volta, só a fala-chave recebe o dado; título, descrição e comentário mostram "•••" | `test_lote_sai_sem_dado_e_volta_com_ele` |
| Nome de arquivo só é enviado se for nome de câmera; referências vão sem contato | `test_nome_de_arquivo_nos_lotes`, `test_referencias_saem_sem_contato_de_ninguem` |
| Antes de chamar a IA, o app separa 2,5 vezes o custo típico: **perto do teto do mês, um lote que antes começava pode ser recusado**; um lote fora do comum ainda pode passar um pouco do teto | `test_lote_normal_cabe_no_teto` |
| Limite do mês aceita "10,00"; o que o app não entende barra o pedido, com frase clara | `test_limite_escrito_de_qualquer_jeito`, `test_limite_que_nao_da_para_entender_nao_gasta` |
| Registro de gastos estragado volta pela cópia; o custo segue o modelo que respondeu | `test_arquivo_de_gastos_estragado`, `test_preco_pelo_modelo_que_respondeu_e_por_tentativa` |
| Parar nunca gera outro pedido pago; o gasto interrompido é registrado | `test_parar_nunca_pede_de_novo_e_fica_registrado` |
| Assinatura não usa mais a chave que estiver no Windows; servidor ocupado não aparece como "limite acabou" | `test_assinatura_sem_chave_no_ambiente_e_fechada`, `test_erros_da_assinatura` |
| Haiku vai sem modelo reserva | só o chat tem teste; no lote, conferido por script |
| Som pronto dos cortes toca inteiro (perdia 0,15 s) e som curtinho deixa de sair mudo | `tests/midia/test_destaq_som.py` |
| O pop-up de dinheiro acha "R$50" e "R$ 50"; "R$ 2,5 mil" deixa de sair como R$ 25.000 | `test_destaq_dinheiro.py` |

Não muda: sem dado pessoal, o texto enviado à IA é o mesmo de antes (`test_lote_sem_dado_pessoal_nao_muda_nada`); sem os campos
novos, a mistura de som sai igual à de antes.

Não testado: Windows, API de verdade, programa `claude` de verdade, gravação real.

## Teste curto da IA no PC de verdade (5 minutos)

1. Em Configurações, escolha o acesso ao Claude que você usa e, se for pela chave, ponha um teto por mês de US$ 1.
2. No Destaq Cut, faça um pedido que o chat não entenda e toque em "Pedir para a IA". Confira se o custo aparece ANTES de confirmar.
3. Confirme e deixe terminar: tem de aparecer um cartão com tudo o que vai mudar, e nada pode mudar antes de você tocar em Aplicar.
4. Peça de novo e toque em Cancelar logo depois: a tela tem de voltar na hora. Pela assinatura, espere 10 segundos, abra o Gerenciador de
   Tarefas e veja se não sobrou nenhum "claude" que o app abriu.
5. Peça de novo e feche o app no meio. Abra e peça outra vez: tem de funcionar, sem dizer que já há um pedido em andamento.
