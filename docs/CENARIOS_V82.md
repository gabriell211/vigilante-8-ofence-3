# Os oito mapas de treino de 2nd Offense

No Editor, abra **Garagem → Escolher arena**, escolha um carro de **2nd Offense** e uma arena V82 e confirme **Treino de armas**. O menu **Catálogo → Arenas** abre o mesmo painel. As prévias vêm das novas cenas do Blender. O jogo carrega o terreno, as vias, os detalhes de arquitetura e os estados de dano de cada estrutura da fase.

| Seleção | Mapa | Origem da cena | Objetos visíveis | Entroncamentos |
| --- | --- | --- | ---: | ---: |
| 01 | Meteor Crater | Route66/ROUTE66.unity | 135 | 8 |
| 02 | Winter Games | Olympic/OLYMPIC.unity | 117 | 12 |
| 03 | Ghastly Bayou | Bayou/BAYOU.unity | 126 | 8 |
| 04 | Launch Site | Launch/LAUNCH.unity | 121 | 10 |
| 05 | Steel Mill | Steelmil/STEELMIL.unity | 95 | 11 |
| 06 | Nuclear Plant | Nuclear/NUCLEAR.unity | 112 | 0 |
| 07 | Alaskan Pipeline | Oilfield/OILFIELD.unity | 73 | 5 |
| 08 | Pacific Harbor | Harbor/HARBOR.unity | 85 | 5 |

## O que foi recuperado

O importador lê os oito mapas dos arquivos fornecidos. Recupera as sete malhas Geo.asset e a malha newGeo de Meteor Crater embutida em ROUTE66.unity, com 98.304 vértices e 49.152 triângulos. No total são 417.792 triângulos de terreno. As texturas vêm de XBMP_FAR00, XOBF00 e XRTP com os UVs e as máscaras de transparência dos bancos originais.

A superfície de jogo usa a grade VigTerrain com 6,5536 m por célula e 0,2048 m por unidade vertical. Cada Blender conserva também a malha do editor com escala vertical de 0,2 m e a translação própria da cena. Os registros HEAD posicionam as configurações e seus filhos. O lote visível inclui 864 objetos iniciais do XOBF00, 168 segmentos de pavimento e 59 entroncamentos ajustados à superfície. Há 132 registros de rota adicionais sem superfície desenhável. Cinco efeitos de lente e dois marcadores auxiliares não possuem geometria diretamente posicionável.

As câmeras, o acabamento arquitetônico, a vegetação volumétrica e o horizonte distante são novos. A vista aérea mostra o terreno sem as montanhas externas. As peças novas seguem os pivôs do mapa. O Blender guarda as peças substituídas na hierarquia para edição. O Unity compartilha as malhas repetidas e usa os materiais em tempo real do treino. Os efeitos ópticos, o detalhamento de encostas e o acabamento do Cycles variam em relação ao Unity.

## Jogabilidade e limites

Os [560 pontos de coleta](ARMAS_V82.md) mantêm as coordenadas horizontais. No treino, a água de seis mapas usa a cota de inicialização do cenário e oferece uma superfície plana transitável. A coleta usa o apoio mais alto entre água e solo. Cada estrutura acompanha o estado da própria malha de colisão. Os troncos de 206 plantas substituídas têm volumes de impacto. O acabamento não cria colisores duplicados. Os quatro pontos iniciais por mapa partem dos marcadores negativos de cada cena. Para evitar desníveis, obstáculos, água ou itens sob o veículo, 10 das 32 posições mudaram de lugar, em até 56,6 m. Os 64 marcadores de origem permanecem nas cenas editáveis.

Os arquivos do Blender mantêm as malhas de origem. A coleção 08 reúne elementos naturais, com relevo, seixos e gramíneas, conforme o bioma. A coleção 09 acrescenta acabamento local nos marcos principais e luzes de cena. No Unity, 61 modelos de arquitetura e letreiros da coleção 09 acompanham os objetos principais. O céu procedural, a distribuição de vegetação fina, a luz indireta do Cycles, as luzes de cena e os volumes de fumaça são específicos dos arquivos do Blender.

## Destruição por estrutura

Dos 864 objetos iniciais, 752 têm uma transição de dano registrada e 71 deles permitem uma segunda transição. Na primeira mudança, 536 usam outra malha e 216 deixam de exibir geometria. Existem 210 mudanças iniciais com temporizador. As 112 estruturas sem transição foram preservadas. A comparação de vida segue `VigObject.FUN_32B90`. Ao chegar a zero exato é preciso mais um impacto para avançar. Durante a espera de uma variante, a proteção temporária bloqueia novos acertos. O dano de colisões de carro é uma adaptação que usa a massa, a velocidade normal e a inclinação da superfície. As explosões verificam alcance e cobertura antes de aplicar o dano, uma vez por alvo.

O treino reproduz [eventos específicos das oito fases](EVENTOS_V82.md). As peças destacadas, os efeitos e os bônus pertencem à partida atual. As caixas comuns por destruição usam o inventário disponível no treino. A física completa de flutuação e várias rotinas de ambiente ainda estão pendentes. O projeto tem como alvo o Windows. As prévias foram renderizadas no Blender 4.3. O desempenho e a aparência durante uma partida requerem medição no Editor Unity.

