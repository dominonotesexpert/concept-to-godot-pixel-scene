shader_type canvas_item;
render_mode unshaded;

// M2 Tight-Atlas GPU Wind-Swaying Tree Shader (per-tree MultiMeshInstance2D = 1 DC/tree, exact CanvasItem Y-Sort)
// Compatibility fp16 safe: INSTANCE_CUSTOM.r carries clump_id in [0..63]; INSTANCE_CUSTOM.g carries weight w in [0..1].
// Exact atlas sub-rects live in `clump_meta_tex` (width = piece_count, height = 1, RGBA32F: x, y, w, h in atlas px).

global uniform float wind_time;

#include "core/lut_core.gdshaderinc"
#include "core/bayer_core.gdshaderinc"
#include "core/qfixed_light_core.gdshaderinc"

uniform sampler2D clump_meta_tex : filter_nearest, repeat_disable;
uniform vec2 atlas_size = vec2(256.0, 256.0);
uniform float tree_lean = 0.0;
uniform float wind_strength = 1.0;
uniform bool wind_enabled = true;

varying vec2 v_atlas_uv;
varying vec2 v_world_px;
varying vec4 v_modulate;

float gust_field(vec2 p, float t, float spread) {
    // 6 benchmarked traveling gusts over 20s loop
    const float LOOP = 20.0;
    const vec4 G_A[6] = vec4[6](
        vec4(18.6, 65.0,   0.0,  0.0),
        vec4(19.8, 65.0,   0.0,  0.0),
        vec4( 1.5, 60.0,  95.0, 45.0),
        vec4( 6.0, 55.0, 150.0, 60.0),
        vec4( 7.3, 55.0, 145.0, 65.0),
        vec4( 8.5, 50.0,  50.0, 55.0)
    );
    const vec2 G_B[6] = vec2[6](
        vec2(44.0, 1.25),
        vec2(26.0, 0.50),
        vec2(30.0, 0.60),
        vec2(34.0, 0.75),
        vec2(30.0, 0.90),
        vec2(30.0, 0.55)
    );
    float along = p.x + 0.25 * p.y;
    float total = 0.0;
    for (int i = 0; i < 6; i++) {
        float enter_t = G_A[i].x;
        float speed = G_A[i].y;
        float cy = G_A[i].z;
        float hh = G_A[i].w;
        float glen = G_B[i].x;
        float gstr = G_B[i].y;
        float path = speed * LOOP;
        float d = mod(along - speed * (t - enter_t) + path * 0.5, path) - path * 0.5;
        float a = gstr * exp(-pow(d / (glen * spread), 2.0));
        if (hh > 0.0) {
            float sy = hh * (spread > 1.0 ? 1.6 : 1.0);
            a *= exp(-pow((p.y - cy) / sy, 2.0));
        }
        total += a;
    }
    return total;
}

void vertex() {
    int cid = int(round(INSTANCE_CUSTOM.r));
    float w = INSTANCE_CUSTOM.g;
    vec4 rect = texelFetch(clump_meta_tex, ivec2(cid, 0), 0); // x, y, width, height in atlas pixels

    // Unit quad [0..1] scaled to exact tight piece pixel dimensions
    vec2 local_px = VERTEX * rect.zw;
    vec2 world_origin = (MODEL_MATRIX * vec4(local_px, 0.0, 1.0)).xy;

    vec2 offset_px = vec2(0.0);
    if (wind_enabled && w > 0.001 && wind_strength > 0.001) {
        // 10 Hz stepped pose timing for hand-animated crispness
        float t10 = floor(wind_time * 10.0) / 10.0;
        float g = gust_field(world_origin, t10, 1.0) * wind_strength;
        float br = min(1.6 * gust_field(world_origin, t10, 2.2), 1.0) * wind_strength;
        float along = world_origin.x + 0.25 * world_origin.y;
        float phase = 6.2831853 * (t10 / 1.54 - along / 69.0);
        float dx = tree_lean * w + w * (0.9 * br + 1.3 * g) * (0.5 - 0.5 * cos(phase));
        float dy = -w * (0.75 * br + 0.5 * g) * max(sin(phase), 0.0);
        offset_px = vec2(floor(dx + 0.5), floor(dy + 0.5));
    }

    VERTEX = local_px + offset_px;
    v_world_px = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
    v_atlas_uv = (rect.xy + UV * rect.zw) / atlas_size;
    v_modulate = COLOR;
}

void fragment() {
    vec4 base_c = texture(TEXTURE, v_atlas_uv);
    if (base_c.a < 0.5) {
        discard;
    }
    if (should_bayer_discard(v_world_px)) {
        discard;
    }
    bool is_em = false;
    vec3 lit_base = base_c.rgb;
    vec4 lut_c = sample_semantic_lut_ex(v_atlas_uv, base_c, is_em, lit_base);
    vec3 mood_rgb = use_semantic_lut ? lut_c.rgb : (lut_c.rgb * world_ambient_tint);
    vec3 lit = apply_qfixed_lighting_ex(mood_rgb, lit_base, v_atlas_uv, v_world_px, is_em);
    COLOR = vec4(lit, lut_c.a) * v_modulate;
}
