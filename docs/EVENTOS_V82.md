# Eventos de destruição no treino V82

O controlador de cada treino consulta os nomes e identificadores de `OBJ HEAD` da própria arena. A simulação usa 60 ciclos por segundo e 10.000 unidades de posição por metro. As referências abaixo estão em `LegacySources/Vigilante2Unity/Assets/LEVELS/<fase>/Scripts`. As trajetórias, os impulsos e os efeitos visuais foram adaptados para os carros e a física do treino.

| Arena e referência | Comportamento implementado | Limites e pendências |
| --- | --- | --- |
| Meteor Crater · `ROUTE66/DonutShop`, `Donut`, `Observatory`, `Ant2` | Cada rosca se solta do telhado com 300 pontos de resistência. Ela recebe tiros, quica no chão, rebate nas paredes e empurra os carros. Quebrar o observatório inicia a contagem de 360 ciclos até a descida do meteoro no marcador 49. O impacto levanta os carros. | Doze volumes aproximam o aro e deixam a abertura central livre. A rosca dura até 60 segundos. Falta o surgimento da formiga inimiga. |
| Winter Games · `OLYMPIC/Bobsled`, `Slalom`, `StartSign`, `FinishSign` | As zonas de passagem continuam ativas após a quebra dos portões. Cada carro pode registrar o percurso 34–38 ou os percursos 65–72 e 97–104. Recordes liberam itens em 400–402. | As zonas medem a distância ao centro do carro. O placar usa pulsos de luz e os itens usam a seleção do treino. A passagem entre portas do hotel continua pendente. |
| Ghastly Bayou · `BAYOU/Tomb`, `Ghost` | Os três tipos de túmulo liberam um espectro após 60 ciclos. Depois de mais 120 ele persegue o carro vivo mais próximo e o empurra se houver contato. | A silhueta é representada por luzes. Faltam a animação do espectro e as passagens entre mansão e mausoléu. |
| Launch Site · `LAUNCH/TestThruster2`, `LaunchRocket` | O propulsor desprendido persegue um carro após 30 ciclos e voa por até 720. A quebra do transportador inicia a decolagem de emergência após a troca de malha e mais 60 ciclos. | A trajetória do propulsor é aproximada. Não inclui lançamento regular nem condução do transportador. |
| Steel Mill · `STEELMIL/SheetMetalDrum2`, `Bridge` | A bobina solta recebe dano com 39 pontos de resistência e rola em Z segundo o relevo. Inverte no trecho plano após 240 ciclos e no choque frontal, com novo intervalo de 60 ciclos. A quebra da ponte 117 bloqueia o segmento `RSEG 250133529` de imediato. A ponte 112 bloqueia `334329172` após 20 ciclos. | A bobina dura até 60 segundos. O treino registra os bloqueios de trilhos por partida. A simulação de trens e do aço líquido continua pendente. |
| Nuclear Plant · `NUCLEAR/Reactor`, `ForkLift2`, `ForkLift3` | Após a troca de malha, o reator corta a aceleração dos carros em 30 ciclos e derruba a contenção 60 ciclos depois. O reator 98 atinge 51 e 52, o 99 atinge 53 e 54. A empilhadeira lança a carga superior. | A radiação aplica impulso local. A empilhadeira solta apenas uma carga e as turbinas ainda não transmitem corrente. |
| Alaskan Pipeline · `OILFIELD/OilPlatform`, `Orca` | A plataforma libera rodas aéreas e uma segunda orca. Ela segue os 20 entroncamentos da rota 16, alternando mergulho e superfície. | Direção e impacto aproximados. Faltam as geleiras geradas durante a partida. |
| Pacific Harbor · `HARBOR/Container` | Romper um contêiner derruba o imediatamente superior de mesmo ID após 30 ciclos. A tolerância horizontal de 5 cm inclui o desalinhamento de uma das duas pilhas da cena. | Guindastes, caminhões e barcaças não executam a rotina de carregamento. |

Os testes em `Assets/Tests/PlayMode/ArenaDestructionEventTests.cs` carregam as oito arenas de `Resources/Scenery` e acionam os eventos nas estruturas originais. Verificam também os recortes das peças, os trechos de trilho interrompidos e o ricochete de uma rosca contra uma parede de teste antes de receber dano. Esses casos de integração requerem um dispositivo gráfico para carregar os shaders do cenário. Outros casos usam estruturas sintéticas para verificar os temporizadores e o isolamento entre treinos.

## Itens liberados pela destruição

A consulta usa a arena e o identificador do objeto, conforme `GameManager.FUN_327CC`. Os 15 grupos abaixo começam bloqueados. Cada um pode liberar uma única recompensa no ponto previsto, projetado no piso ou na água. Esses itens não consomem a cota de armas renováveis.

| Arena | Estrutura e grupo | Recompensa |
| --- | --- | --- |
| Meteor Crater | Cinema 62 | Especial do carro |
| Ghastly Bayou | Engenhos 33, 34 e 35 | Reparo nos dois primeiros, especial no último |
| Ghastly Bayou | Cais 81 a 83 | Rodas marítimas |
| Launch Site | Tanques 117 e 118, módulo lunar 101 | Reparo nos tanques e especial no módulo |
| Steel Mill | Janelas 33 a 36 | Rodas aéreas |
| Alaskan Pipeline | Tanque esférico 120 | Sorteio de arma conforme a máscara do grupo |

As rodas duram 500 ciclos de simulação. As aéreas ajudam a sustentar o veículo. As marítimas adicionam 35% de propulsão sobre a água plana do treino. Esses dois comportamentos adaptam a física ao controlador atual. O reparo recupera até 500 pontos, limitado à vida máxima, e não reanima um veículo derrubado.

Se o objeto de tipo zero não tem grupo e sua resistência inicial supera 120, há uma chance em quatro de soltar uma caixa. O sorteio dessas caixas no treino usa apenas as seis armas comuns. O sistema não reproduz todos os bônus e os ciclos de reposição da campanha.
