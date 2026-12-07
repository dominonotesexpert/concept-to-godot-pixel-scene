shader_type canvas_item;
render_mode unshaded, blend_add;

// Stepped Pixel-Art Volumetric Light Shaft / God-Ray / Searchlight / Train Headlight Cone (Godot 4.3+)
// Renders crisp discrete-band light shafts locked to integer art pixels (zero airbrushed gradient soup!).
// Attach to a ColorRect (size = bounding box of the beam in art px).

global uniform float wind_time;

uniform vec2 rect_size_px = vec2(160.0, 220.0);
uniform vec3 beam_color : source_color = vec3(1.0, 0.88, 0.64);
uniform float beam_opacity = 0.24;
uniform float beam_steps = 4.0;          // Discrete intensity bands (3..5 reads cleanly as pixel art)
uniform float top_width = 0.28;          // Normalized width at UV.y=0 (0..1)
uniform float bottom_width = 0.82;       // Normalized width at UV.y=1 (0..1)
uniform float skew_x = 0.22;             // Horizontal slant across vertical drop (-0.5..+0.5)
uniform float ray_count = 3.0;           // Internal sub-ribbons (1 = single headlight cone, 3..5 = skylight god rays)
uniform float ray_contrast = 0.42;       // Modulation strength between sub-ribbons
uniform float drift_fps = 5.0;           // Calm stepped pixel cadence
uniform float drift_speed = 0.35;        // Subtle drifting cloud/dust shimmer along the beam
uniform float bayer_edge = 0.35;         // Crisp 4x4 Bayer edge stepping (0..0.6)
uniform float vertical_fade_top = 0.08;
uniform float vertical_fade_bottom = 0.85;
uniform bool horizontal_cone = false;    // Set true for left/right train headlight or lighthouse beam!

float shaft_bayer4x4(ivec2 p) {
    int x = p.x & 3;
    int y = p.y & 3;
    int idx = y * 4 + x;
    const float M[16] = float[16](
        0.0/16.0,  8.0/16.0,  2.0/16.0, 10.0/16.0,
       12.0/16.0,  4.0/16.0, 14.0/16.0,  6.0/16.0,
        3.0/16.0, 11.0/16.0,  1.0/16.0,  9.0/16.0,
       15.0/16.0,  7.0/16.0, 13.0/16.0,  5.0/16.0
    );
    return M[idx];
}

void fragment() {
    vec2 px = floor(UV * max(rect_size_px, vec2(1.0)));
    vec2 suv = (px + vec2(0.5)) / max(rect_size_px, vec2(1.0));

    // Optionally orient beam along X (e.g., train headlight or lighthouse sweep)
    float along = horizontal_cone ? suv.x : suv.y;
    float across = horizontal_cone ? suv.y : suv.x;

    float center = 0.5 + skew_x * (along - 0.5);
    float half_w = 0.5 * mix(top_width, bottom_width, along);
    float dist = abs(across - center) / max(0.001, half_w);
    if (dist >= 1.0) {
        discard;
    }

    float edge = clamp(1.0 - dist, 0.0, 1.0);
    float v_in = smoothstep(0.0, max(0.01, vertical_fade_top), along);
    float v_out = 1.0 - smoothstep(min(0.99, vertical_fade_bottom), 1.0, along);
    float raw = edge * v_in * v_out;

    // Multi-ribbon internal shafts (for broken roofs, forest canopies, underwater caustics)
    float t_q = (drift_fps > 0.5) ? (floor(wind_time * drift_fps) / drift_fps) : wind_time;
    if (ray_count > 1.05) {
        float u_ray = (across - center) / max(0.001, half_w);
        float rib = 0.5 + 0.5 * sin(u_ray * 3.14159265 * ray_count + sin(t_q * drift_speed) * 0.45);
        float rib2 = 0.5 + 0.5 * sin(u_ray * 3.14159265 * (ray_count * 1.7) - t_q * drift_speed * 0.7);
        raw *= mix(1.0 - ray_contrast, 1.0, clamp(rib * 0.65 + rib2 * 0.35, 0.0, 1.0));
    }

    // Quantize into crisp pixel-art light steps with optional Bayer seam dither
    float b = (shaft_bayer4x4(ivec2(px)) - 0.5) * bayer_edge;
    float stepped = floor(clamp(raw, 0.0, 1.0) * beam_steps + 0.5 + b) / max(1.0, beam_steps);
    if (stepped <= 0.001) {
        discard;
    }

    COLOR = vec4(beam_color * (stepped * beam_opacity), 1.0);
}
