# Coleta e treino de armas V82

No Unity, abra a cena de inicialização do projeto, pressione **Play** e entre em **Garagem → Escolher arena**. Selecione um veículo de **2nd Offense** e uma fase marcada como **V82**. **Treino de armas** inicia uma rodada com o FBX selecionado e outros três carros remodelados.

O treino no Editor usa a malha de terreno já preparada pelo importador do projeto, quando presente. Sem a malha, o indicador **PÁTIO** identifica uma pista de treino onde os pontos da fase são redimensionados e separados para evitar sobreposição. Meteor Crater possui dados de itens e carece de malha de terreno neste acervo. O treino tem colisão de chassi simplificada, sem reproduzir a suspensão original. Os requisitos de publicação, identidade e integridade dos prefabs de combate continuam em vigor.

## Controles

| Ação | Teclado e mouse | Controle |
| --- | --- | --- |
| Dirigir | W, A, S, D ou setas | Gatilhos e analógico esquerdo |
| Metralhadora permanente | Espaço | RB |
| Arma anterior ou seguinte | Q, E ou roda do mouse | Direcional esquerdo ou direito |
| Disparar arma selecionada | Ctrl esquerdo ou clique esquerdo | LB |
| Pausa | Esc | Start |

Passe sobre um item para equipá-lo. Os sinais coloridos indicam as armas comuns. A caixa verde concede o especial do próprio carro e a marrom esconde o conteúdo. O painel mostra a arma ativa, a munição e a direção de itens próximos. Disparos que exigem alvo não consomem carga quando a aquisição falha.

## Distribuição

O extrator lê os registros de coleta das cenas preservadas, valida suas origens e gera os dados usados pela partida. Cada grupo disponibiliza no máximo um item renovável por vez. O sorteio considera primeiro o grupo e depois uma posição permitida. O estoque de armas comuns e especiais renováveis tem um limite por mapa. Os itens fixos não entram nessa contagem.

| Fase | Posições que admitem armas | Dessas, admitem surpresa | Limite renovável | Especiais fixos |
| --- | ---: | ---: | ---: | ---: |
| Alaskan Pipeline | 32 | 8 | 10 | 2 |
| Ghastly Bayou | 39 | 11 | 10 | 0 |
| Launch Site | 37 | 22 | 8 | 2 |
| Meteor Crater | 24 | 10 | 11 | 1 |
| Nuclear Plant | 34 | 14 | 10 | 3 |
| Pacific Harbor | 55 | 18 | 10 | 1 |
| Steel Mill | 34 | 6 | 10 | 0 |
| Winter Games | 36 | 11 | 10 | 1 |

A reposição é examinada a cada 240 ciclos, quando o jogador tem espaço livre ou um rival está sem armas. Um grupo coletado aguarda 600 ciclos antes de voltar ao sorteio. Armas com pelo menos duas cargas completas no inventário do jogador têm seu tipo retirado do sorteio quando há alternativas. Os ciclos usam uma conversão provisória de 60 por segundo, sujeita a validação no motor. As posições bloqueadas por eventos específicos das fases continuam indisponíveis.

## Inventário

A metralhadora tem munição ilimitada e perde cadência com o aquecimento. Os três espaços de coleta são independentes dela. Os pacotes comuns fornecem 10 foguetes, 12 mísseis, 12 tiros de canhão, 10 de morteiro, 6 minas ou 20 cargas de fogo. Uma duplicata soma munição imediatamente até 99. Com o estoque máximo, o item fica no mapa. Uma arma nova com o inventário cheio substitui a selecionada. Armas comuns descartadas e as de veículos eliminados deixam o saldo no chão por tempo limitado. Especiais não são transferidos dessa forma.

Cada especial tem efeito próprio. As cargas e os intervalos seguem os dados funcionais de ativação do acervo. Nomes, efeitos gráficos, danos, trajetórias e impulsos foram adaptados ao combate atual. Os combos direcionais e os bônus de missão estão fora deste sistema.

| Carro | Especial | Cargas | Efeito |
| --- | --- | ---: | --- |
| Blue Burro Bus | Cortina ácida | 40 | Nuvem atrás do ônibus |
| Chrono Stinger | Geada súbita | 1 | Campo que reduz a velocidade dos alvos |
| Dakota Stunt Cycle | Trinca celeste | 3 | Salva de três projéteis guiados |
| El Guerrero | Isca magnética | 3 | Projétil que atrai veículos ao impacto |
| Excelsior Stretch | Arco em cadeia | 2 | Descarga entre alvos próximos |
| Goliath Halftrack | Aríete abissal | 3 | Avanço com onda de impacto |
| Grubb Dual Loader | Garra de ferro | 6 | Puxa e lança a curta distância |
| Livingston Truck | Rugido diesel | 6 | Onda de pressão frontal |
| Marathon | Pulso de neon | 3 | Pulsos ao redor do carro |
| Moon Trekker | Giro lunar | 6 | Tração com rotação do alvo |
| Palomino XIII | Lança solar | 3 | Feixe perfurante |
| Samson Tow Truck | Guincho voraz | 6 | Cabo de tração |
| Thunderbolt | Martelo azul | 6 | Disparo de alto impacto |
| Tsunami | Corte rasante | 3 | Avanço com corte frontal |
| Vertigo | Raio zenital | 6 | Coluna de energia |
| Wapiti 4WD | Vórtice errante | 3 | Vórtice móvel |
| Wonderwagon | Rajada de aço | 50 | Leque de disparos |
| Xanadu RV | Cerco orbital | 3 | Três impactos escalonados |

## Verificação

Rode `python -B scripts/extract_v82_pickups.py --check` e `python -B -m unittest discover -s tests` na raiz. No Unity Test Runner, execute as suítes de Editor `WeaponInventoryTests` e `V82PickupLayoutTests`. Em PlayMode, rode `WeaponPracticeTests`, `WeaponArenaPlayModeTests` e `WeaponEffectsTests`. A prova dos modelos requer dispositivo gráfico. Confirme ainda a mira, a legibilidade dos sinalizadores e a retomada depois de pausar em uma rodada real.
