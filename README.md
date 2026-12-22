# Iron Reaper

Um FPS em Python moderno com **dois motores de renderização**: o clássico
**raycasting 2.5D** (estilo Wolfenstein 3D) e um **motor 3D real** (OpenGL 3.3
via `moderngl`) com câmera livre, texturas procedurais, iluminação Phong e neblina
atmosférica. Tipagem estática completa, gerenciado com `uv` + `ruff`.

> **Nota:** Este projeto não é afiliado a nenhuma banda, marca ou propriedade
> intelectual de terceiros. A estética é heavy metal / horror gótico **original**,
> sem reproduzir nomes, mascotes, logos ou artes de bandas reais.

---

## Funcionalidades

### Motor 3D (`iron-reaper-3d`)
- Câmera livre em primeira pessoa (yaw + pitch), sem restrições de ângulo vertical
- Texturas procedurais (tijolo, painel de metal, perigo, concreto, teto em grade)
  geradas em tempo de execução — nenhum arquivo de imagem externo
- Iluminação Phong com lanterna dinâmica acoplada ao jogador e neblina exponencial
- Inimigos "Steel Reaper" compostos de caixas e cilindros procedurais, com olhos
  emissivos e balanço ao caminhar
- Viewmodel da arma em primeira pessoa com efeito de clarão de disparo
- HUD com vida, munição, pontuação e minimapa; mira de cruz no centro da tela,
  que fica vermelha por um instante quando o tiro acerta
