shader_type canvas_item;
render_mode unshaded;

global uniform float wind_time;

#include "core/lut_core.gdshaderinc"
#include "core/qfixed_light_core.gdshaderinc"

// Optional ground-foliage breeze wave: animates ONLY pixels tagged with role == 1 (organic_foliage)
// in index_tex, using a coherent traveling wind gust at calm pixel-art cadence + strict double-role guard
// so hard surfaces (stones, cobblestones, walls, boulders) NEVER move or bleed!
uniform bool foliage_wind_enabled = false;
uniform float foliage_wind_amp_px = 1.0;
uniform float foliage_wind_fps = 5.0;
uniform float foliage_gust_speed = 1.35;
uniform float foliage_wind_bias = 0.35;
// Flat water catches soft specular sheen rather than hard radial diffuse point-light discs (role == 2)
uniform float water_diffuse_light_scale = 0.32;

varying vec2 v_world_px;
varying vec4 v_modulate;

void vertex() {
    v_world_px = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
    v_modulate = COLOR;
}

void fragment() {
    vec2 sample_uv = UV;
    if (foliage_wind_enabled && use_semantic_lut && abs(wind_time) > 0.0001 && foliage_wind_amp_px > 0.001) {
        vec4 idx_here = texture(index_tex, UV);
        int role_here = int(floor(idx_here.g * 255.0 + 0.5));
        if (idx_here.a > 0.5 && role_here == 1) {
            vec2 tex_sz = vec2(textureSize(TEXTURE, 0));
            vec2 px = floor(UV * tex_sz);
            float t_q = (foliage_wind_fps > 0.5) ? (floor(wind_time * foliage_wind_fps) / foliage_wind_fps) : wind_time;
            // Coherent sweeping wind gust rolling across meadow grass, bushes & wildflowers
            // (replaces noisy 10x8 random tile jitter with serene waves!)
            float w1 = sin(t_q * foliage_gust_speed - px.x * 0.055 + px.y * 0.035);
            float w2 = 0.35 * sin(t_q * (foliage_gust_speed * 0.55) + px.x * 0.025 + px.y * 0.06 + 1.1);
            float gust = clamp(foliage_wind_bias + (1.0 - abs(foliage_wind_bias)) * ((w1 + w2) / 1.35), -1.0, 1.0);
            // Gentle tuft-height modulation so grass tips ripple naturally in 6-8px organic bands
            float band = fract(-px.y * 0.125 + sin(px.x * 0.14) * 0.22);
            float tip_mask = step(0.32, band);
            float dx = floor(gust * foliage_wind_amp_px * tip_mask + 0.5);
            if (abs(dx) > 0.5) {
                vec2 cand_uv = clamp(UV - vec2(dx / tex_sz.x, 0.0), vec2(0.0), vec2(1.0));
                vec4 idx_cand = texture(index_tex, cand_uv);
                int role_cand = int(floor(idx_cand.g * 255.0 + 0.5));
                if (idx_cand.a > 0.5 && role_cand == 1) {
                    sample_uv = cand_uv;
                }
            }
        }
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
    if (use_semantic_lut && water_diffuse_light_scale < 0.999) {
        vec4 idx_l = texture(index_tex, sample_uv);
        int role_l = int(floor(idx_l.g * 255.0 + 0.5));
        if (idx_l.a > 0.5 && role_l == 2) {
            lit = mix(mood_rgb, lit, clamp(water_diffuse_light_scale, 0.0, 1.0));
        }
    }
    COLOR = vec4(lit, lut_c.a) * v_modulate;
}
