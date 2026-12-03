shader_type canvas_item;
render_mode unshaded;

// Animated Emissive Prop Shader: neon flicker, hologram scanlines + pixel glitch, scrolling billboard.
// Controlled by `emissive_power` (0.0 = switched off cleanly, 1.0 = lit; synced with WorldLightManager).

global uniform float wind_time;

uniform int anim_mode = 0; // 0=neon_flicker, 1=hologram_scanline, 2=scrolling_billboard
uniform float emissive_power = 1.0;
uniform float scroll_speed_px_s = 16.0;
uniform vec2 sprite_size_px = vec2(48.0, 24.0);
uniform vec3 off_tint : source_color = vec3(0.18, 0.20, 0.26);

varying vec4 v_modulate;

void vertex() {
    v_modulate = COLOR;
}

void fragment() {
    vec2 uv = UV;
    float t10 = floor(wind_time * 10.0) / 10.0;

    if (anim_mode == 2 && emissive_power > 0.05) {
        float sx = floor(t10 * scroll_speed_px_s + 0.5);
        uv.x = fract(uv.x + sx / max(1.0, sprite_size_px.x));
    } else if (anim_mode == 1 && emissive_power > 0.05) {
        // Periodic discrete horizontal 1-2px glitch band
        float band = floor(UV.y * sprite_size_px.y / 3.0);
        float g = fract(sin(band * 78.233 + t10 * 17.13) * 43758.5453);
        if (g > 0.94) {
            uv.x = clamp(uv.x + ((g > 0.97 ? 2.0 : -1.0) / max(1.0, sprite_size_px.x)), 0.0, 1.0);
        }
    }

    vec4 c = texture(TEXTURE, uv);
    if (c.a < 0.5) {
        discard;
    }

    if (emissive_power <= 0.05) {
        // Extinguished sign / screen drops to dark unlit housing color
        float lum = dot(c.rgb, vec3(0.3, 0.59, 0.11));
        COLOR = vec4(off_tint * (0.5 + 0.5 * lum), 1.0) * v_modulate;
    } else {
        vec3 col = c.rgb * emissive_power;
        if (anim_mode == 1) {
            float py = floor(UV.y * sprite_size_px.y);
            if (mod(py, 2.0) < 0.5) {
                col *= 0.82; // crisp alternating pixel scanlines
            }
        }
        COLOR = vec4(clamp(col, vec3(0.0), vec3(1.0)), 1.0) * v_modulate;
    }
}
