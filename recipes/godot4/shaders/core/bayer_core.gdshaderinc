// Shared 4x4 Bayer ordered-dither occlusion core (O3 RoofOnly + O2 Bayer, 0 dirty off-palette colors)

uniform bool bayer_enabled = true;
uniform float bayer_dissolve = 0.0; // 0.0 = opaque, 1.0 = full dissolve (driven by OccluderTracker hysteresis)
uniform float bayer_keep_ratio = 0.375; // 0.0 = clear cutout, 0.375 = crisp pixel lattice keep
uniform vec2 occluder_actor_world = vec2(-9999.0, -9999.0);
uniform float occluder_radius_px = 0.0; // 0.0 = RoofOnly uniform dissolve; >0 = circular canopy window

float bayer4x4(ivec2 p) {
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

bool should_bayer_discard(vec2 world_px) {
    if (!bayer_enabled || bayer_dissolve <= 0.001) {
        return false;
    }
    float strength = bayer_dissolve;
    if (occluder_radius_px > 0.5) {
        float d = length(world_px - occluder_actor_world);
        if (d > occluder_radius_px) {
            return false;
        }
        float edge = clamp(1.0 - (d / occluder_radius_px), 0.0, 1.0);
        strength *= smoothstep(0.0, 0.35, edge);
    }
    float cut = strength * (1.0 - bayer_keep_ratio);
    float thresh = bayer4x4(ivec2(floor(world_px)));
    return thresh < cut;
}
