// Shared 8-role x 5-mood semantic LUT lookup core (Godot 4.3+)
// Requires project.godot [shader_globals]:
//   - float world_mood_time
//   - int world_emissive_bits (default 255 = all 8 independent emissive slots ON)
// Requires hdr_2d=false so raw index textures read exact integers.
// Raw index texture channels: R=palette_col (0..255), G=role (0..7), B=emissive_slot (0..8), A=alpha.

global uniform float world_mood_time;
global uniform int world_emissive_bits;

uniform bool use_semantic_lut = true;
uniform int lit_base_state_index = 0; // Row used as un-darkened base albedo under local dynamic lights
uniform sampler2D lut_tex : filter_nearest, repeat_disable;
uniform sampler2D index_tex : filter_nearest, repeat_disable;
uniform float emissive_slot_mask = 1.0; // Optional per-node override (0.0 extinguishes node emissives)

vec4 sample_semantic_lut_ex(vec2 uv, vec4 base_rgba, out bool is_emissive, out vec3 lit_base_rgb) {
    is_emissive = false;
    lit_base_rgb = base_rgba.rgb;
    if (!use_semantic_lut) {
        return base_rgba;
    }
    vec4 idx = texture(index_tex, uv);
    if (idx.a < 0.5) {
        return vec4(0.0);
    }
    int col = int(round(idx.r * 255.0));
    int role = int(round(idx.g * 255.0));
    int slot = int(round(idx.b * 255.0));

    // Per-slot global bitmask control (slots 1..8 -> bits 0..7):
    // Allows two identical daytime windows/signs to switch ON or OFF independently at night!
    if (role == 4 || role == 5) {
        bool slot_on = (emissive_slot_mask >= 0.5);
        if (slot >= 1 && slot <= 8) {
            int bit = 1 << (slot - 1);
            slot_on = slot_on && ((world_emissive_bits & bit) != 0);
        }
        if (!slot_on) {
            role = 3; // Fall back to unlit structure_body glass/surface!
        } else {
            is_emissive = true;
        }
    }

    ivec2 lut_sz = textureSize(lut_tex, 0);
    int max_col = max(0, lut_sz.x - 1);
    int max_role = max(0, (lut_sz.y / 5) - 1);
    col = clamp(col, 0, max_col);
    role = clamp(role, 0, max_role);

    float t = mod(world_mood_time, 5.0);
    int row_a = int(floor(t));
    int row_b = (row_a + 1) % 5;
    float frac = t - floor(t);

    vec3 ca = texelFetch(lut_tex, ivec2(col, role * 5 + row_a), 0).rgb;
    vec3 cb = texelFetch(lut_tex, ivec2(col, role * 5 + row_b), 0).rgb;
    int base_row = clamp(lit_base_state_index, 0, 4);
    lit_base_rgb = texelFetch(lut_tex, ivec2(col, role * 5 + base_row), 0).rgb;
    return vec4(mix(ca, cb, frac), 1.0);
}

vec4 sample_semantic_lut(vec2 uv, vec4 base_rgba, out bool is_emissive) {
    vec3 _unused_base;
    return sample_semantic_lut_ex(uv, base_rgba, is_emissive, _unused_base);
}
