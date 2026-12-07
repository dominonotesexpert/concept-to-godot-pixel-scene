shader_type canvas_item;
render_mode unshaded;

// Pixel-Safe Emissive Bloom & Cinematic Framing Grade (Godot 4.3+ Forward+/Mobile/Compatibility)
// Place on a CanvasLayer (above world, BELOW UI/HUD) covering the viewport with a white ColorRect.
// Features:
//   - Nearest-neighbor integer-pixel 2-ring stepped bloom (zero blurry airbrush soup!)
//   - Bloom lands partially as light on dark surfaces (pixelcore bloom.land principle)
//   - Optional subtle dark-ink shadow toe + stepped cinematic edge vignette (disabled at rest if 0)

uniform sampler2D screen_tex : hint_screen_texture, filter_nearest, repeat_disable;
uniform vec2 canvas_size = vec2(640.0, 360.0);

uniform bool bloom_enabled = true;
uniform float bloom_threshold = 0.78;
uniform float bloom_intensity = 0.55;
uniform float bloom_radius_px = 5.0;
uniform float bloom_steps = 4.0;
uniform float bloom_land_on_surface = 0.72; // 0=pure additive halo, 1=lands proportionally on lit surface

uniform float vignette_strength = 0.0; // 0.0 preserves 0px rest fidelity; 0.14..0.28 for moody night framing
uniform vec3 shadow_ink_toe : source_color = vec3(0.035, 0.050, 0.075);
uniform float shadow_toe_mix = 0.0; // Unify deepest darks toward one shared cinematic ink (0.0..0.35)

vec3 bright_extract(vec2 uv) {
    vec3 c = texture(screen_tex, clamp(uv, vec2(0.0), vec2(1.0))).rgb;
    float lum = dot(c, vec3(0.299, 0.587, 0.114));
    float hi = max(c.r, max(c.g, c.b));
    float metric = max(lum, hi * 0.92);
    float mask = smoothstep(bloom_threshold, bloom_threshold + 0.16, metric);
    return c * mask;
}

void fragment() {
    vec2 px_step = vec2(1.0) / max(canvas_size, vec2(1.0));
    vec3 base = texture(screen_tex, SCREEN_UV).rgb;
    vec3 out_col = base;

    if (bloom_enabled && bloom_intensity > 0.001) {
        float r1 = max(1.0, floor(bloom_radius_px * 0.45 + 0.5));
        float r2 = max(2.0, floor(bloom_radius_px + 0.5));
        vec3 acc = bright_extract(SCREEN_UV) * 0.22;

        // Inner integer ring (8 taps)
        acc += bright_extract(SCREEN_UV + vec2(r1, 0.0) * px_step) * 0.08;
        acc += bright_extract(SCREEN_UV + vec2(-r1, 0.0) * px_step) * 0.08;
        acc += bright_extract(SCREEN_UV + vec2(0.0, r1) * px_step) * 0.08;
        acc += bright_extract(SCREEN_UV + vec2(0.0, -r1) * px_step) * 0.08;
        acc += bright_extract(SCREEN_UV + vec2(r1, r1) * px_step) * 0.055;
        acc += bright_extract(SCREEN_UV + vec2(-r1, r1) * px_step) * 0.055;
        acc += bright_extract(SCREEN_UV + vec2(r1, -r1) * px_step) * 0.055;
        acc += bright_extract(SCREEN_UV + vec2(-r1, -r1) * px_step) * 0.055;

        // Outer integer ring (8 taps)
        acc += bright_extract(SCREEN_UV + vec2(r2, 0.0) * px_step) * 0.035;
        acc += bright_extract(SCREEN_UV + vec2(-r2, 0.0) * px_step) * 0.035;
        acc += bright_extract(SCREEN_UV + vec2(0.0, r2) * px_step) * 0.035;
        acc += bright_extract(SCREEN_UV + vec2(0.0, -r2) * px_step) * 0.035;
        acc += bright_extract(SCREEN_UV + vec2(r2, r2) * px_step) * 0.025;
        acc += bright_extract(SCREEN_UV + vec2(-r2, r2) * px_step) * 0.025;
        acc += bright_extract(SCREEN_UV + vec2(r2, -r2) * px_step) * 0.025;
        acc += bright_extract(SCREEN_UV + vec2(-r2, -r2) * px_step) * 0.025;

        float m = max(acc.r, max(acc.g, acc.b));
        if (m > 0.002) {
            float mq = (bloom_steps >= 2.0) ? (floor(m * bloom_steps + 0.5) / bloom_steps) : m;
            vec3 qbloom = (acc / m) * mq;
            // Land part of the bloom proportionally to surface reflectance + warm spill
            vec3 landed = qbloom * mix(vec3(1.0), base + vec3(0.35), bloom_land_on_surface);
            out_col = clamp(out_col + landed * bloom_intensity, vec3(0.0), vec3(1.0));
        }
    }

    if (shadow_toe_mix > 0.001) {
        float lum = dot(out_col, vec3(0.299, 0.587, 0.114));
        float dark_w = smoothstep(0.18, 0.0, lum) * shadow_toe_mix;
        out_col = mix(out_col, max(out_col, shadow_ink_toe), dark_w);
    }

    if (vignette_strength > 0.001) {
        vec2 centered = (SCREEN_UV - vec2(0.5)) * vec2(1.0, 0.85);
        float d = length(centered);
        float v = smoothstep(0.38, 0.82, d);
        float vq = floor(v * 5.0 + 0.5) / 5.0;
        out_col = mix(out_col, shadow_ink_toe, vq * vignette_strength);
    }

    COLOR = vec4(out_col, 1.0);
}
