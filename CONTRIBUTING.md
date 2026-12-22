# Contribuindo com o Iron Reaper

Obrigado pelo interesse em contribuir! Este documento descreve o fluxo de
trabalho esperado para que sua contribuição seja revisada e aceita rapidamente.

## Antes de começar

1. Verifique as [issues abertas](../../issues) para evitar trabalho duplicado.
2. Para mudanças grandes (novo motor de física, novo sistema de níveis etc.),
   abra uma issue de discussão antes de começar a implementação.
3. Leia [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) para entender como os
   módulos se encaixam antes de propor mudanças estruturais.

## Configurando o ambiente

```bash
git clone https://github.com/jhonWesleyy/iron-reaper.git
cd iron-reaper
uv sync
```

## Padrões de código exigidos

Toda contribuição **deve**:

- Manter tipagem estática completa (sem `Any` implícito, sem ignorar erros
  do `mypy` sem justificativa em comentário).
- Passar `uv run ruff check .` sem erros.
- Estar formatada com `uv run ruff format .`.
- Passar `uv run mypy src tests scripts` (modo `strict`) sem erros.
- Incluir testes (`pytest`) para qualquer nova lógica de jogo (física,
  colisão, IA, regras de pontuação etc.).
- Incluir docstrings em português nas funções e classes públicas, explicando
  o propósito, os parâmetros relevantes e o retorno.

Antes de abrir um Pull Request, rode tudo de uma vez:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests scripts && uv run pytest
```

## Estilo de commits

Use mensagens de commit curtas e descritivas no imperativo, por exemplo:

```
Adiciona projétil real para a nova arma de longo alcance
Corrige colisão do jogador em corredores de 1 célula de largura
```

## Diretrizes de conteúdo

Este projeto evita deliberadamente nomes, mascotes, logos ou artes de bandas,
filmes ou outras marcas de terceiros — mantenha contribuições de arte,
texto ou nomenclatura dentro da estética **original** de heavy metal/horror
gótico do projeto (veja a nota no topo do `README.md`).

## Abrindo o Pull Request

1. Faça um fork do repositório e crie uma branch descritiva
   (`feat/projetil-real`, `fix/colisao-corredor`).
2. Descreva claramente o que mudou e por quê.
3. Referencie a issue relacionada, se houver (`Closes #12`).

Toda contribuição está sujeita à licença MIT do projeto (veja `LICENSE`).
