# Arquitetura do Iron Reaper

Este documento explica em detalhes como o motor do jogo funciona, por que as
decisões de design foram tomadas e como estender cada parte do sistema. Ele
complementa o `README.md` (que foca em "como usar") com o "como funciona por
dentro" e o "como evoluir".

## Sumário

0. [Panorama: dois motores, um núcleo](#panorama-dois-motores-um-núcleo)
1. [Visão geral (motor 2.5D)](#visão-geral)
2. [O algoritmo de raycasting (DDA)](#o-algoritmo-de-raycasting-dda)
3. [Pipeline de renderização](#pipeline-de-renderização)
4. [Game loop e máquina de estados](#game-loop-e-máquina-de-estados)
5. [Entidades e IA dos inimigos](#entidades-e-ia-dos-inimigos)
6. [Sistema de colisão](#sistema-de-colisão)
7. [Tipagem estática](#tipagem-estática)
8. [Estratégia de testes](#estratégia-de-testes)
9. [Guia de extensão](#guia-de-extensão)
10. [Limitações conhecidas e possíveis evoluções](#limitações-conhecidas-e-possíveis-evoluções)
11. [Motor 3D (OpenGL)](#motor-3d-opengl-33-core-via-moderngl)
12. [Benchmark reproduzível](#benchmark-reproduzível-scriptsbenchpy)
13. [Camadas e regras de dependência](#camadas-e-regras-de-dependência)
14. [Convenções e armadilhas](#convenções-e-armadilhas)
15. [Decisões de arquitetura](#decisões-de-arquitetura)
16. [Roadmap](#roadmap)

---

## Panorama: dois motores, um núcleo

O projeto tem **dois motores de renderização** que compartilham o mesmo núcleo
de jogo (mapa, colisão, regras de vida/munição/pontuação):

```
        main.py                                  main3d.py
           │                                         │
      game.Game (2.5D, CPU)                  game3d.Game3D (3D, OpenGL 3.3)
           │                                         │
  engine/  (raycaster, renderer)         engine3d/  (context, renderer3d, math3d,
  ui/      (hud, menu)                               primitives, mesh, texture, shaders)
  entities/ (player, enemy, weapon)      ui3d/      (overlay, hud3d)
           │                             entities3d/ (camera, player3d, enemy3d, weapon3d)
           │                             world3d/   (level_builder: grid -> malha)
           └──────────────┬──────────────────────────┘
                   world/ (Level, map_data)   <- núcleo compartilhado
                   types.py, config.py, config3d.py
```

- **2.5D (`iron-reaper`)**: raycasting DDA na CPU com `pygame-ce`. Não precisa
  de GPU; serve de fallback e de laboratório de algoritmos.
- **3D (`iron-reaper-3d`)**: OpenGL 3.3 Core via `moderngl`, câmera livre, luz
  dinâmica, neblina e modelos procedurais. É o motor principal daqui para
  frente.
- Os dois **não compartilham entidades** (`entities/` vs `entities3d/`), mas
  compartilham `world/`, `types.py` e os dados de mapa.

---

## Visão geral

> Esta seção descreve o **motor 2.5D**. O motor 3D está documentado em
> [Motor 3D](#motor-3d-opengl-33-core-via-moderngl).

O motor 2.5D clássico **não é 3D real**: não há malhas poligonais,
câmera livre em todos os eixos, nem iluminação volumétrica. O mundo é
representado como uma **grade 2D** (`list[list[int]]`), e a sensação de
profundidade vem inteiramente do **raycasting**: para cada coluna de pixels da
tela, lançamos um raio matemático a partir do jogador e calculamos onde ele
encontra uma parede.

Essa é exatamente a técnica usada em *Wolfenstein 3D* (1992) e nas primeiras
versões de motores estilo *Doom* — ela é leve o suficiente para rodar
inteiramente na CPU, em Python puro, sem precisar de aceleração via GPU.

```
                     tela (1024×640)
        ┌───────────────────────────────────┐
        │            céu                    │
        │  ░░░░░░▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░    │ ← altura da parede ∝ 1 / distância
        │  ░░░░░░▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░    │
        │            piso                   │
        └───────────────────────────────────┘
         coluna 0  ...   coluna N (RENDER_COLUMNS)
```

## O algoritmo de raycasting (DDA)

Implementado em `engine/raycaster.py`, na função `cast_single_ray`.

**DDA (Digital Differential Analysis)** é uma forma eficiente de "caminhar" por
uma grade ao longo de uma linha, avançando sempre para o próximo limite de
célula (horizontal ou vertical) — em vez de avançar em pequenos passos fixos
(que seria mais lento e impreciso, podendo "vazar" por paredes finas).

Passo a passo:

1. Calculamos `delta_dist_x` e `delta_dist_y`: a distância, ao longo do raio,
   necessária para atravessar uma célula inteira em cada eixo.
2. A cada iteração, avançamos no eixo (X ou Y) que estiver mais próximo do
   próximo limite de célula.
3. Verificamos se a nova célula é uma parede (`tile_value != 0`). Se for,
   paramos.
4. Calculamos a **distância perpendicular** (não a distância euclidiana
   direta!) — isso é essencial para evitar o efeito "olho de peixe", em que
   paredes retas pareceriam curvadas se usássemos a distância em linha reta
   do raio.

O resultado é um `RayHit`, contendo:

- `distance`: usada para escalar a altura da parede na tela.
- `tile_value`: define qual cor/textura usar.
- `side`: 0 (parede vertical) ou 1 (horizontal) — usado para variar a
  sombra e simular iluminação direcional simples.
- `wall_x`: posição fracionária do impacto na parede (0.0–1.0), útil caso
  se queira mapear texturas detalhadas no futuro.

`cast_rays_for_frame` simplesmente distribui `RENDER_COLUMNS` raios
uniformemente dentro do campo de visão (`FOV`), convertendo cada coluna da
tela em um deslocamento angular relativo à direção do jogador.

## Pipeline de renderização

Implementado em `engine/renderer.py`, função `render_frame`, chamada uma vez
por frame pelo `Game._draw`:

1. Preenche o céu (metade superior) e o piso (metade inferior) com cores
   sólidas.
2. Para cada coluna retornada pelo raycaster, desenha uma faixa vertical
   (retângulo) cuja altura é `SCREEN_HEIGHT / distância` e cuja cor é
   escurecida proporcionalmente à distância (função `_shade_color`), criando
   um efeito simples de neblina/iluminação.
3. Mantém um **z-buffer** (lista de distâncias por coluna) — necessário para
   o próximo passo.
4. Desenha os inimigos como **sprites billboard**: retângulos coloridos que
   sempre encaram a câmera, posicionados na coluna correspondente ao ângulo
   entre o jogador e o inimigo, e ocultados se houver uma parede mais
   próxima naquela coluna (consulta ao z-buffer).

Essa técnica de sprites 2D sobre um mundo 2.5D é a mesma usada nos jogos
originais do gênero, antes da popularização de motores poligonais.

## Game loop e máquina de estados

`Game` (em `game.py`) é o orquestrador central. Ele mantém um `GameMode`
(`MENU`, `PLAYING`, `PAUSED`, `GAME_OVER`, `VICTORY`) e, a cada iteração do
loop:

1. Captura `delta_time` (tempo desde o último frame) via `pygame.time.Clock`,
   garantindo que o movimento seja independente da taxa de quadros.
2. Processa eventos discretos (`KEYDOWN`, movimento do mouse, fechar janela).
3. Se `mode is GameMode.PLAYING`, atualiza física/IA (`_update`).
4. Desenha o frame (`_draw`) — a cena 3D sempre é desenhada, e por cima dela
   (condicionalmente) o HUD ou as telas de menu/pausa/fim de jogo.

A máquina de estados é deliberadamente simples (um único enum), pois o jogo
tem poucas telas. Para um jogo com mais telas (inventário, loja, múltiplos
níveis), o recomendado seria evoluir para o padrão *State* com uma classe por
estado.

## Entidades e IA dos inimigos

`entities/enemy.py` (e, com as constantes de `config3d`, `entities3d/enemy3d.py`)
implementa uma máquina de estados local por inimigo (`EntityState`):

```
          jogador no raio de visão (ENEMY_SIGHT_RANGE) e sem parede no caminho
   IDLE ─────────────────────────────────────────────────────► CHASING ◄──┐
    ▲                                                             │  ▲     │
    │                         jogador entra em ENEMY_ATTACK_RANGE │  │     │ volta a
    │                                                             ▼  │     │ vê-lo
    │                                                          ATTACKING   │
    │                                                             │        │
    │               perde a linha de visão ou sai do raio (de CHASING ou   │
    │               ATTACKING): guarda a última posição vista              │
    │                                                             ▼        │
    └──── ENEMY_MEMORY_DURATION (5 s) sem rever o jogador ──── SEARCHING ──┘

            vida chega a zero (qualquer estado) ──► DEAD
```

A cada chamada de `Enemy.update`, o inimigo:

1. Decrementa seu temporizador de ataque (`_attack_timer`).
2. Mede a distância até o jogador.
3. **Com o jogador visível** (dentro de `ENEMY_SIGHT_RANGE` e sem parede no
   caminho, via `Level.has_line_of_sight`; a distância é testada primeiro por
   ser mais barata): guarda uma **cópia** da posição do jogador em
   `last_seen_position`, renova a memória para `ENEMY_MEMORY_DURATION` e
   decide entre atacar (`ENEMY_ATTACK_RANGE`) e perseguir em linha reta
   (colisão por eixo, mesmo princípio do `Player.move`).
4. **Sem visão e sem memória**: fica em `IDLE` (nunca viu o jogador, ou já desistiu).
5. **Sem visão, com memória** (`SEARCHING`): desconta o tempo de memória; no
   primeiro passo calcula a rota até a última posição vista com
   `world.navigation.find_path` (BFS em 4 direções) e passa a segui-la — centro
   de cada tile intermediário e, por fim, o ponto exato onde viu o jogador. Ao
   chegar, fica ali "procurando" até a memória acabar. Quando o tempo (contado
   desde que perdeu o jogador de vista) chega a zero, apaga a memória e volta a
   `IDLE`. Se não houver rota, espera parado até desistir.

No 3D o inimigo também se vira para o próximo ponto da rota e balança ao andar
em `SEARCHING`, como em `CHASING`.

**Navegação (`world/navigation.py`)**: `find_path(level, start, goal)` devolve
a lista de tiles do caminho mais curto (incluindo início e fim) ou `None` se
início/fim forem parede ou se não houver caminho. Só vizinhos ortogonais, para
que a rota não corte quinas onde a colisão circular travaria. BFS basta com
custo 1 por tile e mapas de 16x16; trocar por A* se surgirem mapas grandes ou
custos por tile.

O método retorna a quantidade de dano causado neste frame — o `Game` é quem
decide o que fazer com esse valor (aplicar ao `Player`), mantendo o `Enemy`
desacoplado da entidade `Player` em termos de mutação de estado.

## Sistema de colisão

`world/level.py`, classe `Level`. A colisão é feita por **amostragem de
pontos**: para um círculo de raio `r` centrado em uma posição, testamos se os
quatro pontos cardeais (`±r` em X e Y) caem sobre uma célula sólida. Essa é
uma aproximação simples (não é uma circunferência perfeita), mas é
suficiente para corredores e salas ortogonais como as usadas neste jogo, e é
extremamente barata computacionalmente.

`Player.move` e `Enemy._chase` testam cada eixo **separadamente** (primeiro
X, depois Y) em vez de testar o vetor de movimento combinado — isso é o que
permite "deslizar" suavemente ao longo de uma parede ao se mover na diagonal,
em vez de travar completamente.

## Tipagem estática

O projeto usa `from __future__ import annotations` em todos os módulos e é
validado com `mypy --strict`. Diretrizes seguidas:

- Toda função pública tem tipos de parâmetro e retorno explícitos.
- `dataclass(slots=True)` é usado em `Vector2` e `RayHit` para reduzir
  overhead de memória e deixar os atributos explícitos.
- `Final` é usado em `config.py` para constantes que nunca devem ser
  reatribuídas.
- `ignore_missing_imports` é configurado no `pyproject.toml` para `pygame.*` e
  `moderngl.*` (stubs incompletos). Em `engine3d/gl_utils.py` há dois
  `# type: ignore[union-attr]` isolados nos helpers `set_uniform`/`write_uniform`,
  porque `Program.__getitem__` do moderngl retorna uma união de tipos; todo o
  resto do código chama esses helpers e permanece totalmente tipado.

## Estratégia de testes

A suíte (`tests/`, executada com `pytest`) é dividida por módulo:

- `test_raycaster.py`: valida o algoritmo DDA contra salas sintéticas
  simples, onde a distância esperada pode ser calculada manualmente.
- `test_level.py`: valida consultas de tile e colisão circular.
- `test_player.py`: valida movimento, colisão, vida e rotação.
- `test_enemy.py`: valida as transições de estado da IA (idle → chasing →
  attacking → dead), o cooldown de ataque, que paredes bloqueiam perseguição
  e ataque (linha de visão) e a memória: vai até a última posição vista,
  contorna a parede pela abertura, retoma a perseguição ao rever o jogador e
  desiste após `ENEMY_MEMORY_DURATION`. `test_enemy3d.py` repete os mesmos casos.
- `test_navigation.py`: o caminho contorna paredes (e é o mais curto), não há
  caminho para tile isolado nem de/para parede, e todo spawn do Nível 1 tem
  rota até o início.
- `test_weapon.py`: valida consumo de munição, cooldown de tiro, o cone de
  mira do hitscan e o bloqueio do tiro por paredes (linha de visão).
- Motor 3D: `test_camera3d.py`, `test_player3d.py`, `test_enemy3d.py`,
  `test_weapon3d.py`, `test_primitives_and_level_builder.py` e `test_math3d.py`
  (matrizes 4x4: identidade, translação, rotações, look-at e perspectiva).
  `test_weapon3d.py` cobre a caixa de acerto: mira nivelada na altura da
  cabeça acerta, pernas de perto acertam, acima da cabeça ou ao lado erra, o
  mais próximo de dois alinhados leva o tiro, e o marcador de acerto expira.
- `test_audio.py`: todo efeito é `int16` mono, audível, sem saturar e sem
  estalo no início; a síntese é determinística e acompanha a taxa de
  amostragem; o `SoundPlayer` fica mudo (sem erro) quando o mixer não abre e
  carrega todos os efeitos com o driver de áudio `dummy`.
- `test_gl_smoke.py`: cria um contexto OpenGL *standalone*, desenha o nível num
  framebuffer fora da tela e confere que há pixels iluminados. É ignorado
  automaticamente quando a máquina não consegue criar um contexto GL 3.3.
- `test_bench.py`: estatísticas do `scripts/bench.py` (mediana/p95), que o
  cenário de perseguição realmente persegue, que o benchmark de CPU roda sem
  janela e grava/compara JSON, e que o pacote não importa o script.

Nenhum teste depende de uma janela gráfica real — todos operam diretamente
sobre a lógica (`Level`, `Player`, `Enemy`, `Weapon`), o que os torna rápidos
(toda a suíte roda em frações de segundo) e executáveis em CI sem precisar de
um display virtual. Caso queira testar a camada de renderização/`pygame` em
si, rode com a variável de ambiente `SDL_VIDEODRIVER=dummy` para um driver de
vídeo "fantasma" sem necessidade de tela física.

## Guia de extensão

### Adicionar um novo nível

1. Crie uma nova matriz em `world/map_data.py` (siga o padrão de `LEVEL_1`:
   bordas fechadas com `1`, espaços livres com `0`).
2. Defina a posição inicial do jogador e os pontos de spawn dos inimigos.
3. Troque as referências usadas em `Game.__init__`/`Game._restart` (ou,
   melhor ainda, generalize `Game` para aceitar um índice/objeto de nível,
   permitindo progressão entre múltiplos níveis).

### Adicionar um novo tipo de inimigo

`Enemy` já é parametrizado pelas constantes em `config.py`
(`ENEMY_MOVE_SPEED`, `ENEMY_ATTACK_DAMAGE` etc.). Para variantes mais fortes
ou mais rápidas, o caminho mais simples é:

- Adicionar novos parâmetros opcionais ao `__init__` de `Enemy` (com valores
  padrão iguais às constantes atuais, para não quebrar o código existente).
- Ou criar uma subclasse (`class BruteEnemy(Enemy)`) sobrescrevendo apenas o
  necessário.

### Adicionar uma nova arma

Siga o padrão de `Weapon`: um cooldown (`WEAPON_FIRE_COOLDOWN`), um alcance
(`WEAPON_RANGE`) e uma lógica de seleção de alvo. Para armas com
**projéteis reais** (em vez de hitscan instantâneo), crie uma classe
`Projectile` com posição e velocidade próprias (reaproveitando `Vector2`) e
atualize sua posição a cada frame em `Game._update`, verificando colisão
contra paredes (`Level.is_wall`) e inimigos.

### Adicionar texturas reais (em vez de cores sólidas)

O `RayHit.wall_x` já calcula a posição fracionária do impacto na parede —
exatamente o que se precisa para mapear a coluna correta de uma textura.
Bastaria, em `renderer.py`, substituir o preenchimento de cor sólida por uma
amostragem de pixels de uma imagem carregada via `pygame.image.load`.

## Limitações conhecidas e possíveis evoluções

- **Sem texturas de imagem**: paredes e inimigos usam cores sólidas
  sombreadas por distância, não texturas bitmap. Isso é intencional para
  manter o projeto livre de assets binários, mas a arquitetura já suporta
  texturas (ver seção anterior).
- **Colisão por amostragem de pontos**: suficiente para mapas ortogonais
  simples, mas não é uma verdadeira detecção de colisão círculo-vs-segmento.
- **Perseguição em linha reta**: enquanto vê o jogador o inimigo anda reto até
  ele e pode travar em quinas (a rota da grade só é usada ao procurar).
- **IA simples**: não há visão em cone (o inimigo enxerga em 360°), não reage a
  tiros vindos de fora do seu alcance de visão e não se comunica com outros
  inimigos.
- **Um único nível jogável por padrão**: a arquitetura suporta múltiplos
  níveis (ver "Adicionar um novo nível"), mas a progressão entre eles ainda
  não está implementada no `Game`.

---

## Motor 3D (OpenGL 3.3 Core via `moderngl`)

### Visão geral do pipeline

```
grid 2D (map_data)
        │
        ▼
world3d/level_builder  ──►  arrays numpy (posição, normal, uv)
        │                           │
        │                           ▼
        │                    engine3d/mesh (VBO + VAO)
        │                           │
engine3d/texture                    │
(Pillow procedural) ──► moderngl.Texture
        │                           │
        └────────────────────► renderer3d.Renderer3D
                                    │
                    ┌───────────────┼───────────────────┐
                    ▼               ▼                   ▼
             draw_level        draw_enemies    draw_weapon_viewmodel
          (shader texturizado) (shader cor/vértice)   (idem)
                    │
                    ▼
             OverlayRenderer  ──► HUD (pygame.Surface → GL texture)
                    │
                    ▼
              pygame.display.flip()
```

### Shaders (engine3d/shaders.py)

Três programas GLSL, mantidos como strings Python:

**LIT_TEXTURED** — geometria do nível: recebe posição/normal/UV, aplica
iluminação Phong simplificada (difuso + especular Blinn-Phong), atenuação
quadrática da lanterna do jogador e neblina exponencial por distância.

**LIT_VERTEX_COLOR** — geometria sem textura (inimigos, arma): mesmo modelo
de iluminação, mas a cor base vem de um atributo por vértice em vez de uma
amostra de textura. O uniform `u_emissive` permite que partes "brilhantes"
(olhos, clarão de disparo) ignorem parcialmente a iluminação da cena.

**SCREEN_QUAD** — overlay 2D: posiciona um quad em coordenadas de pixel
(origem no topo-esquerda, sem view/projection) e o texturiza com blending
alfa. Usado para HUD, menus e a mira.

### Matemática de matrizes (engine3d/math3d.py)

Funções puras em NumPy (`identity`, `translation`, `rotation_x/y`, `look_at`,
`perspective`) que substituem a biblioteca `pyrr` (sem manutenção e com avisos de
depreciação no NumPy 2.5+). A convenção é de **vetores-linha** (`v' = v @ M`, translação
na última linha); como o NumPy é row-major e o OpenGL lê column-major, os bytes da matriz
chegam aos shaders já na convenção de vetores-coluna. Compor transformações da esquerda
para a direita: `rotation @ translation` gira o objeto em torno da própria origem e depois
o posiciona no mundo. A implementação foi validada numericamente contra o `pyrr` antes
da remoção.

### Geometria procedural (engine3d/primitives.py)

Toda a geometria é gerada em tempo de execução com `numpy` — nenhum arquivo
`.obj` ou `.fbx` é carregado. As primitivas básicas são:

- `quad_textured` / `floor_quad` / `ceiling_quad` / `wall_quad_x` /
  `wall_quad_z`: faces planas para o nível.
- `box_colored`: caixa de 6 faces com cor por vértice (torso, cabeça, corpo
  da arma).
- `cylinder_colored`: cilindro com tampas opcionais (pernas, braços, cano).
- `translate`: desloca as colunas de posição de um array de vértices, sem
  tocar nas normais ou cores — permite montar objetos compostos gerando cada
  parte na origem e depois posicionando-a.

### Construção do nível (world3d/level_builder.py)

`build_level_geometry` percorre o mesmo grid 2D usado no motor de
raycasting. Para cada célula sólida, emite uma face de parede apenas nos
lados que façam fronteira com uma célula livre (as faces internas entre duas
paredes nunca seriam visíveis e seriam triângulos desperdiçados). O resultado
é um dicionário `tile_value → array de vértices`, que o `Renderer3D` sobe
para a GPU como uma malha por material.

### Câmera e movimento (entities3d/camera.py, entities3d/player3d.py)

A câmera livre usa `yaw` (giro horizontal, ângulo em radianos) e `pitch`
(inclinação vertical, limitado a ±89°). O `forward_flat` ignora o pitch —
é o vetor de movimento no plano XZ — garantindo que o jogador não "voe"
para cima/baixo ao caminhar enquanto olha para o teto.

O movimento continua usando a mesma estratégia de colisão por eixo separado
do motor 2.5D (`Level.can_move_to`), sem qualquer duplicação de lógica.

### Tiro e caixa de acerto (entities3d/weapon3d.py)

O tiro 3D é um raio que sai do olho do jogador na direção `camera.forward`
(com `pitch`). Cada inimigo vivo tem uma caixa de acerto alinhada aos eixos:
`ENEMY_HITBOX_HALF_WIDTH` (0,35 tile) para cada lado no plano XZ e, na
vertical, do chão (`y = 0`) ao topo da cabeça (`ENEMY_TOTAL_HEIGHT`). O teste
raio-caixa usa o método das fatias (`_ray_box_entry_distance`); vence o
inimigo atingido mais perto, até `WEAPON_RANGE`. Paredes entre o olho e o
ponto atingido (no plano do mapa) bloqueiam o tiro.

Até a 0.3.0 o acerto exigia que a mira ficasse a 4° do **ponto central** do
inimigo (na cintura). Como o olho fica a 1,7 e o centro a 0,89, mirar reto
errava qualquer inimigo a menos de ~12 tiles: na prática, não dava para
eliminá-los. A caixa é uma aproximação (não gira com o inimigo e cobre o
espaço entre os braços), mas acompanha o que o jogador vê.

Um tiro que acerta liga `Weapon3D.is_showing_hit_marker` por
`HIT_MARKER_DURATION` (0,15 s); o HUD pinta a mira de vermelho nesse tempo.

### Áudio procedural (audio/)

Todos os sons são sintetizados em código, sem arquivos em `assets/sounds/`:

- `audio/synth.py` (só NumPy, sem `pygame`): `SoundEffect` (tiro, acerto,
  morte do inimigo, alerta do inimigo, dano no jogador, clique sem munição) e
  `synthesize(efeito, taxa)`, que monta cada som com senoides, dente de
  serra, ruído com semente fixa e envelopes de decaimento, normaliza o pico
  para `AUDIO_PEAK_AMPLITUDE` e aplica uma rampa de 2 ms contra estalos.
- `audio/player.py`: `SoundPlayer` abre o `pygame.mixer` (44,1 kHz, 16 bits,
  estéreo, buffer de 512 amostras), sintetiza cada efeito **uma vez** na taxa
  real do mixer e depois só toca. Sem dispositivo de áudio, ou com um formato
  diferente de 16 bits, fica mudo: `play` não faz nada e o jogo segue.
- `Game`/`Game3D` escolhem o som a partir do resultado das ações (tiro
  disparado, alvo vivo ou morto, dano recebido, inimigo que estava `IDLE` e
  passou a perseguir/atacar). A regra de jogo continua nas entidades; o loop
  só traduz o resultado em som.

As constantes de áudio (`AUDIO_*`) ficam em `config.py`, compartilhadas
pelos dois motores.

### Suporte a macOS e HiDPI

- `GL_CONTEXT_FORWARD_COMPATIBLE_FLAG` é necessário no macOS para obter um
  contexto OpenGL 3.3+ "core profile" válido.
- Após criar o contexto, `ctx.screen.size` é lido para obter o tamanho real
  do framebuffer, que pode ser o dobro do tamanho lógico da janela em
  monitores Retina. Esse valor é armazenado em `GLWindow.drawable_size` e usado
  apenas no aspect ratio da câmera. O `OverlayRenderer` (HUD/menus) trabalha em
  coordenadas **lógicas** (`SCREEN_WIDTH` x `SCREEN_HEIGHT`): o viewport do
  OpenGL escala essas coordenadas para o framebuffer real automaticamente.
- O mouse só é capturado/ocultado durante `GameMode.PLAYING`; no menu, pausa e
  fim de jogo o cursor é liberado.
- O fallback de MSAA garante que o jogo abra mesmo em renderizadores de
  software (Mesa llvmpipe, VMware, etc.) que não suportam multisampling em
  modo core profile.

---

## Benchmark reproduzível (`scripts/bench.py`)

Script sem janela que mede, por chamada, **mediana e p95** (mais média e
mínimo) dos trechos que pesam num frame:

| Trecho | O que mede |
|--------|------------|
| `raycast_2d` | `cast_rays_for_frame` (320 raios DDA) na posição inicial do Nível 1 |
| `frame_2d (cena + HUD)` | `render_frame` + `hud.draw_hud` numa `pygame.Surface` 1024x640 |
| `hud3d_cpu (montagem)` | Construção das superfícies do HUD 3D + conversão para bytes RGBA (sem GPU) |
| `ai_2d/ai_3d idle` | 60 passos (1 s de jogo, `dt = 1/60`) dos 4 inimigos, jogador no início (ninguém o vê) |
| `ai_2d/ai_3d chase` | Idem, jogador em `(3.5, 8.5)`: um inimigo o vê e persegue (LOS + movimento) |
| `ai_2d/ai_3d lost` | Um passo (fora do tempo) com o jogador visível em `(3.5, 8.5)`; depois ele "some" para o início e mede-se 1 s do que a IA faz sem vê-lo (memória + rota desde a 0.3.0) |
| `scene_3d gl WxH` | Nível + inimigos + arma num framebuffer fora da tela, incluindo `ctx.finish()` |
| `hud3d_gl (montagem + upload)` | `hud3d.draw_hud` completo (superfícies → texturas → quads), com `ctx.finish()` |

As linhas `gl` só aparecem se a máquina criar um contexto OpenGL 3.3
*standalone*; sem GL o script mede só a CPU. Os cenários são determinísticos
(posições fixas, passo fixo, estado reiniciado fora do tempo a cada amostra).

**Regras de camada.** `scripts/` fica fora do pacote: nada em `src/iron_reaper`
o importa (`tests/test_bench.py` verifica isso), e ele consome as camadas como
um cliente, igual a `tests/`. A única exceção são os construtores privados do
HUD 3D (`hud3d._build_*`), usados para isolar o custo de CPU sem GL.

**Como comparar antes e depois de uma mudança**

```bash
uv run python scripts/bench.py --json antes.json        # 1. antes de mexer
# ... faça a mudança ...
uv run python scripts/bench.py --compare antes.json     # 2. depois: colunas Δ mediana / Δ p95
uv run python scripts/bench.py --gl-size 2048x1280      # cena 3D no tamanho de uma tela Retina
```

- Use a **mesma máquina**, na tomada, com o mínimo de apps abertos; o script
  avisa quando a base veio de outra CPU.
- Compare **medianas**. Rode cada lado 2–3 vezes: nas medições abaixo, as
  medianas de CPU repetiram com ±3%, mas o p95 variou até ~35% e as linhas `gl`
  oscilaram até 40% na mediana (clock/energia da GPU). Diferença menor que essa
  variação não é ganho nem perda.
- `--iterations` (padrão 300) e `--warmup` (padrão 30) controlam as amostras;
  as medições registradas usam `--iterations 1000 --warmup 100`.
- Resultados de referência ficam em `docs/benchmarks/<versão>-<so>-<cpu>.json`.

**Medições registradas — 0.2.2, MacBook (Mac17,3) Apple M5, 16 GB, macOS 27.2
(build 26B123), na tomada; Python 3.12.13, pygame-ce 2.5.7, NumPy 2.5.0,
moderngl 5.12.0; GL `4.1 Metal - 91.7`.** Duas execuções seguidas (as duas
janelas do jogo estavam abertas no menu, ~8% e ~18% de um núcleo); arquivo
completo em `docs/benchmarks/0.2.2-macos27.2-m5.json` (execução 1).

| Trecho (ms por chamada) | Mediana (exec. 1 / 2) | p95 (exec. 1 / 2) |
|-------------------------|-----------------------|-------------------|
| `raycast_2d` | 0,220 / 0,217 | 0,246 / 0,246 |
| `frame_2d (cena + HUD)` | 1,039 / 1,070 | 1,108 / 1,241 |
| `hud3d_cpu (montagem)` | 0,135 / 0,136 | 0,151 / 0,152 |
| `ai_2d idle` (60 passos) | 0,536 / 0,541 | 0,576 / 0,620 |
| `ai_2d chase` (60 passos) | 0,378 / 0,377 | 0,410 / 0,404 |
| `ai_3d idle` (60 passos) | 0,545 / 0,550 | 0,596 / 0,612 |
| `ai_3d chase` (60 passos) | 0,541 / 0,553 | 0,587 / 0,794 |
| `scene_3d gl 1024x640` | 0,483 / 0,288 | 1,740 / 0,371 |
| `hud3d_gl 1024x640` | 0,446 / 0,443 | 1,033 / 0,623 |
| `scene_3d gl 2048x1280` (exec. separada) | 0,871 | 1,291 |

Leitura: a IA custa ~9 µs por passo para 4 inimigos (0,54 ms / 60), menos de
0,1% de um frame de 16,7 ms. O custo vem quase todo de `Level.has_line_of_sight`
(amostragem a cada 0,1 tile, parando na primeira parede): no `ai_2d idle` três
inimigos estão dentro do alcance de visão (8 tiles) e fazem a checagem; no
`ai_2d chase` dois estão além do alcance e saem cedo pela distância. No 3D o
alcance é 9 tiles, então três inimigos checam a visão nos dois cenários e os
tempos ficam iguais. Os números antigos (Linux, Mesa llvmpipe) não são comparáveis:
outra máquina e outro método.

**Marco 3 (memória + pathfinding), antes x depois — mesma máquina, janelas do
jogo fechadas, `--no-gl --iterations 1000 --warmup 100`.** "Antes" é o código
do commit `91b0028` (0.2.3) rodado com o `scripts/bench.py` atual
(`PYTHONPATH` apontando para uma cópia extraída com `git archive`); duas
execuções de cada lado. Arquivo do "depois": `docs/benchmarks/0.3.0-macos27.2-m5-cpu.json`.

| Trecho (mediana, ms) | Antes (0.2.3) | Depois (0.3.0) | Δ mediana |
|----------------------|---------------|----------------|-----------|
| `ai_2d idle` | 0,531 / 0,531 | 0,534 / 0,540 | +0,5% / +1,8% |
| `ai_2d chase` | 0,374 / 0,373 | 0,385 / 0,386 | +3,1% / +3,6% |
| `ai_2d lost` | 0,530 / 0,532 | 0,624 / 0,626 | +17,7% / +17,8% |
| `ai_3d idle` | 0,540 / 0,539 | 0,544 / 0,548 | +0,8% / +1,6% |
| `ai_3d chase` | 0,534 / 0,534 | 0,547 / 0,553 | +2,4% / +3,4% |
| `ai_3d lost` | 0,541 / 0,541 | 0,639 / 0,646 | +18,3% / +19,6% |

Os Δ comparam cada execução com a base correspondente. Leitura: o custo novo
aparece só quando um inimigo está procurando — cerca de +0,1 ms por segundo de
jogo, ~1,6 µs por passo para o inimigo que segue a rota (antes ele parava em
`IDLE`). `idle` e `chase` subiram até +3,6%, perto do ruído medido (±3%); não
dá para afirmar diferença ali. A BFS roda uma vez por perda de visão, não a
cada frame.

---

## Camadas e regras de dependência

Os imports seguem uma hierarquia estrita (de baixo para cima). Um módulo só
pode importar de camadas **iguais ou inferiores**.

| Camada | Módulos | Pode importar | Regras |
|--------|---------|---------------|--------|
| 0 | `types.py`, `config.py`, `config3d.py` | nada interno | Só tipos e constantes (`Final`). Sem lógica. |
| 1 | `world/` (`level.py`, `map_data.py`, `navigation.py`) | camada 0 | Fonte única da verdade sobre paredes, colisão e linha de visão. Sem `pygame`/`moderngl`. |
| 2a | `engine3d/` utilitários: `math3d`, `primitives`, `gl_utils`, `mesh`, `shaders`, `texture`; `engine/raycaster.py`; `audio/synth.py` | camadas 0–1 | **Não** importam `entities*`, `ui*` nem `game*`. `audio/synth.py` também não importa `pygame`. |
| 2b | `entities/`, `entities3d/` | camadas 0–1 e utilitários 2a (`math3d`, `primitives`) | Lógica pura e testável sem display: **proibido** importar `pygame`/`moderngl`. |
| 3 | `engine/renderer.py`, `engine3d/renderer3d.py`, `world3d/level_builder.py`, `ui/`, `ui3d/`, `audio/player.py` | camadas 0–2 | `renderer3d.py` é o único módulo de `engine3d/` que conhece `entities3d/`. `audio/player.py` só conhece `audio/synth.py` e `config`. |
| 4 | `game.py`, `game3d.py`, `main*.py` | tudo | Único lugar que lê teclado/mouse e orquestra o loop. |
| — | `tests/`, `scripts/` (fora do pacote) | API das camadas 0–3 | Consumidores: **nada** em `src/` importa deles. |

Consequências práticas:

- Tudo até a camada 2b é testável **sem janela e sem GPU** (é a base da suíte).
  Só `tests/test_gl_smoke.py` precisa de contexto OpenGL e se ignora sozinho.
- Regra de jogo nova (dano, munição, IA) vai em `entities*/` ou `world/`, nunca
  em `game*.py` nem em renderizador.
- Não crie dependência de `world/` para `entities*/`: o mapa não conhece quem o habita.

---

## Convenções e armadilhas

**Eixos e ângulos**
- Mapa 2D `(x, y)` ↔ mundo 3D `(x, z)`; **Y é "para cima"** no 3D.
  `Enemy3D.position.y` é, portanto, a coordenada **Z** do mundo.
- Ângulo 2D: `0` = leste (+x). Câmera 3D: `forward = (sin yaw, -cos yaw)` no
  plano XZ, então `yaw = 0` olha para **-Z (norte)**. Para converter:
  `yaw = angulo_2d + π/2` (ver `_PLAYER_START_YAW` em `game3d.py`).

**Matrizes (`engine3d/math3d.py`)**
- Convenção de **vetores-linha**: `v' = v @ M`, translação na última linha.
- `A @ B` aplica **A primeiro, depois B**. Modelo de um objeto:
  `rotation @ translation` (gira na própria origem e depois posiciona).
- Para o shader: `matriz.astype("f4")` + `write_uniform(...)` (bytes row-major;
  o OpenGL os lê como column-major e o resultado é a convenção usual dos shaders).
- Mudou algo em matrizes? Confira `tests/test_math3d.py` e o `test_enemy3d.py`.

**Coordenadas de tela**
- O HUD/overlay usa coordenadas **lógicas** (`SCREEN_WIDTH` x `SCREEN_HEIGHT`).
  O tamanho real do framebuffer (`GLWindow.drawable_size`, 2x em Retina) só
  entra no cálculo do aspect ratio da projeção.

**Mapas**
- `0` = livre; `>= 1` = parede (o valor escolhe o material). Todo mapa deve ser
  **cercado por paredes** (`Level.is_wall` usa `int()`, que trunca coordenadas
  negativas para 0).
- Todo spawn precisa estar em tile livre **e alcançável** a partir do início —
  `tests/test_map_data.py` valida isso para o Nível 1; replique para novos níveis.

**Combate**
- `Weapon*.fire(player, enemies, level)`: **sempre passe `level`** — sem ele o
  tiro ignora paredes (o parâmetro é opcional só por compatibilidade).
- A IA dos inimigos só persegue/ataca com linha de visão (`Level.has_line_of_sight`).
  Ao perdê-la entra em `SEARCHING`: vai pela grade até a última posição vista e
  desiste após `ENEMY_MEMORY_DURATION` (5 s). Guarde **cópias** de `Vector2`
  (`player.position` é mutável e muda no próximo frame).

**Entrada**
- O mouse só é capturado em `GameMode.PLAYING` (`_sync_mouse_capture`). Novos
  modos de jogo precisam ser considerados nessa função.
- Atirar: botão esquerdo do mouse **ou** `ESPAÇO`, ambos só em `PLAYING`.

**Áudio**
- Nunca chame `pygame.mixer` fora de `audio/player.py`; toque sons com
  `SoundPlayer.play(SoundEffect.X)`. Ele já é mudo quando não há áudio, então
  o chamador não precisa checar nada.
- Novo efeito: acrescente ao `SoundEffect`, escreva o sintetizador em
  `audio/synth.py` e registre-o em `_SYNTHESIZERS` (o teste parametrizado
  passa a cobri-lo sozinho).

**Estilo**
- Identificadores em inglês; docstrings, comentários e commits em português.
- Sem `Any` implícito. Os únicos `# type: ignore` vivem em `engine3d/gl_utils.py`.

---

## Decisões de arquitetura

| # | Decisão | Motivo | Quando reconsiderar |
|---|---------|--------|---------------------|
| 1 | Dois motores sobre um núcleo comum (`world/`) | Mantém o 2.5D como fallback sem GPU e garante um núcleo de jogo testável | Quando o 2.5D deixar de ter utilidade (ex.: removê-lo e deixar só o 3D) |
| 2 | `pygame-ce` só para janela/entrada/relógio + `moderngl` para desenho | API moderna e pequena; mesma base de entrada nos dois motores | Se precisar de áudio/gamepad avançado ou de janelas HiDPI mais controladas (considerar `glfw`/SDL direto) |
| 3 | OpenGL **3.3 Core** + flag forward-compatible | O macOS só oferece contextos core até 4.1 e exige essa flag; 3.3 cobre Linux/macOS/Windows | Se um recurso exigir GL 4.x (compute, etc.) |
| 4 | Assets **procedurais** (Pillow/NumPy) e `assets/` vazio | Repositório sem binários e sem problemas de licença | Ao adotar texturas/sons reais (documentar a licença de cada um) |
| 5 | `math3d` próprio em NumPy (sem `pyrr`) | `pyrr` está sem manutenção e emite avisos com NumPy 2.5+ | Se o conjunto de operações crescer muito (ex.: quaternions) |
| 6 | Hitscan: no 2.5D, cone de mira no plano; no 3D, raio contra a caixa de acerto do inimigo (desde a 0.4.0). Linha de visão por amostragem (passo 0,1 tile) | Simples e acompanha o que o jogador vê; suficiente para paredes de 1 tile | Paredes finas, mapas grandes ou projéteis reais: trocar por DDA/ray cast exato; inimigos de formatos variados: caixas por parte do corpo |
| 9 | Áudio **sintetizado** (`audio/synth.py`) tocado pelo `pygame.mixer`, mudo quando não há dispositivo | Sem arquivos de som nem licenças; o jogo nunca falha por falta de áudio | Ao precisar de trilha/sons gravados (documentar licenças) ou de áudio posicional 3D |
| 7 | Tipagem `strict` + helpers em `gl_utils` | O `moderngl` expõe uniforms como uniões de tipos; isolar o `type: ignore` mantém o resto limpo | Se o `moderngl` publicar stubs melhores |
| 8 | Conteúdo 100% original (sem marcas/IP de terceiros) | Licença MIT limpa e identidade própria (heavy metal / horror gótico) | Nunca: vale para toda arte, texto e nomes |

---

## Roadmap

Prioridades sugeridas (do mais para o menos urgente). Cada item deve nascer
com testes e atualização desta documentação.

**P0 — Validação**
- Mac real (Apple M5, macOS 27.2): suíte, smoke GL e benchmark verificados na
  0.2.3; as janelas abrem. Falta confirmar **visualmente** Retina/HUD, MSAA e
  captura de mouse, e confirmar o primeiro run do CI (Linux + macOS).

**P1 — Jogabilidade central**
- ~~IA com linha de visão~~ (0.2.2) e ~~memória da última posição + pathfinding
  em grade~~ (0.3.0). Próximo, se fizer falta: usar a rota também na
  perseguição (quinas) e reagir a tiros recebidos fora da visão.
- **Vários níveis** + carregador de mapas (ex.: arquivos de dados) e progressão
  (`Game`/`Game3D` hoje só têm o Nível 1).
- Itens coletáveis (vida/munição), portas e chaves.
- Reduzir a duplicação entre `Game` e `Game3D` (loop, estados, captura de mouse)
  com uma base comum, sem acoplar os renderizadores.

**P2 — Conteúdo e polimento**
- ~~Efeitos sonoros~~ (0.4.0, procedurais em `audio/`). Falta: passos,
  trilha, volume/mudo configurável e som posicional (esquerda/direita, distância).
- Texturas/sprites reais com pipeline de assets e licenças documentadas.
- Mais armas e tipos de inimigo; efeitos de partículas.
- Configurações do usuário (sensibilidade, resolução, tela cheia) via arquivo/CLI.
- Testes headless do loop (`SDL_VIDEODRIVER=dummy`).

**P3 — Desempenho e distribuição**
- ~~Benchmark reproduzível~~ (feito na 0.2.3: `scripts/bench.py`). Use-o antes
  e depois de qualquer otimização.
- Instancing/frustum culling, atlas de texturas.
- Publicação (`uvx iron-reaper-3d` / PyPI) e releases no GitHub.
