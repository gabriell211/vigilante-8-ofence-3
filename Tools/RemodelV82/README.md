# Remodelagem dos 18 veículos de ExtractedV82

O gerador lê os grupos de cada `v82_*.obj` em `Assets/GameContent/ExtractedV82`. As carrocerias usam perfis reconstruídos a partir de vértices e peças da malha de origem. Rodas, acabamentos, faróis e outros detalhes são modelados em separado. Os OBJ trazem grupos locais sem UV, texturas, materiais nem hierarquia de montagem. Por isso as cores, detalhes, posições relativas e escala em metros são interpretações.

## Acabamento e iluminação

Cada cena editável usa o Cycles. A coleção **03 • Garagem** contém um galpão com treliças, luminárias, piso de concreto com juntas e um pátio ao entardecer. A câmera principal mostra o veículo de frente em três quartos. A garagem foi dimensionada para essa vista. O ângulo traseiro e os demais servem para inspecionar as peças. Para renderizar no Blender, pressione **F12**.

- `finish.py` controla o verniz, as irregularidades do metal e a sujeira junto ao chão. Os nós usam coordenadas espaciais. Para mudar a posição do veículo sem deslocar o padrão, faça o ajuste do enquadramento pela câmera.
- `hangar.py` e `studio.py` constroem o cenário, as luzes, o foco e o brilho das luminárias. A cena é independente e não precisa de mapas externos.
- A geometria varia por veículo. Os clássicos receberam detalhes internos, o Tsunami ganhou um cockpit rebaixado e o Vertigo tem projetores duplos. Nos utilitários, o fundo escuro sob as janelas mantém o casco fechado. A parte interna é simplificada.

GLB e FBX contêm a geometria do veículo. O GLB leva os materiais PBR básicos e a transparência do vidro. Para a prévia com FBX, o Editor lê a opacidade, os metais e a emissão das lâmpadas no JSON. A sujeira procedural, a profundidade de campo, os reflexos do galpão e a composição da imagem ficam no Blender.

## Garagem no jogo

Entre em **Garagem**. A seleção começa pelo Thunderbolt ou carrega o último carro escolhido. Use **Q / E**, os botões de ombro do controle ou as setas do painel para percorrer a coleção. O botão superior alterna entre os dois jogos. O cartão do piloto usa um capacete criado para cada carro e os dados do catálogo. Os quatro indicadores vêm dos valores de comparação de V82 e não afetam a física.

A imagem inicial é uma renderização do Blender. Em **Ver em 3D**, a câmera do Unity mostra o FBX sobre o fundo estático do galpão. Arraste o carro ou use os botões de giro e pintura. A cor fica associada ao veículo enquanto o menu está carregado. Em **Escolher arena**, o botão de combate continua dependendo dos prefabs de jogo, da arena e dos adversários disponíveis. As malhas de exibição são exclusivas da garagem.

Os pares de imagens em `Renders` e `Helmets` usam o mesmo nome dos FBX, com 1200 × 720 e 560 × 700 pixels, respectivamente. O fundo `Hangar.jpg` é uma vista 1600 × 900 da cena do Thunderbolt com as coleções 01 e 02 ocultas. Para gerar os capacetes, execute o Blender com `--background --factory-startup --python Tools/RemodelV82/helmets.py`. A fonte Barlow Condensed inclui a licença OFL em `Fonts`.

## Prévia offline da seleção V82

Com os GLB dos 18 carros já gerados em `Temp/RemodelV82`, execute na raiz do projeto.

```sh
python -B Tools/RemodelV82/web_preview.py Temp/RemodelV82 Temp/Garagem-V82-3D.html
```

Abra o HTML em um navegador com WebGL 2. **Frota** lista os carros e **Inspecionar 3D** carrega o modelo selecionado. Use **← / →** ou deslize sobre a foto. A confirmação salva o carro e a arena no armazenamento local do navegador, quando disponível. Essa prévia termina na seleção e não depende do Unity.

