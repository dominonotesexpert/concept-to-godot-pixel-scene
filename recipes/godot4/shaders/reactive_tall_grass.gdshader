shader_type canvas_item;
render_mode unshaded;

// G1-A Integer-Stepped Reactive Tall Grass & Reed Shader
// Calm prevailing-wind gust wave + smooth quadratic root-pinned bend (0 px at root UV.y=1).
// Requires >= ceil(wind_amp_px) + 1 px transparent left/right padding on sprite textures so tips never clip!
// INSTANCE_CUSTOM.r = bend_px (signed tip bend in pixels, driven by GrassInteractionManager)
// INSTANCE_CUSTOM.g = wind_phase_offset

global uniform float wind_time;

#include "core/lut_core.gdshaderinc"
#include "core/qfixed_light_core.gdshaderinc"

uniform float wind_amp_px = 2.0;
uniform float wind_fps = 5.0;       // Calm 5 FPS pixel-art wind cadence (zero rapid strobing!)
uniform float wind_speed = 1.35;    // Gentle breeze angular velocity (rad/s)
uniform float wind_bias = 0.35;     // Prevailing wind lean (0 -> +1 -> +2 -> +1 -> 0 instead of rapid -1/+1 flicker)
uniform float blade_wave_k = 0.055; // Gentle column phase wave across wide clumps (eliminates flat horizontal cut seam)
uniform bool wind_enabled = true;
uniform float sprite_bend_px = 0.0;
uniform float sprite_phase = 0.0;

varying float v_actor_bend;
varying float v_phase_off;
varying vec2 v_world_px;
varying vec4 v_modulate;

void vertex() {
    v_actor_bend = INSTANCE_CUSTOM.r + sprite_bend_px;
    v_phase_off = INSTANCE_CUSTOM.g + sprite_phase;
    v_world_px = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
    v_modulate = COLOR;
}

void fragment() {
    vec2 tex_sz = vec2(textureSize(TEXTURE, 0));
    // Height fraction: 0 at root (bottom, UV.y=1), 1 at tip (top, UV.y=0)
    float up = clamp(1.0 - UV.y, 0.0, 1.0);
    float sway = 0.0;
    if (wind_enabled && wind_amp_px > 0.001 && abs(wind_time) > 0.0001) {
        float t_q = (wind_fps > 0.5) ? (floor(wind_time * wind_fps) / wind_fps) : wind_time;
        float col_x = floor(UV.x * tex_sz.x);
        float w1 = sin(t_q * wind_speed + v_phase_off - col_x * blade_wave_k);
        float w2 = 0.30 * sin(t_q * (wind_speed * 0.52) + v_phase_off * 1.7 + 1.3);
        float gust = clamp(wind_bias + (1.0 - abs(wind_bias)) * ((w1 + w2) / 1.3), -1.0, 1.0);
        sway = gust * wind_amp_px;
    }
    float total_bend = v_actor_bend + sway;
    float shift_px = floor(total_bend * (up * up) + 0.5);
    vec2 sample_uv = vec2(UV.x - shift_px / tex_sz.x, UV.y);
    if (sample_uv.x < 0.0 || sample_uv.x > 1.0) {
        discard;
    }
    vec4 base_c = texture(TEXTURE, sample_uv);
    if (base_c.a < 0.5) {
        discard;
    }
    bool is_em = false;
    vec3 lit_base = base_c.rgb;
    vec4 lut_c = sample_semantic_lut_ex(sample_uv, base_c, is_em, lit_base);
    vec3 mood_rgb = use_semantic_lut ? lut_c.rgb : (lut_c.rgb * world_ambient_tint);
    vec3 lit = apply_qfixed_lighting_ex(mood_rgb, lit_base, sample_uv, v_world_px, is_em);
    COLOR = vec4(lit, lut_c.a) * v_modulate;
}
