// Shared Two-Layer Pixel Lighting Core v4.0 (Godot 4.3+ Forward+/Mobile/Compatibility):
//   1. Time-of-day rotating directional sun/moon light shaded in discrete steps via EDT normals.
//   2. Post-accumulation zero-safe Q_fixed multi-color local point & SOFT window/opening lights
//      (up to 16 lights) with elliptical pool aspect, optional 2D occluder cast shadows, and
//      soft GI bounce spill — re-illuminating un-darkened lit_base_rgb so warm lights pop over
//      deep cinematic night ink!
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
// v4.0 per-light cinematic controls (all zeros = exact v3.2 point-light backward compatibility):
//   x: soft_pool (0.0=classic point light, 1.0=flat-topped soft window/opening pool, zero hard core!)
//   y: aspect (<=0.01 defaults to 1.0; <1.0 wide floor pool, >1.0 tall wall column)
//   z: bounce_gain (0.0..1.5 secondary warm GI spill radius around lamp)
//   w: cast_shadow (0.0=off, 1.0=10-step 2D occluder raymarch shadow!)
uniform vec4 light_meta[MAX_QFIXED_LIGHTS];

// Optional 2D pixel shadow-casting occluder map (alpha > 0.5 = opaque shadow caster)
uniform bool use_light_occluder = false;
uniform sampler2D light_occluder_tex : filter_nearest, repeat_disable;
uniform vec2 light_occluder_origin = vec2(0.0, 0.0);
uniform vec2 light_occluder_size = vec2(640.0, 360.0);
uniform float shadow_floor = 0.16;
uniform float gi_bounce_strength = 0.30;
uniform float lit_clamp = 0.86;          // Keeps lit walls below emissive lamp cores (no yellow blowout!)
uniform float light_dither_seam = 0.58;  // Rigid world-px Bayer seam smoothing (eliminates harsh bullseye rings!)

float _qfixed_bayer4(ivec2 p) {
    int idx = ((p.y & 3) << 2) | (p.x & 3);
    const float M[16] = float[16](
        0.0/16.0,  8.0/16.0,  2.0/16.0, 10.0/16.0,
       12.0/16.0,  4.0/16.0, 14.0/16.0,  6.0/16.0,
        3.0/16.0, 11.0/16.0,  1.0/16.0,  9.0/16.0,
       15.0/16.0,  7.0/16.0, 13.0/16.0,  5.0/16.0
    );
    return M[idx] - 0.5;
}

vec3 quantize_qfixed_px(vec3 acc, float exposure, vec2 world_px) {
    vec3 a = exposure * acc;
    float m = max(a.r, max(a.g, a.b));
    if (m <= 1e-6) {
        return vec3(0.0);
    }
    float v = m / (1.0 + m);
    float d = _qfixed_bayer4(ivec2(floor(world_px))) * light_dither_seam;
    // Keep zero outer ring strictly 0.0 when v is tiny (preserves benchmark outer-ring gate!)
    float vq = (v <= 0.04) ? 0.0 : clamp(floor(v * 6.0 + 0.5 + d) / 6.0, 0.0, 1.0);
    return (a / m) * vq;
}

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

