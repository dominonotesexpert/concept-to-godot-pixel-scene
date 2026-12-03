shader_type canvas_item;
render_mode unshaded;

// 6-Step Indexed-Tone Pixel Water / Wet Neon Puddle / Emissive Fluid / Painted Shimmer Overlay
// Presets:
//   0 = natural_pond_river
//   1 = wet_puddle_neon
//   2 = emissive_fluid
//   3 = painted_shimmer_overlay (preserves hand-painted concept water + integer ripples & glints!)
// Uses baked shore_sdf_tex (R=depth_px, G=row_below_far_bank, B=lap_dist, A=mask)
// plus camera-synced reflection_tex SubViewport (0.5px shimmer eliminated!).

global uniform float wind_time;
global uniform float world_mood_time;

uniform int water_preset = 0; // 0=natural_pond_river, 1=wet_puddle_neon, 2=emissive_fluid, 3=painted_shimmer_overlay
uniform sampler2D shore_sdf_tex : filter_nearest, repeat_disable;
uniform sampler2D reflection_tex : filter_nearest, repeat_disable;
uniform sampler2D lut_tex : filter_nearest, repeat_disable;
uniform sampler2D screen_tex : hint_screen_texture, filter_nearest, repeat_disable;
uniform bool use_reflection_tex = true;
uniform bool use_mood_tint = true;
uniform vec2 canvas_size = vec2(480.0, 270.0);
uniform float sky_row_1 = 14.0;
uniform float sky_row_2 = 28.0;
uniform float ripple_fps = 5.0; // Calm 5 FPS pixel-art water cadence (harmonizes with grass/tree wind!)
uniform bool shore_shimmer_enabled = true;

// 10 discrete indexed water tones (overridable per scene palette; zero alpha blending mush!)
uniform vec3 tone_0 : source_color = vec3(0.114, 0.227, 0.267); // darkest reflection/deepest
uniform vec3 tone_1 : source_color = vec3(0.141, 0.314, 0.353); // deep water
uniform vec3 tone_2 : source_color = vec3(0.180, 0.392, 0.408); // mid water
uniform vec3 tone_3 : source_color = vec3(0.247, 0.518, 0.518); // shallow / sky 1
uniform vec3 tone_4 : source_color = vec3(0.365, 0.624, 0.651); // bright foreground sky
uniform vec3 tone_5 : source_color = vec3(0.435, 0.702, 0.659); // foam / glint edge
uniform vec3 tone_6 : source_color = vec3(0.769, 0.925, 0.886); // bright sparkle / ripple core
uniform vec3 tone_7 : source_color = vec3(0.353, 0.576, 0.518); // shallow verge

varying vec4 v_modulate;

void vertex() {
    v_modulate = COLOR;
}

vec3 tone_color(int t) {
    if (t <= 0) return tone_0;
    if (t == 1) return tone_1;
    if (t == 2) return tone_2;
    if (t == 3) return tone_3;
    if (t == 4) return tone_4;
    if (t == 5) return tone_5;
    if (t == 6) return tone_6;
    return tone_7;
}

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