- Tiro com caixa de acerto do tamanho do inimigo: cabeça, torso e pernas contam
- Projetado para macOS (contexto GL 3.3 Core com `GL_CONTEXT_FORWARD_COMPATIBLE_FLAG`) e Linux —
  veja o [estado de verificação por plataforma](#estado-de-verificação-por-plataforma)
- Suporte a monitores HiDPI/Retina: o tamanho real do framebuffer é detectado
  automaticamente via `ctx.screen.size` (usado no aspect ratio; o HUD usa coordenadas lógicas)
- Tiros não atravessam paredes e inimigos só perseguem/atacam quem enxergam
  (checagem de linha de visão, nos dois motores)
- Inimigos com memória: ao perder o jogador de vista, vão até a última posição
  em que o viram (rota em grade contornando paredes) e desistem após 5 s

### Motor 2.5D clássico (`iron-reaper`)
- Raycasting DDA (o algoritmo original do Wolfenstein 3D)
- Paredes, inimigos como sprites billboard e minimapa

### Nos dois motores
- Efeitos sonoros **sintetizados em código** (tiro, acerto, morte e alerta do
  inimigo, dano, clique sem munição), sem arquivos de áudio. Sem dispositivo de
  áudio, o jogo roda mudo em vez de falhar.

### Infraestrutura
- 100% tipado estaticamente (`mypy --strict`, 44 arquivos de código)
- Lint e formatação com `ruff`
- 127 testes automatizados (`pytest`) que rodam sem GPU/display, mais um teste de fumaça
  OpenGL que é ignorado automaticamente quando não há contexto GL
- Dependências enxutas: matemática de matrizes própria (`math3d`, só NumPy), sem libs sem manutenção
- CI no GitHub Actions (Linux + macOS, Python 3.12 e 3.14) em `.github/workflows/ci.yml`

---

## Requisitos

- **Python 3.12+** (testado com 3.12; compatível com 3.14+)
- **[uv](https://docs.astral.sh/uv/)** para gerenciamento de ambiente
- Sistema com suporte a **OpenGL 3.3 Core** (qualquer GPU moderna no macOS,
  Linux ou Windows; Intel HD 4000+ já suporta)

### Estado de verificação por plataforma

| Plataforma | Situação |
|------------|----------|
| Linux (Python 3.12) | Suíte completa + render OpenGL real (Mesa/llvmpipe, software) verificados |
| Python 3.14 | Suíte completa verificada (inclusive com avisos tratados como erro) |
| macOS 27.2, Apple M5 (Python 3.12) | Suíte completa, smoke OpenGL (Metal, GL 4.1) e benchmark fora da tela verificados; as duas janelas abrem. **Ainda não confirmado visualmente**: Retina/HUD, MSAA e captura do mouse |
| macOS Intel | Não testado; o CI do GitHub Actions (macOS) cobre apenas testes/lint/tipos |

Se algo falhar no seu Mac, abra uma *issue* com a saída de `uv run iron-reaper-3d`.

---

## Instalação e execução

```bash
# 1. Clone o repositório
git clone https://github.com/jhonWesleyy/iron-reaper.git
cd iron-reaper

# 2. Instale as dependências (uv cria o venv automaticamente)
uv sync

# 3a. Motor 3D real (OpenGL)
uv run iron-reaper-3d

# 3b. Motor raycasting 2.5D clássico
uv run iron-reaper
```

> **Linux com Python 3.14:** o `glcontext` (dependência do `moderngl`) ainda não tem
> pacote pronto para essa versão e é compilado no `uv sync`. Se aparecer o erro
> `X11/Xlib.h: No such file or directory`, instale um compilador C++ e os cabeçalhos do
> X11 (no Debian/Ubuntu: `sudo apt install build-essential libx11-dev`) ou use o Python 3.12.

---

## Controles

| Tecla | Ação |
|-------|------|
| `W` `A` `S` `D` | Mover |
| Mouse ou `←` `→` | Olhar / girar |
| Mouse (cima/baixo) | Olhar para cima/baixo (só no motor 3D) |
| Clique esquerdo ou `Espaço` | Atirar |
| `Esc` | Pausar / despausar |
| `Enter` | Iniciar / reiniciar a partida |

---

## Estrutura do projeto

```
iron-reaper/
├── pyproject.toml          # Metadados, dependências, ruff/mypy/pytest
├── scripts/bench.py        # Benchmark sem janela (fora do pacote)
├── docs/benchmarks/        # Resultados do benchmark (JSON) por versão/máquina
├── src/iron_reaper/
│   ├── config.py           # Constantes do motor 2.5D
│   ├── config3d.py         # Constantes do motor 3D
│   ├── types.py            # Tipos compartilhados (Vector2, RayHit, enums)
│   ├── game.py             # Loop principal do motor 2.5D
│   ├── game3d.py           # Loop principal do motor 3D
│   ├── engine/             # Motor raycasting 2.5D (DDA)
│   ├── engine3d/           # Motor OpenGL 3D
│   │   ├── context.py      # Janela + contexto GL (com suporte HiDPI)
│   │   ├── shaders.py      # Shaders GLSL (iluminação Phong + neblina)
│   │   ├── primitives.py   # Geometria procedural (quads, caixas, cilindros)
│   │   ├── texture.py      # Texturas procedurais geradas com Pillow
│   │   ├── mesh.py         # Wrapper VBO/VAO
│   │   ├── math3d.py       # Matrizes 4x4 (look-at, perspectiva, rotações) só com NumPy
│   │   ├── renderer3d.py   # Renderizador principal (nível + inimigos + arma)
│   │   └── gl_utils.py     # Helpers tipados para uniforms do moderngl
│   ├── entities/           # Jogador, inimigo, arma (motor 2.5D)
│   ├── entities3d/         # Câmera, jogador, inimigo, arma (motor 3D)
│   ├── world/              # Mapa, colisão, linha de visão e navigação em grade (compartilhados)
│   ├── world3d/            # Construtor de geometria 3D a partir do grid
│   ├── audio/              # Efeitos sonoros sintetizados (synth) e reprodução (player)
│   ├── ui/                 # HUD e menus do motor 2.5D
│   └── ui3d/               # HUD (overlay 2D) e menus do motor 3D
└── tests/                  # 127 testes automatizados (pytest) + smoke test OpenGL
```

Veja [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) para uma explicação detalhada
do motor de raycasting, do pipeline OpenGL e de como estender o jogo.

---

## Desenvolvimento

```bash
uv run ruff check .          # lint
uv run ruff format .         # formatação automática
uv run mypy src tests scripts  # verificação de tipos (strict)
uv run pytest -v             # testes (sem necessidade de GPU/display)
uv run python scripts/bench.py  # benchmark sem janela (mediana e p95)
```

---

## Como estender

- **Novo nível:** adicione uma matriz em `world/map_data.py` e troque a referência
  em `game3d.py` / `game.py`.
- **Nova textura de parede:** adicione um gerador em `engine3d/texture.py` e
  associe o novo `tile_value` em `engine3d/renderer3d.py`.
- **Novo tipo de inimigo:** subclasse de `Enemy3D` em `entities3d/enemy3d.py`.

Mais detalhes em [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) e
[`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## Licença

MIT — veja [LICENSE](LICENSE) para detalhes.

Copyright © 2026 **Jhonatta Wesley**.