float sample_occluder_visibility(vec2 from_px, vec2 to_light_px) {
    if (!use_light_occluder) {
        return 1.0;
    }
    vec2 delta = to_light_px - from_px;
    float dist = length(delta);
    if (dist <= 3.5) {
        return 1.0;
    }
    vec2 inv_sz = vec2(1.0) / max(light_occluder_size, vec2(1.0));
    float hits = 0.0;
    // 10 integer-friendly march taps skipping immediate 2.5px self-surface margin
    for (int s = 1; s <= 10; s++) {
        float frac = mix(2.5 / dist, 0.94, float(s) / 10.0);
        vec2 p = from_px + delta * frac;
        vec2 ouv = (p - light_occluder_origin) * inv_sz;
        if (ouv.x >= 0.0 && ouv.x <= 1.0 && ouv.y >= 0.0 && ouv.y <= 1.0) {
            if (texture(light_occluder_tex, ouv).a > 0.5) {
                hits += 1.0;
            }
        }
    }
    if (hits >= 1.5) {
        return shadow_floor;
    }
    if (hits >= 0.5) {
        return mix(shadow_floor, 1.0, 0.45);
    }
    return 1.0;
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
        float qstep = floor(clamp(nds * 0.5 + 0.5, 0.0, 1.0) * 3.0 + 0.5) / 3.0 - 0.5;
        float strength = dir_light_col_energy.w;
        if (qstep >= 0.0) {
            col = clamp(col + lit_base_rgb * dir_light_col_energy.rgb * (qstep * strength * 0.72), vec3(0.0), vec3(1.0));
        } else {
            col = clamp(col * (1.0 + qstep * strength * 0.45), vec3(0.0), vec3(1.0));
        }
    }

    // 2. Post-accumulation Q_fixed local lights (point + soft window pools + cast shadow + GI bounce)
    if (use_qfixed_lights && active_light_count > 0) {
        vec3 acc = vec3(0.0);
        int cnt = min(active_light_count, MAX_QFIXED_LIGHTS);
        for (int i = 0; i < cnt; i++) {
            vec4 prh = light_pos_rad_h[i];
            vec4 ce = light_col_energy[i];
            if (ce.w <= 1e-5) {
                continue;
            }
            vec4 meta = light_meta[i];
            float soft_mode = meta.x;
            float aspect = (meta.y > 0.01) ? meta.y : 1.0;
            float bounce_gain = meta.z;
            float cast_shadow = meta.w;

            float radius = max(1.0, prh.z);
            vec2 dxy = prh.xy - world_px;
            vec2 adxy = vec2(dxy.x, dxy.y / max(0.25, aspect));
            float dist = length(adxy);
            float max_reach = (bounce_gain > 0.01) ? (radius * 1.48) : radius;
            if (dist >= max_reach) {
                continue;
            }

            float vis = (cast_shadow >= 0.5) ? sample_occluder_visibility(world_px, prh.xy) : 1.0;

            if (dist < radius) {
                float u = clamp(dist / radius, 0.0, 1.0);
                float falloff = 0.0;
                if (soft_mode >= 0.5) {
                    // Flat-topped soft window/opening pool: eliminates harsh point core & concentric banding!
                    falloff = smoothstep(1.0, 0.24, u) * 0.76;
                } else {
                    falloff = pow(1.0 - u, 1.15);
                }
                vec3 to_l = normalize(vec3(dxy, max(1.0, prh.w)));
                float ndl = use_edt_normal ? mix(0.38, 1.0, max(dot(n, to_l), 0.0)) : max(to_l.z, 0.55);
                acc += ce.rgb * (ce.w * falloff * ndl * vis);
            }

            // Soft secondary GI bounce spill bathing nearby arches, walls & wet ground
            if (bounce_gain > 0.01 && gi_bounce_strength > 0.001) {
                float bu = clamp(dist / (radius * 1.48), 0.0, 1.0);
                float bfall = (1.0 - bu) * (1.0 - bu);
                // Bounce partially wraps around occluders so shadowed crevices still receive warm indirect glow
                float bvis = mix(0.45, 1.0, vis);
                acc += ce.rgb * (ce.w * bfall * bounce_gain * gi_bounce_strength * 0.42 * bvis);
            }
        }

        vec3 qlight = quantize_qfixed_px(acc, light_exposure, world_px);
        float qmax = max(qlight.r, max(qlight.g, qlight.b));
        if (qmax > 1e-5) {
            vec3 light_hue = qlight / qmax;
            // Re-illuminate un-darkened lit_base_rgb with hue-preserving lit_clamp so warm walls glow
            // richly instead of clipping into blown-out solid yellow!
            vec3 re_lit = lit_base_rgb * (light_hue * (0.54 + 1.18 * qmax) + vec3(0.14));
            float rmax = max(re_lit.r, max(re_lit.g, re_lit.b));
            if (rmax > lit_clamp) {
                re_lit *= (lit_clamp / rmax);
            }
            float reveal = clamp(qmax * 1.26, 0.0, 0.94);
            col = mix(col, max(col, re_lit), reveal);
        }
    }

    return clamp(col, vec3(0.0), vec3(1.0));
}

vec3 apply_qfixed_lighting(vec3 albedo, vec2 uv, vec2 world_px, bool is_emissive) {
    return apply_qfixed_lighting_ex(albedo, albedo, uv, world_px, is_emissive);
}