## Conferir no Unity

No Editor, abra **Ferramentas → V82 → Prévia dos veículos remodelados**. Escolha um veículo, arraste para orbitar e use a roda do mouse para aproximar. Os controles de direção e rotação permitem conferir os pivôs das rodas. **Restaurar** volta à posição inicial.

A prévia e o jogo compartilham os arquivos de `Assets/Resources/RemodelV82`. A janela lista os veículos pelos JSON de `Palettes`, carrega o FBX de mesmo nome em `Models` e monta os materiais em uma cena temporária. O projeto usa URP e a janela também admite o pipeline padrão. A prévia mantém intactos os prefabs, os importadores e as cenas do jogo. O acabamento varia com a iluminação e o shader do editor.

A Dakota tem uma roda independente no sidecar. No Goliath apenas as rodas dianteiras têm pivôs e as esteiras ficam paradas. A prévia permite conferir a geometria de exibição e os pivôs. Valide separadamente a escala, as colisões, a movimentação e os danos em partida.

## Gerar e editar no Blender

Rode na raiz do projeto, em um processo novo do Blender com os exportadores FBX e glTF habilitados. A versão usada foi a 4.3. O diretório indicado em `--out` recebe uma subpasta por veículo. Use uma pasta de trabalho separada para preservar edições manuais.

```sh
blender --background --factory-startup --python-exit-code 1 --python Tools/RemodelV82/build.py -- --out Temp/RemodelV82 --models tsunami --width 1200 --samples 14 --angles front rear
blender --background --factory-startup --python-exit-code 1 --python Tools/RemodelV82/verify.py -- Temp/RemodelV82
```

- Remova `--models tsunami` para gerar os 18. Para selecionar vários modelos, liste os nomes dos OBJ sem o prefixo `v82_` e sem a extensão, separados por espaço.
- Use `--angles` sem valores no fim do comando para pular os renders. As vistas disponíveis são `front`, `rear`, `side` e `top`.
- No arquivo Blender, a coleção 01 contém o veículo editável. A 02 preserva os grupos de referência, com eixos convertidos, tamanho ajustado e faces duplicadas removidas. Para comparar, oculte a 01 e habilite a 02 no Outliner. Algumas peças de referência ficam ocultas individualmente para evitar sobreposição de variantes. A 03 contém a garagem.
- A frente aponta para −X no Blender. Use o eixo local Z de `Axle_F*` para esterçar e o eixo local Y de `Wheel_*` para girar as rodas. Os arquivos GLB e FBX levam só o veículo triangulado e seus pivôs.
- Para atualizar um veículo, publique o par da mesma exportação em `Assets/Resources/RemodelV82`. Coloque o FBX em `Models` e o JSON em `Palettes`, mantendo o mesmo nome-base. Por exemplo, o Tsunami usa `Models/tsunami.fbx` e `Palettes/tsunami.json`. O JSON registra a paleta, os pivôs, as dimensões aproximadas, os grupos usados e os hashes do OBJ e do FBX. Uma nova exportação pode mudar o hash do FBX mesmo com geometria equivalente.

## Verificação

```sh
python -B -m unittest discover -s tests -v
blender --background --factory-startup --python-exit-code 1 --python Tools/RemodelV82/verify.py -- Assets/Resources/RemodelV82
```

A suíte Python compara a lista de veículos com o manifesto e verifica as fontes, os binários, a paleta, a emissão, a transparência e os nomes dos nós. A verificação no Blender reimporta a geometria, confere dimensões, materiais e pivôs e, na pasta de geração, também reabre o arquivo editável e o GLB. Ela confere o cenário, a opacidade das janelas e a ausência de câmeras ou luminárias nas exportações. Para testar no Unity, percorra os 18 veículos no menu, confira a direção, o giro e o zoom e feche a janela sem salvar mudanças nas cenas.