void fragment() {
    vec4 sdf = texture(shore_sdf_tex, UV);
    if (sdf.a < 0.5) {
        discard;
    }

    float depth = sdf.r * 255.0;
    float row = sdf.g * 255.0;
    float lap_d = sdf.b * 255.0;
    vec2 px = floor(UV * canvas_size);

    // Integer-cycle 5s phase loop (t and t+5s match pixel-for-pixel)
    const float LOOP = 5.0;
    float p1 = 6.2831853 * 1.0 * wind_time / LOOP;
    float p2 = 6.2831853 * 2.0 * wind_time / LOOP;
    bool inner_bank = (px.y > 2.0 && px.y < canvas_size.y - 3.0 && px.x > 2.0 && px.x < canvas_size.x - 3.0);

    // Preset 3: Painted Shimmer Overlay (preserves hand-painted concept water 100% at rest,
    // adds crisp stepped-FPS integer ripples + soft inner-water shore sheen when wind_time > 0)
    if (water_preset == 3) {
        float active = step(0.001, abs(wind_time));
        float t_q = (ripple_fps > 0.5) ? (floor(wind_time * ripple_fps) / ripple_fps) : wind_time;
        float pq1 = 6.2831853 * 1.0 * t_q / LOOP;
        float pq2 = 6.2831853 * 2.0 * t_q / LOOP;
        float wave_amp = (depth > 4.0) ? 1.0 : 0.0;
        float dx = active * floor(wave_amp * sin(px.y * 0.55 - pq2 + px.x * 0.04) + 0.5);
        vec2 suv = clamp(SCREEN_UV + vec2(dx * SCREEN_PIXEL_SIZE.x, 0.0), vec2(0.0), vec2(1.0));
        // Only shift if neighbor pixel is ALSO safely inside water interior (depth >= 2.5; zero bank bleed!)
        vec2 n_uv = clamp(UV + vec2(dx / canvas_size.x, 0.0), vec2(0.0), vec2(1.0));
        vec4 n_sdf = texture(shore_sdf_tex, n_uv);
        if (n_sdf.a < 0.5 || (n_sdf.r * 255.0) < 2.5) {
            suv = SCREEN_UV;
        }
        vec3 base_rgb = texture(screen_tex, suv).rgb;
        if (active > 0.5) {
            // Soft inner-water shore-lap sheen at depth 2..3 (NEVER touches depth=1 bank outline!)
            if (shore_shimmer_enabled && inner_bank && depth >= 2.0) {
                float along = px.x * 0.42 + px.y * 0.22;
                float dash = sin(along - pq1) + 0.45 * sin(along * 0.4 + 1.1 - pq1);
                float ring = (sin(pq1) > 0.35) ? 3.0 : 2.0;
                if (abs(depth - ring) < 0.55 && dash > 0.92) {
                    base_rgb = mix(base_rgb, base_rgb * 1.10 + vec3(0.02, 0.025, 0.03), 0.38);
                }
            }
            // Occasional 3px horizontal open-water glint dash (strictly deep water depth > 5)
            vec2 cell = floor(px / vec2(26.0, 14.0));
            float gh = hash21(cell);
            float life = fract(t_q / LOOP + gh);
            if (depth > 5.0 && gh > 0.80 && life < 0.14) {
                vec2 c_px = (cell + vec2(0.5)) * vec2(26.0, 14.0);
                if (abs(px.y - c_px.y) < 0.6 && abs(px.x - c_px.x) <= 1.5) {
                    base_rgb = min(vec3(1.0), base_rgb * 1.24 + vec3(0.05, 0.055, 0.06));
                }
            }
        }
        COLOR = vec4(base_rgb, v_modulate.a);
    } else {
        // Step 1 & 2: Depth + foreground sky sheen
        int tone = (depth > 7.0) ? 1 : 2;
        if (depth < 3.0) {
            tone = 3;
        } else if (water_preset == 0) {
            if (row >= sky_row_2) {
                tone = 4;
            } else if (row >= sky_row_1) {
                tone = 3;
            }
        }

        // Step 3: Integer line-scrolled reflections
        vec3 neon_reflect = vec3(0.0);
        bool has_neon_reflect = false;
        if (use_reflection_tex) {
            float amp = (row < 3.0) ? 0.0 : ((row < 30.0) ? 1.0 : 2.0);
            float dx = floor(amp * sin(px.y * 0.75 - p2) + 0.5);
            vec2 ruv = clamp(UV + vec2(dx / canvas_size.x, 0.0), vec2(0.0), vec2(1.0));
            vec4 rcol = texture(reflection_tex, ruv);
            if (rcol.a > 0.5) {
                if (water_preset == 1) {
                    // Wet neon street puddle: preserve vivid neon reflection hues with discrete step darkening
                    neon_reflect = rcol.rgb * 0.78;
                    has_neon_reflect = true;
                } else {
                    float lum = dot(rcol.rgb, vec3(0.30, 0.59, 0.11));
                    int rtone = (lum < 0.25) ? 0 : ((lum < 0.48) ? 1 : 2);
                    tone = min(tone, rtone);
                }
            }
        }

        // Step 4: Shallow edge + lapping shore foam dashes (natural pond/river only)
        if (water_preset == 0) {
            if (inner_bank && depth < 2.0 && tone >= 3) {
                tone = 7;
            }
            float along = px.x * 0.55 + px.y * 0.23;
            float dash = sin(along - p2) + 0.6 * sin(along * 0.42 + 1.3 - p1);
            float ring = (sin(p2) > 0.35) ? 3.0 : 2.0;
            if (inner_bank && abs(lap_d - ring) < 0.6 && dash > 0.55 && tone >= 2) {
                tone = 5;
            }
        }

        // Step 6: Discrete sky glints / raindrop ripple rings
        vec2 cell = floor(px / vec2(24.0, 14.0));
        float h = hash21(cell);
        float life = fract(wind_time / LOOP + h);
        if (water_preset == 1 && h > 0.55 && life < 0.22) {
            // Discrete raindrop ellipse ring on wet street puddle
            vec2 c_px = (cell + vec2(0.5)) * vec2(24.0, 14.0);
            float frame = floor((life / 0.22) * 5.0);
            float rx = 1.0 + frame * 1.5;
            float ry = max(0.5, rx * 0.5);
            vec2 d = (px - c_px) / vec2(rx, ry);
            float ring_d = abs(length(d) - 1.0);
            if (ring_d < 0.25) {
                tone = (frame < 3.0) ? 6 : 5;
                has_neon_reflect = false;
            }
        } else if (water_preset == 0 && row >= sky_row_1 && h > 0.72 && life < 0.14) {
            // Horizontal pixel sky glint dash
            vec2 c_px = (cell + vec2(0.5)) * vec2(24.0, 14.0);
            if (abs(px.y - c_px.y) < 0.6 && abs(px.x - c_px.x) <= 2.0) {
                tone = (abs(px.x - c_px.x) < 1.0) ? 6 : 5;
            }
        } else if (water_preset == 2) {
            // Emissive fluid (lava/coolant) slow stepped bubble bands
            float wave = sin(px.x * 0.25 + p1) * cos(px.y * 0.25 - p1);
            tone = (wave > 0.45) ? 6 : ((wave > 0.0) ? 5 : 3);
        }

        vec3 out_rgb = has_neon_reflect ? neon_reflect : tone_color(tone);
        COLOR = vec4(out_rgb, v_modulate.a);
    }
}