## Seleção e missões

A seleção livre usa os 19 identificadores estáveis da lista de localidades de [build_loading_cards.py](../LegacySources/Vigilante8ClassicRecomp/tools/recompone-v8-2/build_loading_cards.py). Os índices da cena DEBUG trocam as posições de Bayou e Launch e também de Steel Mill e Nuclear Plant. Os IDs salvos continuam válidos mesmo ao mudar a ordem. Uma arena V8 limpa a prévia do V82.

Na tela de missões, [ArenaRoute](../Assets/Scripts/Gameplay/ArenaRoute.cs) usa o primeiro byte do registro de rota da equipe de 20 bytes descrito em [QuestData.cs](../LegacySources/Vigilante8ClassicRecomp/tools/recompone-reference/RecompOne.Runtime/Config/QuestData.cs) e o índice de piloto de [audit_quest_sources.py](../LegacySources/Vigilante8ClassicRecomp/tools/recompone-v8-2/audit_quest_sources.py). O atalho **Ver arena de treino** só aparece com [catálogo de missões validado](ORIGINAL_QUEST_PTBR.md), personagem elegível e rota reconhecida. Ele abre a mesma seleção de carro e arena. A visita preserva as escolhas salvas do jogo livre. Treinar ali não completa a missão nem altera a progressão. O repositório não traz esse catálogo nem os dados de origem das missões. A campanha continua sem execução de objetivos, desbloqueios ou resultados no Unity.

## Reproduzir

Use uma cópia do repositório em um volume que diferencie maiúsculas e minúsculas. Conserve os bytes dos arquivos ao fazer o checkout. Na pasta de entrada, coloque os três ZIPs das árvores abaixo, cada um com a estrutura completa e a capitalização indicada. A verificação compara cada arquivo ao conteúdo local com SHA-256. Ela não extrai nem executa scripts dos ZIPs.

- Assets/GameContent/ExtractedStageObjectsV82
- LegacySources/Vigilante2Unity/Assets/LEVELS
- LegacySources/Vigilante2Unity/Assets/Levels

Na raiz do projeto, com Python 3.11 ou superior, NumPy e Blender 4.3 com Cycles e OpenImageDenoise, execute os comandos abaixo. A geração das prévias JPEG usa ImageMagick 7.

```sh
python -B Tools/Scenery/source_archives.py ../upload --require-scenes
python -B Tools/Scenery/bake_source.py ../upload
blender -b --python-exit-code 1 -P Tools/Scenery/restored_blender.py -- ../upload Temp/Mapas --width 1600 --samples 13 --save
blender -b --disable-autoexec --python-exit-code 1 -P Tools/Scenery/bake_details.py -- ../upload Temp/Mapas
python -B Tools/Scenery/bake_damage.py ../upload
blender -b --disable-autoexec --python-exit-code 1 -P Tools/Scenery/bake_architecture.py -- Temp/Mapas
for file in Temp/Mapas/*.blend; do
    name=$(basename "$file" .blend)
    magick "Temp/Mapas/$name.png" -resize 640x360 -quality 92 "Assets/Resources/Scenery/Views/$name.jpg"
done
python -B Tools/Scenery/bake_source.py ../upload --check
python -B Tools/Scenery/bake_damage.py ../upload --check
blender -b --disable-autoexec --python-exit-code 1 -P Tools/Scenery/bake_architecture.py -- Temp/Mapas --check
python -B -m unittest discover -s tests
```

Em máquinas com pouca memória, repita cada comando Blender informando um único identificador, por exemplo `meteor_crater`, após a pasta de saída e antes das opções. O primeiro exportador grava a geometria em **Scenery/Original** com o formato V8M1. O segundo confere o lote base e salva as peças e poses compartilhadas em **Scenery/Details** com o formato V8D1. O pacote V8B1 em **Scenery/Damage** contém a associação com os registros HEAD, a vida e as malhas alternativas. O V8A1 em **Scenery/Architecture** contém as peças de acabamento da coleção 09. Regenere os quatro conjuntos juntos após alterar a malha de origem. Os materiais por vértice dos detalhes são uma aproximação dos materiais do Blender. As câmeras e luzes do Blender permanecem no arquivo editável.

O leitor prioriza V8M1. Quando o pacote de detalhe está ausente, a geometria original de base continua visível. Os cenários de treino ALP1 anteriores ficam disponíveis como contingência em instalações sem V8M1. A opção **Vigilante 8 → Treino → Usar terreno importado para inspeção** continua sendo uma substituição temporária do Editor para malhas avulsas.

No Unity Test Runner execute **ArenaRouteTests**, **ArenaDamageRulesTests** e **V82PickupLayoutTests** em EditMode. Rode **WeaponPracticeTests**, **ArenaDestructionEventTests** e **ArenaDestructionImpactTests** em PlayMode com dispositivo gráfico. Confira colisões, largadas, acesso às coletas sobre água, câmera e retorno à garagem nas oito arenas.
