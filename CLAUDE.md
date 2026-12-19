# CLAUDE.md — Iron Reaper

FPS estilo Doom em Python moderno, com **dois motores**: raycasting 2.5D (CPU, `pygame-ce`) e
3D real (OpenGL 3.3 Core, `moderngl`). Conteúdo 100% original (heavy metal / horror gótico),
licença MIT em nome de **Jhonatta Wesley**. O dono do projeto fala português do Brasil.

> Arquitetura completa: `docs/ARCHITECTURE.md` (leia as seções "Camadas e regras de
> dependência", "Convenções e armadilhas" e "Roadmap" antes de mudanças estruturais).

## Comandos

```bash
uv sync                                  # instala dependências (Python >= 3.12; .python-version = 3.12)
uv run iron-reaper-3d                    # motor 3D (principal)
uv run iron-reaper                       # motor 2.5D

# Verificação completa — rode antes de dar qualquer tarefa por concluída:
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests scripts && uv run pytest -q

uv run ruff format .                     # aplica a formatação
uv run pytest tests/test_weapon3d.py -q  # um arquivo só
uv run --python 3.14 --isolated pytest -q -W error   # checa compatibilidade com Python 3.14
uv run python scripts/bench.py --json antes.json     # benchmark sem janela (mediana/p95)
uv run python scripts/bench.py --compare antes.json  # compara com um resultado salvo
```

- Sempre use `uv run ...`; nunca `pip install` nem `python` fora do ambiente do uv.
- Dependências: `uv add <pacote>` / `uv remove <pacote>` (mantém `uv.lock` em dia). Antes de
  adicionar uma lib, avalie se ela é mantida e se vale o custo — o projeto já removeu o `pyrr`
  por estar sem manutenção.
- Sem GPU/display: a suíte inteira roda. `tests/test_gl_smoke.py` precisa de contexto OpenGL e se
  ignora sozinho (skip) quando não há. Para rodar o jogo em Linux headless é preciso Xvfb + Mesa.

## Mapa do código (`src/iron_reaper/`)

| Pasta/arquivo | Papel |
|---------------|-------|
| `types.py`, `config.py`, `config3d.py` | Tipos compartilhados (`Vector2`, enums) e constantes (`Final`) |
| `world/` | `Level` (colisão, `is_wall`, `has_line_of_sight`), `map_data` (mapas em grade) e `navigation` (`find_path`, BFS) — núcleo compartilhado |
| `entities/`, `engine/`, `ui/` | Motor 2.5D: jogador/inimigo/arma, raycaster DDA, HUD |
| `entities3d/` | `Camera` (yaw+pitch), `Player3D`, `Enemy3D` (modelo de caixas/cilindros), `Weapon3D` |
| `engine3d/` | `context` (janela GL), `renderer3d`, `math3d`, `primitives`, `mesh`, `texture` (procedural), `shaders` (GLSL), `gl_utils` |
| `world3d/level_builder.py` | Converte a grade 2D em malha 3D |
| `ui3d/` | Overlay 2D (HUD, menus) desenhado como texturas sobre o GL |
| `audio/` | `synth` (efeitos sonoros gerados com NumPy, sem pygame) e `player` (`SoundPlayer`, toca via `pygame.mixer`; mudo sem dispositivo) |
| `game.py`, `game3d.py`, `main*.py` | Loop, entrada e orquestração (únicos que leem teclado/mouse) |
| `tests/` | `test_<módulo>.py`, espelhando a estrutura do código |
| `scripts/bench.py` | Benchmark sem janela, **fora do pacote** (nada em `src/` o importa); resultados em `docs/benchmarks/` |

## Regras de arquitetura (não quebre)

1. **Dependências só "para baixo"**: `types/config` → `world` → utilitários de engine e `entities*`
   → renderizadores/UI → `game*`. Tabela completa em `docs/ARCHITECTURE.md`.
2. **`world/`, `entities/` e `entities3d/` nunca importam `pygame` nem `moderngl`.** Lógica de jogo
   é pura e testável sem display. Só `engine*/`, `ui*/`, `audio/player.py` e `game*.py` tocam em
   pygame/GL. Som só via `SoundPlayer.play(SoundEffect.X)`; nunca `pygame.mixer` direto.
3. **Regra de jogo nova** (dano, IA, munição, pontuação) vai em `entities*/` ou `world/` — nunca
   em renderizador nem em `game*.py`.
4. `engine3d/renderer3d.py` é o **único** módulo de `engine3d/` que conhece `entities3d/`.
5. Mapas: tile `0` = livre, `>= 1` = parede (material); sempre cercados por paredes; todo spawn em
   tile livre e alcançável (teste em `tests/test_map_data.py` — replique para novos níveis).

## Convenções que causam bugs sutis

- **Eixos**: mapa `(x, y)` ↔ mundo 3D `(x, z)`, com **Y para cima**. `Enemy3D.position.y` = Z do mundo.
- **Ângulos**: 2D `0` = leste (+x). Câmera 3D `forward = (sin yaw, -cos yaw)`; `yaw = 0` olha para -Z.
  Conversão: `yaw = angulo_2d + π/2` (`_PLAYER_START_YAW` em `game3d.py`).
- **Matrizes** (`engine3d/math3d.py`): vetores-linha, `v' = v @ M`, translação na última linha.
  `A @ B` aplica A e depois B; modelo = `rotation @ translation`. Enviar ao GL com
  `.astype("f4")` via `write_uniform`. Qualquer mudança aqui exige comparar com os testes de matriz.
- **HUD/overlay** usa coordenadas **lógicas** (1024x640). `drawable_size` (2x no Retina) só entra
  no aspect ratio da projeção.
- **Tiro**: sempre `weapon.fire(player, enemies, level)` — sem `level` o tiro atravessa paredes.
  No 3D o acerto é raio vs. caixa do inimigo (`ENEMY_HITBOX_HALF_WIDTH`, chão até o topo da cabeça).
  Atira com clique esquerdo **ou** ESPAÇO.
- **Mouse**: capturado só em `GameMode.PLAYING` (`_sync_mouse_capture`); ao criar um novo modo de
  jogo, trate-o ali.
- **macOS**: GL 3.3 Core + `GL_CONTEXT_FORWARD_COMPATIBLE_FLAG` são obrigatórios; MSAA tem fallback.
  Nunca peça GL > 4.1.

## Estilo de código

- **Tipagem estática completa** (`mypy --strict`); sem `Any` implícito. Os únicos
  `# type: ignore` vivem em `engine3d/gl_utils.py` — não espalhe outros; se for inevitável,
  justifique em comentário.
- `ruff` (E,W,F,I,N,UP,B,SIM,RUF,ANN), linha de 100 colunas, aspas duplas.
- **Identificadores em inglês; docstrings, comentários e commits em português.** Docstring em toda
  função/classe pública, explicando o *porquê* (não repita o óbvio).
- `from __future__ import annotations` no topo dos módulos; `dataclass(slots=True)` para dados.
- Constantes em `config*.py` com `Final`; sem números mágicos espalhados.
- Commits curtos, no imperativo, em português (ex.: `Adiciona linha de visão na IA dos inimigos`).

## Testes

- Toda lógica nova de jogo (física, colisão, IA, regras) **precisa de teste** em `tests/`.
- Bug corrigido = teste de regressão que falharia antes da correção.
- Testes de renderização/GL só via `test_gl_smoke.py` (skip automático sem contexto).
- Meta atual: 127 testes + 1 smoke GL; não reduza.
- Mudança que pode afetar desempenho (IA, raycasting, render): rode `scripts/bench.py` antes e
  depois e cite os números (com a máquina). Não afirme ganho sem medição.

## Definição de pronto

Uma tarefa só está concluída quando: (1) a linha de verificação completa acima passa;
(2) há testes para o comportamento novo/corrigido; (3) `docs/ARCHITECTURE.md` e `README.md`
refletem a mudança (inclusive contagem de testes, se citada); (4) `CHANGELOG.md` tem a entrada
(Keep a Changelog, SemVer; versão em `pyproject.toml` **e** `src/iron_reaper/__init__.py`).

## O que NÃO fazer

- Não usar nomes, personagens, logos, músicas ou artes de marcas de terceiros (Iron Maiden, Doom
  etc.). Arte, texto e nomes devem ser originais; o jogo é "Iron Reaper", inimigos "Steel Reaper".
- Não adicionar assets binários sem licença documentada (hoje tudo é procedural; `assets/` está vazio).
- Não importar `pygame`/`moderngl` em `world/` ou `entities*/`.
- Não declarar algo "funciona no Mac" sem teste real em hardware Mac — o suporte ao macOS está
  *projetado*, mas só foi verificado em Linux (Mesa/software). O CI de macOS cobre apenas lint,
  tipos e testes.
- Não editar `uv.lock` na mão; não commitar `.venv`, caches nem `.DS_Store`.

## Estado atual e próximos passos

Versão **0.4.0**. Pendências conhecidas (detalhes e prioridades no "Roadmap" da arquitetura):

- Mac (M5, macOS 27.2): testes, smoke GL e benchmark passam; falta confirmar visualmente Retina,
  MSAA e captura do mouse. Confirmar o primeiro run do CI.
- IA: linha de visão + memória (vai até a última posição vista pela grade e desiste após 5 s).
  Ainda persegue em linha reta enquanto vê o jogador e não reage a tiro vindo de fora da visão.
- Só existe o Nível 1; falta carregador de níveis/progressão.
- `Game` e `Game3D` duplicam loop/estados; candidatos a uma base comum.
- Placeholder `SEU_USUARIO` nas URLs do GitHub (`pyproject.toml`, `README.md`, `CONTRIBUTING.md`).
