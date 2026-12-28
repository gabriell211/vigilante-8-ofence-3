# Brasa GT na Serra Seca

O primeiro estudo de veículo traz um cupê autoral com pintura cobre, quatro faróis, pneus de larguras diferentes e componentes separados para direção e rolagem. A Serra Seca é um trecho de 520 m com defensas, sinalização e cânions. Os arquivos ficam isolados do catálogo, das cenas de combate e das fontes legadas.

## Inspeção no Unity

Abra **Ferramentas → Serra Seca → Abrir estudo 3D** no Editor. Arraste para girar a câmera, use a rolagem para aproximar e escolha **Vista aérea** para examinar a pista. Os controles de direção e rotação permitem conferir folgas e verificar que as pinças de freio acompanham a direção sem girar com o disco. **Recarregar** volta à posição inicial.

A janela usa uma cena temporária e carrega os dois arquivos FBX e a paleta de cores de `Assets/Art/Serra`. Cada material recebe a cor, metalicidade, lisura e emissão de base. A granulação procedural do pavimento, o relevo fino das rochas, a transmissão dos vidros e o verniz multicamada dependem dos nós do Blender. A aparência no Unity pode variar com a iluminação e o pipeline ativo.

## Edição no Blender 4.3

Execute os comandos na raiz do repositório. O destino fica em uma pasta de trabalho ignorada pelo Git. Use uma pasta vazia para preservar edições manuais anteriores.

```sh
blender --background --factory-startup --python-exit-code 1 --python Tools/Serra/build.py -- --out Temp/Serra --width 1920 --samples 40 --export --angles
blender --background --factory-startup --python-exit-code 1 --python Tools/Serra/verify.py -- Temp/Serra
```

O primeiro comando salva a cena editável `BrasaGT-SerraSeca.blend` antes de juntar as malhas para o Unity. Use a coleção **Brasa GT** para editar o veículo e **Serra Seca** para ocultar o cenário. No Blender, a frente aponta para −X e a vertical é +Z. As unidades são metros. As rodas dianteiras têm raio de 358 mm e as traseiras de 374 mm. O entre-eixos é de 2.933 mm.

| Conjunto | Uso no Blender |
| --- | --- |
| Axle_FL e Axle_FR | Esterçamento em torno de Z, com a pinça de freio |
| Wheel_FL e Wheel_FR | Rolagem dianteira em torno do eixo local Y |
| Wheel_RL e Wheel_RR | Rolagem traseira em torno do eixo local Y |
| Carroceria, Capo, Cabine, Dianteira e Traseira | Edição independente de cada conjunto |

Para renderizar os quatro ângulos diretamente do gerador, execute o comando abaixo.

```sh
blender --background --factory-startup --python-exit-code 1 --python Tools/Serra/build.py -- --out Temp/Fotos --width 1920 --samples 40 --angles front rear side pass
```

Depois de revisar o resultado, copie apenas os dois FBX e a paleta para a pasta de arte. Para testar os arquivos efetivamente versionados, execute o verificador na pasta de arte.

```sh
blender --background --factory-startup --python-exit-code 1 --python Tools/Serra/verify.py -- Assets/Art/Serra
```

O verificador abre os FBX em cenas novas e confere malhas, triângulos, cores, pivôs, contato dos pneus, rotação independente e escala da estrada. O carro tem 139.664 triângulos e o cenário tem 280.797. Os limites de regressão são 145.000 e 285.000, respectivamente.

## Limites desta entrega

Esta etapa cobre a apresentação visual. O carro ainda precisa de níveis de detalhe, colisores, configuração de condução e medição em partida. A estrada ainda precisa de colisão, limites e pontos de partida para funcionar como arena. O teste em Blender e a análise da sintaxe C# não substituem a validação da janela no Editor Unity 6.6.
