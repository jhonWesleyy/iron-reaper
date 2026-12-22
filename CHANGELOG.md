# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
Versionamento: [SemVer](https://semver.org/lang/pt-BR/)

## [Não lançado]

### Alterado

- URLs do GitHub apontam para `jhonWesleyy/iron-reaper` (antes, o placeholder
  `SEU_USUARIO`).

### Corrigido

- CI no Linux com Python 3.14: o `glcontext` não tem wheel para essa versão e a
  compilação falhava sem os cabeçalhos do X11. O workflow agora instala
  `libx11-dev`; README explica o mesmo requisito para quem instala no Linux.

## [0.4.0] - 2026-12-19

### Corrigido

- **Tiro 3D não eliminava inimigos na prática**: só acertava com a mira a 4°
  do ponto central do inimigo (na cintura). Mirando reto, o tiro errava
  qualquer inimigo a menos de ~12 tiles, e cabeça e pernas de perto também
  erravam. Agora o tiro é um raio contra uma caixa de acerto do chão ao topo da
  cabeça (`ENEMY_HITBOX_HALF_WIDTH` = 0,35 tile); paredes até o ponto atingido
  continuam bloqueando. Removido `WEAPON_AIM_CONE_DEGREES`.
- O clique esquerdo do mouse não disparava (só `ESPAÇO`). Agora os dois
  disparam, nos dois motores; menus e README atualizados.

### Adicionado

- Áudio procedural nos dois motores, sem arquivos de som: tiro, acerto, morte
  do inimigo, alerta (inimigo parado que avista o jogador), dano no jogador e
  clique sem munição. `audio/synth.py` gera os sons com NumPy; `audio/player.py`
  (`SoundPlayer`) toca via `pygame.mixer` e fica mudo, sem erro, quando não há
  dispositivo de áudio. Constantes `AUDIO_*` em `config.py`.
- Marcador de acerto no 3D: a mira fica vermelha por `HIT_MARKER_DURATION`
  (0,15 s) depois de um tiro que acertou.
- Testes: caixa de acerto (cabeça com mira nivelada, pernas de perto, acima da
  cabeça e ao lado erram, alvo mais próximo, marcador) e áudio (formato, pico,
  determinismo, taxa de amostragem, sem estalo, fallback mudo, driver dummy).

## [0.3.0] - 2026-11-09

### Adicionado

- Memória dos inimigos (2D e 3D): ao perder o jogador de vista, o inimigo entra
  no novo estado `SEARCHING`, vai até a última posição em que o viu e continua
  procurando; volta a `IDLE` após `ENEMY_MEMORY_DURATION` (5 s, em `config.py`
  e `config3d.py`) sem revê-lo. Se o vir de novo, retoma a perseguição.
- `world/navigation.py`: caminho mais curto em grade (BFS, 4 direções) usado
  na procura para contornar paredes, sem `pygame`/`moderngl`.
- Testes: navegação (contorna parede, tile isolado, spawns do Nível 1) e
  memória nos dois motores (vai até a última posição, contorna a parede,
  retoma a perseguição, desiste após o tempo).
- Benchmark: cenário `ai_*d lost` (inimigo que perdeu o jogador de vista) e
  medições antes/depois em `docs/ARCHITECTURE.md`.

### Alterado

- No 3D, o inimigo se vira para onde anda e balança também ao procurar.
- O passo de movimento do inimigo não ultrapassa mais o ponto de destino.
- Custo medido (Apple M5): `ai_*d lost` +18–20% na mediana (~+0,1 ms por
  segundo de jogo); `idle` e `chase` até +3,6%, perto do ruído (±3%).

## [0.2.3] - 2026-11-09

### Adicionado

- `scripts/bench.py`: benchmark sem janela (fora do pacote) com mediana e p95
  do raycasting, do frame 2.5D, da montagem do HUD 3D, da IA dos inimigos
  (2D e 3D, cenários parado e perseguindo) e, com contexto OpenGL, da cena 3D e
  do HUD 3D num framebuffer fora da tela. Grava JSON (`--json`) e compara com
  um resultado anterior (`--compare`).
- Primeiras medições reais em Mac (Apple M5, macOS 27.2) em
  `docs/ARCHITECTURE.md` e `docs/benchmarks/0.2.2-macos27.2-m5.json`.
- `tests/test_bench.py` (5 testes): estatísticas, cenário de perseguição,
  execução sem janela e garantia de que o pacote não importa o script.

### Alterado

- `mypy` passa a checar também `scripts/` (CI, `CLAUDE.md`, `CONTRIBUTING.md`).
- README: "Compatível com macOS" trocado por "Projetado para macOS" e tabela de
  verificação atualizada com o que foi (e o que ainda não foi) checado no Mac.

## [0.2.2] - 2026-11-09

### Corrigido

- Inimigos (2D e 3D) não perseguem nem atacam mais o jogador através de
  paredes: a IA só reage com linha de visão (`Level.has_line_of_sight`) e volta
  a `IDLE` ao perdê-la. No 3D o inimigo também só se vira para o jogador quando
  o enxerga. No início do Nível 1, três inimigos partiam para cima do jogador
  através das paredes; agora todos aguardam até vê-lo.

### Adicionado

- Testes de regressão (2D e 3D): parede bloqueia perseguição e ataque.

## [0.2.1] - 2026-10-22

### Corrigido

- Tiros (2D e 3D) não atravessam mais paredes: o hitscan checa a linha de
  visão com `Level.has_line_of_sight`.
- Overlay/HUD 3D agora usa coordenadas lógicas (1024x640) em vez do tamanho do
  framebuffer, evitando HUD deslocado/menor em telas Retina/HiDPI.
- O mouse só fica capturado/oculto durante o jogo; no menu, pausa e fim de
  jogo o cursor é liberado.
- Dois inimigos do Nível 1 nasciam **dentro de paredes** (inalcançáveis); os
  spawns foram movidos para `(3.5, 11.5)` e `(12.5, 11.5)`. Testes garantem que
  todo spawn está em espaço livre e alcançável a partir do início.
- No motor 3D o jogador começava encarando uma parede: o ângulo inicial 2D
  (0 = leste) era usado como yaw 3D (0 = norte). Agora é convertido (+90°).
- Versão do pacote (`pyproject.toml` e `__version__`) sincronizada com o changelog.

### Alterado

- Removida a dependência `pyrr` (sem manutenção, emite avisos com NumPy 2.5+).
  Nova matemática de matrizes em `engine3d/math3d.py` (somente NumPy), validada
  numericamente contra as matrizes geradas pelo `pyrr`.
- Placeholder `SEU_USUARIO` nas URLs do GitHub (substitua pelo seu usuário).
- `.gitignore` ignora `.DS_Store`.

### Adicionado

- Testes de `math3d`, de linha de visão (parede bloqueia o tiro) e teste de
  fumaça OpenGL (ignorado quando não há contexto GL).
- Workflow de CI (GitHub Actions) para Linux e macOS.

## [0.2.0] - 2026-07-07

### Adicionado — Motor 3D (OpenGL)

- Motor 3D completo via `moderngl` + OpenGL 3.3 Core (`iron-reaper-3d`):
  câmera livre em primeira pessoa (yaw + pitch), geometria procedural do
  nível a partir do mesmo grid 2D, texturas procedurais (tijolo, metal,
  perigo, concreto, teto), iluminação Phong com lanterna dinâmica e neblina
  exponencial, inimigos "Steel Reaper" com modelo 3D de caixas/cilindros e
  olhos emissivos, viewmodel da arma com clarão de disparo, HUD como overlay
  2D com minimapa e mira de cruz.
- Suporte a macOS: `GL_CONTEXT_FORWARD_COMPATIBLE_FLAG`, fallback automático
  para sem MSAA e detecção do tamanho real do framebuffer via `ctx.screen.size`
  para monitores HiDPI/Retina.
- 24 novos testes automatizados cobrindo câmera 3D, Player3D, Enemy3D,
  Weapon3D, primitivas de geometria e construtor de nível 3D.
- `FrameContext` dataclass para agrupar view/projection/câmera/luz por frame.
- `GLWindow` com fallback de MSAA e propriedade `drawable_size`.
- Entry point `iron-reaper-3d` no `pyproject.toml`.

## [0.1.0] - 2026-06-24

### Adicionado — Motor 2.5D (Raycasting)

- Motor de raycasting 2.5D próprio (algoritmo DDA), em `engine/raycaster.py`.
- Renderizador de cena (céu, piso, paredes, sprites billboard de inimigos).
- Entidade `Player` com movimento por colisão deslizante, vida e munição.
- Entidade `Enemy` com máquina de estados (idle → perseguição → ataque → morto).
- Entidade `Weapon` (hitscan) com cooldown e cone de mira.
- Nível inicial jogável ("Corredores de Ferro") em `world/map_data.py`.
- HUD com vida, munição, pontuação e minimapa em tempo real.
- Telas de menu inicial, pausa, game over e vitória.
- 28 testes automatizados (`pytest`) cobrindo raycaster, colisão, jogador,
  inimigo e arma.
- Configuração de `ruff` (lint + format) e `mypy --strict`.
- `README.md`, `docs/ARCHITECTURE.md`, `CONTRIBUTING.md` e licença MIT.
