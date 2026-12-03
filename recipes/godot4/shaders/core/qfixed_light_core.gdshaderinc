// Shared Two-Layer Pixel Lighting Core (Godot 4.3+ Forward+/Mobile/Compatibility):
//   1. Time-of-day rotating directional sun/moon light shaded in discrete steps via EDT normals.
//   2. Post-accumulation zero-safe Q_fixed multi-color local point lights (up to 16 lights)
//      with anti-muddy-blue re-illumination from un-darkened lit_base_rgb!
//   3. Non-LUT ambient tinting for actors/props without baked index textures.

const int MAX_QFIXED_LIGHTS = 16;

uniform bool use_qfixed_lights = false;
uniform bool use_edt_normal = false;
uniform bool sprite_flip_h = false; // Negate n.x when horizontally flipped (benchmark gate D3)
uniform sampler2D edt_normal_tex : filter_nearest, repeat_disable;
uniform float light_exposure = 1.0;
uniform vec3 world_ambient_tint = vec3(1.0, 1.0, 1.0);
uniform vec3 dir_light_dir = vec3(0.45, -0.45, 0.77);
uniform vec4 dir_light_col_energy = vec4(1.0, 0.92, 0.78, 0.0); // rgb=color, w=strength
uniform int active_light_count = 0;
uniform vec4 light_pos_rad_h[MAX_QFIXED_LIGHTS]; // xy=world_pos, z=radius_px, w=height_px
uniform vec4 light_col_energy[MAX_QFIXED_LIGHTS]; // rgb=color, w=energy

vec3 quantize_qfixed(vec3 acc, float exposure) {
    vec3 a = exposure * acc;
    float m = max(a.r, max(a.g, a.b));
    if (m <= 1e-6) {
        return vec3(0.0);
    }
    float v = m / (1.0 + m);
    float vq = floor(v * 6.0 + 0.5) / 6.0;
    return (a / m) * vq;
}

vec3 apply_qfixed_lighting_ex(vec3 albedo_mood, vec3 lit_base_rgb, vec2 uv, vec2 world_px, bool is_emissive) {
    if (is_emissive) {
        return albedo_mood;
    }

    vec3 n = vec3(0.0, 0.0, 1.0);
    if (use_edt_normal) {
        vec3 raw_n = texture(edt_normal_tex, uv).rgb * 2.0 - 1.0;
        raw_n.y = -raw_n.y; // Convert Y-up normal encoding to screen Y-down space
        if (sprite_flip_h) {
            raw_n.x = -raw_n.x;
        }
        float nlen = length(raw_n);
        if (nlen > 1e-5) {
            n = raw_n / nlen;
        }
    }

    vec3 col = albedo_mood;

    // 1. Time-of-day directional sun/moon relief on EDT normals (discrete 4-band pixel steps!)
    if (use_qfixed_lights && use_edt_normal && dir_light_col_energy.w > 0.001) {
        vec3 ldir = normalize(dir_light_dir);
        float nds = dot(n, ldir);
        // Discrete 4-step quantized directional factor in [-0.5, +0.5]
        float qstep = floor(clamp(nds * 0.5 + 0.5, 0.0, 1.0) * 3.0 + 0.5) / 3.0 - 0.5;
        float strength = dir_light_col_energy.w;
        if (qstep >= 0.0) {
            col = clamp(col + lit_base_rgb * dir_light_col_energy.rgb * (qstep * strength * 0.72), vec3(0.0), vec3(1.0));
        } else {
            // Subtle cool shadow deepening on the back-facing normal side
            col = clamp(col * (1.0 + qstep * strength * 0.42), vec3(0.0), vec3(1.0));
        }
    }

    // 2. Post-accumulation Q_fixed local point lights (windows, doors, streetlamps, player lantern!)
    if (use_qfixed_lights && active_light_count > 0) {
        vec3 acc = vec3(0.0);
        int cnt = min(active_light_count, MAX_QFIXED_LIGHTS);
        for (int i = 0; i < cnt; i++) {
            vec4 prh = light_pos_rad_h[i];
            vec4 ce = light_col_energy[i];
            float radius = max(1.0, prh.z);
            vec2 dxy = prh.xy - world_px;
            float dist = length(dxy);
            if (dist >= radius || ce.w <= 1e-5) {
                continue;
            }
            float falloff = pow(clamp(1.0 - dist / radius, 0.0, 1.0), 1.15);
            vec3 to_l = normalize(vec3(dxy, max(1.0, prh.w)));
            // Mix flat ground/wall bounce with true EDT normal directional relief!
            float ndl = use_edt_normal ? mix(0.38, 1.0, max(dot(n, to_l), 0.0)) : max(to_l.z, 0.55);
            acc += ce.rgb * (ce.w * falloff * ndl);
        }

        vec3 qlight = quantize_qfixed(acc, light_exposure);
        float qmax = max(qlight.r, max(qlight.g, qlight.b));
        if (qmax > 1e-5) {
            vec3 light_hue = qlight / qmax;
            // Re-illuminate un-darkened lit_base_rgb so warm lights glow warmly over dark blue night!
            vec3 re_lit = lit_base_rgb * (light_hue * (0.48 + 1.12 * qmax) + vec3(0.16));
            float reveal = clamp(qmax * 1.18, 0.0, 0.92);
            col = mix(col, max(col, re_lit), reveal);
        }
    }

    return clamp(col, vec3(0.0), vec3(1.0));
}

vec3 apply_qfixed_lighting(vec3 albedo, vec2 uv, vec2 world_px, bool is_emissive) {
    return apply_qfixed_lighting_ex(albedo, albedo, uv, world_px, is_emissive);
}
