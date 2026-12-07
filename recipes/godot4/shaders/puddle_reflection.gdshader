shader_type canvas_item;
render_mode unshaded;

// Cinematic Wet Street Puddle & Mirror Water Reflection Shader (Godot 4.3+ Forward+/Mobile/Compatibility)
// Designed for rainy streets, ramen stalls, wet alleys, and calm shorelines:
//   - Mode A (use_screen_mirror = true): ZERO SubViewport required! Mirrors the live lit scene above
//     `mirror_y_px` straight from screen_tex with integer row ripples, warm/neon glow boost,
//     organic puddle masking, and discrete expanding pixel raindrop rings!
//   - Mode B (use_screen_mirror = false): Reads dedicated camera-synced `reflection_tex` SubViewport.

global uniform float wind_time;

uniform sampler2D screen_tex : hint_screen_texture, filter_nearest, repeat_disable;
uniform sampler2D reflection_tex : filter_nearest, repeat_disable;
uniform sampler2D puddle_mask_tex : filter_nearest, repeat_disable;

uniform bool use_screen_mirror = true;
uniform bool use_puddle_mask = false;
uniform vec2 canvas_size = vec2(640.0, 360.0);
uniform float mirror_y_px = 292.0;        // Y coordinate (in art px) of the mirror horizon line
uniform float vertical_squash = 0.72;     // Compresses reflection height for realistic perspective
uniform float ripple_amp_px = 2.0;        // Max integer horizontal wave shift (whole px)
uniform float ripple_fps = 5.0;           // Harmonized stepped pixel-art cadence
uniform float reflection_strength = 0.88; // Overall mirror reflectivity
uniform float glow_boost = 1.45;          // Boosts bright/warm lamps & neon signs in wet reflections
uniform float wet_darken = 0.38;          // Darkens wet asphalt base so reflections pop!
uniform vec3 wet_tint : source_color = vec3(0.06, 0.11, 0.15);
uniform bool raindrop_rings = true;
uniform float rain_density = 0.55;        // 0..1 frequency of expanding elliptical raindrop ripples
uniform vec3 ring_color : source_color = vec3(0.52, 0.68, 0.76);
uniform float loop_seconds = 6.0;         // Seamless integer loop duration

varying vec2 v_world_px;

void vertex() {
    v_world_px = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

float puddle_hash(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

void fragment() {
    float mask_a = 1.0;
    if (use_puddle_mask) {
        mask_a = texture(puddle_mask_tex, UV).a;
        if (mask_a < 0.5) {
            discard;
        }
    }

    vec2 px = floor(SCREEN_UV * max(canvas_size, vec2(1.0)));
    float below_px = max(0.0, px.y - mirror_y_px);

    float t_q = (ripple_fps > 0.5) ? (floor(wind_time * ripple_fps) / ripple_fps) : wind_time;
    float phase = 6.2831853 * t_q / max(0.5, loop_seconds);

    // Distance-scaled integer horizontal scanline ripple (0 near mirror lip, stronger lower down)
    float row_amp = clamp(below_px / 18.0, 0.2, 1.0) * ripple_amp_px;
    float w = sin(px.y * 0.62 - phase * 2.0 + px.x * 0.03) + 0.45 * sin(px.y * 1.15 + phase + px.x * 0.07);
    float dx = floor(row_amp * (w / 1.45) + 0.5);
    float dy = floor(0.65 * sin(px.x * 0.08 + phase * 2.0) + 0.5);

    vec3 refl_rgb = wet_tint;
    if (use_screen_mirror) {
        float src_y = mirror_y_px - below_px / max(0.25, vertical_squash) + dy;
        vec2 ruv = vec2((px.x + dx + 0.5) / canvas_size.x, (src_y + 0.5) / canvas_size.y);
        ruv = clamp(ruv, vec2(0.002), vec2(0.998));
        refl_rgb = texture(screen_tex, ruv).rgb;
    } else {
        vec2 ruv = clamp(UV + vec2(dx / canvas_size.x, dy / canvas_size.y), vec2(0.0), vec2(1.0));
        vec4 rtex = texture(reflection_tex, ruv);
        refl_rgb = mix(wet_tint, rtex.rgb, rtex.a);
    }

    // Separate bright emitters/windows from dark silhouettes so lamps streak vividly across wet puddles!
    float lum = dot(refl_rgb, vec3(0.299, 0.587, 0.114));
    float hot = smoothstep(0.45, 0.85, max(lum, max(refl_rgb.r, max(refl_rgb.g, refl_rgb.b))));
    vec3 shaped_refl = mix(refl_rgb * 0.72, min(vec3(1.0), refl_rgb * glow_boost), hot);

    // Subtle quantized horizontal shimmer streaks on bright light columns
    float streak = step(0.15, sin(px.y * 0.95 - phase * 3.0 + px.x * 0.04));
    shaped_refl = mix(shaped_refl * 0.82, shaped_refl, mix(0.65, 1.0, streak));

    vec3 dry_ground = texture(screen_tex, SCREEN_UV).rgb * wet_darken;
    vec3 out_rgb = mix(mix(dry_ground, wet_tint, 0.55), shaped_refl, reflection_strength);

    // Discrete expanding pixel raindrop ripple rings
    if (raindrop_rings && abs(wind_time) > 0.0001) {
        vec2 cell_sz = vec2(26.0, 12.0);
        vec2 cell = floor(px / cell_sz);
        float h = puddle_hash(cell);
        if (h > (1.0 - rain_density)) {
            float life = fract(t_q / max(0.5, loop_seconds) * 3.0 + h * 7.13);
            if (life < 0.28) {
                vec2 center = (cell + vec2(0.5)) * cell_sz;
                float step_f = floor((life / 0.28) * 4.0);
                float rx = 1.5 + step_f * 1.8;
                float ry = max(0.8, rx * 0.42);
                vec2 nd = (px - center) / vec2(rx, ry);
                float rd = abs(length(nd) - 1.0);
                if (rd < 0.26) {
                    float fade = 1.0 - step_f * 0.22;
                    out_rgb = mix(out_rgb, max(ring_color, shaped_refl * 1.15), 0.65 * fade);
                }
            }
        }
    }

    COLOR = vec4(clamp(out_rgb, vec3(0.0), vec3(1.0)), mask_a);
}
