# Arenas de treino V82

No Editor, entre em **Garagem → Escolher arena**, escolha um carro e uma arena de **2nd Offense** e confirme **Treino de armas**. A opção **Catálogo → Arenas** abre o mesmo painel. Os oito cenários são interpretações autorais. Os relevos, ruas, construções e largadas foram criados para esta versão. As imagens da seleção são renderizações do Blender.

| Ordem de seleção | Arena | Região | Marco visual |
| --- | --- | --- | --- |
| 01 | Meteor Crater | Arizona | Antenas, escavação, torre e cristais |
| 02 | Winter Games | Utah | Salto de esqui, arquibancada e refletores |
| 03 | Ghastly Bayou | Louisiana | Casarão, roda d'água e píer |
| 04 | Launch Site | Flórida | Foguete e torre de serviço |
| 05 | Steel Mill | Pensilvânia | Alto-forno, dutos e chaminés |
| 06 | Nuclear Plant | Minnesota | Torres de resfriamento e cúpula |
| 07 | Alaskan Pipeline | Alasca | Oleoduto elevado, tanques e estrutura de perfuração |
| 08 | Pacific Harbor | Califórnia | Guindaste, barcaça e cais de carga |

## Seleção e missões

A seleção livre usa os 19 identificadores estáveis da lista de localidades de [build_loading_cards.py](../LegacySources/Vigilante8ClassicRecomp/tools/recompone-v8-2/build_loading_cards.py). Os índices da cena DEBUG trocam as posições de Bayou e Launch e também de Steel Mill e Nuclear Plant. Os IDs salvos continuam válidos mesmo ao mudar a ordem. Uma arena V8 limpa a prévia do V82.

Na tela de missões, [ArenaRoute](../Assets/Scripts/Gameplay/ArenaRoute.cs) usa o primeiro byte do registro de rota da equipe de 20 bytes descrito em [QuestData.cs](../LegacySources/Vigilante8ClassicRecomp/tools/recompone-reference/RecompOne.Runtime/Config/QuestData.cs) e o índice de piloto de [audit_quest_sources.py](../LegacySources/Vigilante8ClassicRecomp/tools/recompone-v8-2/audit_quest_sources.py). O atalho **Ver arena de treino** só aparece com [catálogo de missões validado](ORIGINAL_QUEST_PTBR.md), personagem elegível e rota reconhecida. Ele abre a mesma seleção de carro e arena. A visita preserva as escolhas salvas do jogo livre. Treinar ali não completa a missão nem altera a progressão. O repositório não traz esse catálogo nem os dados de origem das missões. A campanha continua sem execução de objetivos, desbloqueios ou resultados no Unity.

## Terrenos e lógica

O arquivo [ROUTE66.unity](../LegacySources/Vigilante2Unity/Assets/Levels/Route66/ROUTE66.unity) contém uma malha interna de 98.304 vértices e 49.152 triângulos. O inventário registra o vínculo de Terrain até o MeshFilter e a malha local newGeo. As outras sete fases têm também um arquivo Geo.asset avulso. A auditoria de procedência inspeciona metadados da cena. O gerador dos cenários usa somente a tabela de posições funcionais do projeto.

Cada terreno de treino usa uma grade de 257 × 257 vértices a cada 6 m. O MeshCollider e o modelo visível usam os mesmos 131.072 triângulos. As coordenadas horizontais dos 560 itens registrados mantêm a escala do jogo. A altura é projetada no novo terreno. O conjunto inclui rodas, bônus, itens fixos, alternativas e pontos condicionais. A distribuição de armas segue [as regras de coleta](ARMAS_V82.md). As estruturas ficam fora da consulta de solo de WeaponArena. A câmera de perseguição procura obstáculos estáticos entre o carro e a posição desejada.

**Vigilante 8 → Treino → Usar terreno importado para inspeção** alterna temporariamente para uma malha avulsa já preparada no Editor, quando disponível. O pátio compacto permanece como contingência para a ausência do recurso. Os requisitos de aprovação dos prefabs de combate comercial continuam independentes do treino.

## Reproduzir e revisar

Na raiz do projeto, use Python 3.11 ou superior. A primeira linha produz os arquivos de dados. Os demais comandos verificam os resultados.

```sh
python -B Tools/Scenery/bake.py
python -B Tools/Scenery/bake.py --check
python -B scripts/verify_v82_original_terrain.py
python -B scripts/extract_v82_pickups.py --check
python -B -m unittest discover -s tests
```

O formato ALP1 guarda alturas em centímetros, paleta, malhas indexadas e instâncias por fase em um fluxo gzip. O leitor valida o nome e limita tamanhos e coordenadas. Cada instância do mesmo modelo compartilha malha e material. A cena libera seus recursos e restaura sol, céu, névoa e câmera ao voltar à garagem.

Para gerar cenas editáveis e imagens, use o Blender 4.3 com Cycles e suporte a OpenImageDenoise. O segundo argumento após a pasta indica a largura e o terceiro define amostras. Larguras a partir de 1000 salvam também os arquivos .blend. A pasta de saída deve estar fora de Assets.

```sh
blender -b --python-exit-code 1 -P Tools/Scenery/atelier.py -- Temp/Arenas 1600 16
```

As imagens de seleção ficam em Assets/Resources/Scenery/Views como JPEG de 640 × 360. A edição de um .blend isolado não altera a exportação do Unity. Para manter as duas versões sincronizadas, ajuste os geradores em Tools/Scenery e refaça a exportação dos dados e das prévias.

No Unity Test Runner, execute **ArenaRouteTests** e **V82PickupLayoutTests** em EditMode e **WeaponPracticeTests** em PlayMode com dispositivo gráfico. Verifique as oito arenas, pausa, retorno ao menu, sombras, colisões, acesso às armas e estabilidade da câmera. As renderizações do Cycles têm iluminação própria. O desempenho e a aparência em tempo real precisam de medição no Unity. O alvo do projeto é PC. Não há compilação ou certificação para PS5.
