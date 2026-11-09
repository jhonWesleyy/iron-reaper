"""Código-fonte dos shaders GLSL usados pelo motor 3D.

Mantemos os shaders como strings Python (em vez de arquivos `.glsl`
separados) para simplificar a distribuição do projeto — não há necessidade
de lidar com caminhos de arquivo relativos a partir do executável.

Três programas são usados:

1. `LIT_TEXTURED`: geometria do nível (paredes, piso, teto), com textura
   procedural + iluminação Phong simplificada + neblina por distância.
2. `LIT_VERTEX_COLOR`: geometria sem textura (inimigos, arma), usando uma
   cor por vértice em vez de UV — evita a necessidade de atlas de textura
   para malhas procedurais simples feitas de primitivas.
3. `SCREEN_QUAD`: overlay 2D (HUD, menus) — desenha um quad em coordenadas
   de tela (pixels), sem iluminação, com transparência.
"""

from __future__ import annotations

LIT_TEXTURED_VERTEX: str = """
#version 330

in vec3 in_position;
in vec3 in_normal;
in vec2 in_uv;

uniform mat4 u_model;
uniform mat4 u_view;
uniform mat4 u_projection;

out vec3 v_world_pos;
out vec3 v_normal;
out vec2 v_uv;

void main() {
    vec4 world_pos = u_model * vec4(in_position, 1.0);
    v_world_pos = world_pos.xyz;
    // Assume-se que u_model não tem escala não-uniforme, então a matriz
    // normal é simplesmente a parte 3x3 de u_model.
    v_normal = mat3(u_model) * in_normal;
    v_uv = in_uv;
    gl_Position = u_projection * u_view * world_pos;
}
"""

LIT_TEXTURED_FRAGMENT: str = """
#version 330

in vec3 v_world_pos;
in vec3 v_normal;
in vec2 v_uv;

uniform sampler2D u_texture;
uniform vec3 u_camera_pos;
uniform vec3 u_light_pos;
uniform vec3 u_light_color;
uniform float u_light_intensity;
uniform float u_light_attenuation;
uniform float u_ambient;
uniform vec3 u_fog_color;
uniform float u_fog_density;
uniform float u_shininess;

out vec4 f_color;

void main() {
    vec3 normal = normalize(v_normal);
    vec3 to_light = u_light_pos - v_world_pos;
    float distance_to_light = length(to_light);
    vec3 light_dir = to_light / max(distance_to_light, 1e-4);

    float diffuse = max(dot(normal, light_dir), 0.0);
    float attenuation = 1.0 / (1.0 + u_light_attenuation * distance_to_light * distance_to_light);

    vec3 view_dir = normalize(u_camera_pos - v_world_pos);
    vec3 half_vector = normalize(light_dir + view_dir);
    float spec_angle = max(dot(normal, half_vector), 0.0);
    float specular = pow(spec_angle, u_shininess) * float(u_shininess > 1.0);

    vec3 lit_color = texture(u_texture, v_uv).rgb;
    float light_scalar = min((diffuse + specular) * attenuation * u_light_intensity, 2.0);
    vec3 lighting = u_ambient + light_scalar * u_light_color;
    vec3 shaded = lit_color * lighting;

    float distance_to_camera = length(u_camera_pos - v_world_pos);
    float fog_factor = 1.0 - exp(-u_fog_density * distance_to_camera);
    vec3 final_color = mix(shaded, u_fog_color, clamp(fog_factor, 0.0, 1.0));

    f_color = vec4(final_color, 1.0);
}
"""

LIT_VERTEX_COLOR_VERTEX: str = """
#version 330

in vec3 in_position;
in vec3 in_normal;
in vec3 in_color;

uniform mat4 u_model;
uniform mat4 u_view;
uniform mat4 u_projection;

out vec3 v_world_pos;
out vec3 v_normal;
out vec3 v_color;

void main() {
    vec4 world_pos = u_model * vec4(in_position, 1.0);
    v_world_pos = world_pos.xyz;
    v_normal = mat3(u_model) * in_normal;
    v_color = in_color;
    gl_Position = u_projection * u_view * world_pos;
}
"""

# Reaproveita exatamente o mesmo modelo de iluminação do shader texturizado,
# apenas trocando a fonte da cor base (textura -> atributo de cor).
LIT_VERTEX_COLOR_FRAGMENT: str = """
#version 330

in vec3 v_world_pos;
in vec3 v_normal;
in vec3 v_color;

uniform vec3 u_camera_pos;
uniform vec3 u_light_pos;
uniform vec3 u_light_color;
uniform float u_light_intensity;
uniform float u_light_attenuation;
uniform float u_ambient;
uniform vec3 u_fog_color;
uniform float u_fog_density;
uniform float u_emissive;

out vec4 f_color;

void main() {
    vec3 normal = normalize(v_normal);
    vec3 to_light = u_light_pos - v_world_pos;
    float distance_to_light = length(to_light);
    vec3 light_dir = to_light / max(distance_to_light, 1e-4);

    float diffuse = max(dot(normal, light_dir), 0.0);
    float attenuation = 1.0 / (1.0 + u_light_attenuation * distance_to_light * distance_to_light);
    float light_scalar = min(diffuse * attenuation * u_light_intensity, 2.0);

    vec3 lighting = u_ambient + light_scalar * u_light_color;
    // u_emissive permite que partes "brilhantes" (ex.: olhos do inimigo,
    // chama do disparo) ignorem parcialmente a iluminação da cena.
    vec3 shaded = v_color * mix(lighting, vec3(1.0), u_emissive);

    float distance_to_camera = length(u_camera_pos - v_world_pos);
    float fog_factor = 1.0 - exp(-u_fog_density * distance_to_camera);
    vec3 final_color = mix(shaded, u_fog_color, clamp(fog_factor, 0.0, 1.0));

    f_color = vec4(final_color, 1.0);
}
"""

SCREEN_QUAD_VERTEX: str = """
#version 330

// Quad unitário (0..1) reaproveitado para todo elemento de HUD; a posição
// final em pixels é calculada aqui a partir de uniforms de retângulo.
in vec2 in_unit_pos;
in vec2 in_uv;

uniform vec2 u_screen_size;
uniform vec4 u_rect;  // x, y, largura, altura — em pixels, origem no topo-esquerda

out vec2 v_uv;

void main() {
    vec2 pixel_pos = u_rect.xy + in_unit_pos * u_rect.zw;
    vec2 ndc = vec2(
        (pixel_pos.x / u_screen_size.x) * 2.0 - 1.0,
        1.0 - (pixel_pos.y / u_screen_size.y) * 2.0
    );
    v_uv = in_uv;
    gl_Position = vec4(ndc, 0.0, 1.0);
}
"""

SCREEN_QUAD_FRAGMENT: str = """
#version 330

in vec2 v_uv;
uniform sampler2D u_texture;
uniform vec4 u_tint;

out vec4 f_color;

void main() {
    vec4 sampled = texture(u_texture, v_uv);
    f_color = sampled * u_tint;
}
"""
