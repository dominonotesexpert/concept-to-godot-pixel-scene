shader_type canvas_item;
render_mode unshaded;

// Rigid Per-Plane Atmospheric Depth Haze Shader (Godot 4.3+ Forward+/Mobile/Compatibility)
// Applies deterministic atmospheric haze to far/mid Parallax2D planes strictly in layer space
// (zero screen-space swimming when the camera pans!), while `keep_shade` preserves readable
// dark silhouettes on distant architecture/ridges so background bands never wash into flat grey!

global uniform float world_mood_time;

uniform vec3 haze_color_day : source_color = vec3(0.72, 0.80, 0.88);
uniform vec3 haze_color_dusk : source_color = vec3(0.76, 0.56, 0.54);
uniform vec3 haze_color_night : source_color = vec3(0.09, 0.15, 0.20);
uniform float haze_share = 0.35;          // 0.20..0.30 BG1, 0.45..0.55 BG2, 0.65..0.75 BG3
uniform float keep_shade = 0.42;          // Preserves deep silhouette contrast on dark undersides (0..0.8)
uniform float vertical_mist_boost = 0.20; // Extra haze near horizon bottom (UV.y -> 1)
uniform bool sync_mood_haze = true;
uniform float emissive_preserve_luma = 0.82; // Keeps bright distant windows/beacons piercing through mist!

vec3 mood_haze_color() {
    if (!sync_mood_haze) {
        return haze_color_night;
    }
    float t = mod(world_mood_time, 5.0);
    // 0=day, 1=sunset/dusk, 2=blue_hour, 3=night, 4=dawn
    if (t < 1.0) {
        return mix(haze_color_day, haze_color_dusk, t);
    }
    if (t < 2.0) {
        return mix(haze_color_dusk, mix(haze_color_dusk, haze_color_night, 0.55), t - 1.0);
    }
    if (t < 3.0) {
        return mix(mix(haze_color_dusk, haze_color_night, 0.55), haze_color_night, t - 2.0);
    }
    if (t < 4.0) {
        return mix(haze_color_night, mix(haze_color_dusk, haze_color_day, 0.35), t - 3.0);
    }
    return mix(mix(haze_color_dusk, haze_color_day, 0.35), haze_color_day, t - 4.0);
}

void fragment() {
    vec4 base = texture(TEXTURE, UV);
    if (base.a < 0.5) {
        discard;
    }

    vec3 rgb = base.rgb;
    float lum = dot(rgb, vec3(0.299, 0.587, 0.114));
    float hi = max(rgb.r, max(rgb.g, rgb.b));

    // Preserve glowing distant windows / tower beacons so they puncture atmospheric fog cleanly
    if (hi >= emissive_preserve_luma) {
        COLOR = vec4(rgb, base.a) * COLOR;
    } else {
        vec3 hc = mood_haze_color();
        float v_boost = smoothstep(0.35, 1.0, UV.y) * vertical_mist_boost;
        // Dark crevices/silhouettes resist total haze washout via keep_shade
        float shade_protect = mix(1.0 - keep_shade, 1.0, smoothstep(0.06, 0.38, lum));
        float h = clamp((haze_share + v_boost) * shade_protect, 0.0, 0.90);
        vec3 out_rgb = mix(rgb, hc, h);
        COLOR = vec4(out_rgb, base.a) * COLOR;
    }
}
