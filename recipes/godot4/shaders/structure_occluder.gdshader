shader_type canvas_item;
render_mode unshaded;

#include "core/lut_core.gdshaderinc"
#include "core/bayer_core.gdshaderinc"
#include "core/qfixed_light_core.gdshaderinc"

varying vec2 v_world_px;
varying vec4 v_modulate;

void vertex() {
    v_world_px = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
    v_modulate = COLOR;
}

void fragment() {
    vec4 base_c = texture(TEXTURE, UV);
    if (base_c.a < 0.5) {
        discard;
    }
    if (should_bayer_discard(v_world_px)) {
        discard;
    }
    bool is_em = false;
    vec3 lit_base = base_c.rgb;
    vec4 lut_c = sample_semantic_lut_ex(UV, base_c, is_em, lit_base);
    vec3 mood_rgb = use_semantic_lut ? lut_c.rgb : (lut_c.rgb * world_ambient_tint);
    vec3 lit = apply_qfixed_lighting_ex(mood_rgb, lit_base, UV, v_world_px, is_em);
    COLOR = vec4(lit, lut_c.a) * v_modulate;
}
