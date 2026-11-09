"""Entidade inimiga: um esqueleto blindado com IA de persegue, ataca e procura."""

from __future__ import annotations

from iron_reaper.config import (
    ENEMY_ATTACK_COOLDOWN,
    ENEMY_ATTACK_DAMAGE,
    ENEMY_ATTACK_RANGE,
    ENEMY_MAX_HEALTH,
    ENEMY_MEMORY_DURATION,
    ENEMY_MOVE_SPEED,
    ENEMY_SIGHT_RANGE,
    ENEMY_WAYPOINT_TOLERANCE,
    PALETTE,
)
from iron_reaper.entities.player import Player
from iron_reaper.types import EntityState, Vector2
from iron_reaper.world.level import Level
from iron_reaper.world.navigation import find_path, tile_center, tile_of

# Raio de colisão usado para impedir que o inimigo atravesse paredes,
# análogo ao PLAYER_RADIUS mas um pouco maior (o inimigo é "mais robusto").
_ENEMY_RADIUS: float = 0.3


class Enemy:
    """Um inimigo (esqueleto de aço / 'Steel Reaper') com IA reativa simples.

    Máquina de estados:
        IDLE → CHASING: ativado quando o jogador está no raio de visão e
            nenhuma parede bloqueia a linha de visão.
        CHASING → ATTACKING: ativado quando o jogador visível está em alcance de ataque.
        CHASING/ATTACKING → SEARCHING: ao perder a linha de visão. O inimigo
            lembra a última posição em que viu o jogador e vai até lá pelo
            caminho mais curto da grade (contornando paredes).
        SEARCHING → CHASING/ATTACKING: se voltar a ver o jogador.
        SEARCHING → IDLE: após `ENEMY_MEMORY_DURATION` segundos sem vê-lo
            (contados a partir de quando o perdeu de vista); a memória é apagada.
        Qualquer estado → DEAD: ativado quando a vida chega a zero.
    """

    def __init__(self, position: tuple[float, float]) -> None:
        self.position: Vector2 = Vector2(*position)
        self.health: int = ENEMY_MAX_HEALTH
        self.max_health: int = ENEMY_MAX_HEALTH
        self.state: EntityState = EntityState.IDLE
        self.color: tuple[int, int, int] = PALETTE.steel
        self._attack_timer: float = 0.0
        # Memória do alvo: onde o jogador foi visto por último e por quanto
        # tempo ainda vale procurar. `_search_path is None` = rota a calcular.
        self.last_seen_position: Vector2 | None = None
        self._memory_timer: float = 0.0
        self._search_path: list[Vector2] | None = None

    @property
    def is_alive(self) -> bool:
        return self.state != EntityState.DEAD

    def take_damage(self, amount: int) -> None:
        """Aplica dano ao inimigo; marca como morto quando a vida zera."""
        if not self.is_alive:
            return
        self.health = max(0, self.health - amount)
        if self.health == 0:
            self.state = EntityState.DEAD
        else:
            self.state = EntityState.HURT

    def update(self, delta_time: float, player: Player, level: Level) -> int:
        """Atualiza a IA do inimigo por um passo de simulação.

        Returns:
            A quantidade de dano causada ao jogador neste frame (0 se nenhum
            ataque ocorreu). O chamador é responsável por aplicar esse dano
            via `player.take_damage(...)`.
        """
        if not self.is_alive:
            return 0

        distance = self.position.distance_to(player.position)
        self._attack_timer = max(0.0, self._attack_timer - delta_time)

        # Só reage a quem enxerga: sem isto o inimigo perseguia e atacava através
        # das paredes. A distância é testada antes por ser bem mais barata.
        if distance > ENEMY_SIGHT_RANGE or not level.has_line_of_sight(
            self.position, player.position
        ):
            return self._search(delta_time, level)

        self._remember(player.position)
        if distance <= ENEMY_ATTACK_RANGE:
            self.state = EntityState.ATTACKING
            return self._try_attack()

        self.state = EntityState.CHASING
        self._chase(player, delta_time, level)
        return 0

    def _try_attack(self) -> int:
        """Executa um ataque corpo a corpo se o cooldown tiver expirado."""
        if self._attack_timer > 0.0:
            return 0
        self._attack_timer = ENEMY_ATTACK_COOLDOWN
        return ENEMY_ATTACK_DAMAGE

    def _remember(self, position: Vector2) -> None:
        """Guarda onde o jogador está agora e renova o tempo de procura."""
        # Cópia: `player.position` muda depois, e a memória não pode mudar junto.
        self.last_seen_position = Vector2(position.x, position.y)
        self._memory_timer = ENEMY_MEMORY_DURATION
        self._search_path = None  # a rota é calculada só quando perder de vista

    def _forget(self) -> None:
        self.last_seen_position = None
        self._memory_timer = 0.0
        self._search_path = None

    def _search(self, delta_time: float, level: Level) -> int:
        """Sem visão: segue até a última posição vista; desiste quando a memória expira."""
        if self.last_seen_position is None:
            self.state = EntityState.IDLE
            return 0

        self._memory_timer -= delta_time
        if self._memory_timer <= 0.0:
            self._forget()
            self.state = EntityState.IDLE
            return 0

        self.state = EntityState.SEARCHING
        if self._search_path is None:
            self._search_path = self._plan_route(self.last_seen_position, level)
        self._follow_route(self._search_path, delta_time, level)
        return 0

    def _plan_route(self, target: Vector2, level: Level) -> list[Vector2]:
        """Pontos a percorrer: centros dos tiles intermediários e, por fim, o alvo exato.

        Lista vazia se não houver caminho: o inimigo fica parado "procurando"
        até a memória expirar, em vez de forçar caminho pela parede.
        """
        tiles = find_path(level, tile_of(self.position), tile_of(target))
        if tiles is None:
            return []
        return [tile_center(tile) for tile in tiles[1:-1]] + [target]

    def _follow_route(self, route: list[Vector2], delta_time: float, level: Level) -> None:
        while route and self.position.distance_to(route[0]) <= ENEMY_WAYPOINT_TOLERANCE:
            route.pop(0)
        if route:
            self._move_towards(route[0], delta_time, level)

    def _chase(self, player: Player, delta_time: float, level: Level) -> None:
        """Move o inimigo em linha reta na direção do jogador (que ele está vendo)."""
        self._move_towards(player.position, delta_time, level)

    def _move_towards(self, target: Vector2, delta_time: float, level: Level) -> None:
        """Anda até `target` com colisão deslizante, sem passar do ponto."""
        direction = target - self.position
        length = direction.length()
        if length < 1e-6:
            return
        direction = direction * (1.0 / length)
        step = direction * min(ENEMY_MOVE_SPEED * delta_time, length)

        next_x = Vector2(self.position.x + step.x, self.position.y)
        if level.can_move_to(next_x, _ENEMY_RADIUS):
            self.position.x = next_x.x

        next_y = Vector2(self.position.x, self.position.y + step.y)
        if level.can_move_to(next_y, _ENEMY_RADIUS):
            self.position.y = next_y.y
