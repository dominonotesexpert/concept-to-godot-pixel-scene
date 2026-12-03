shader_type canvas_item;
render_mode unshaded;

// Directional integer-stepped flow strip (waterfalls, rapids, conveyor belts, energy conduits)

global uniform float wind_time;

uniform vec2 scroll_dir = vec2(0.0, 1.0); // (0,1)=waterfall down, (1,0)=conveyor right
uniform float scroll_speed_px_s = 28.0;
uniform float step_fps = 10.0;
uniform vec2 strip_size_px = vec2(32.0, 80.0);

void fragment() {
    float t_step = floor(wind_time * max(1.0, step_fps)) / max(1.0, step_fps);
    vec2 shift_px = floor(scroll_dir * (scroll_speed_px_s * t_step) + 0.5);
    vec2 uv_scrolled = fract(UV - shift_px / max(vec2(1.0), strip_size_px));
    vec4 c = texture(TEXTURE, uv_scrolled);
    if (c.a < 0.5) {
        discard;
    }
    COLOR = c;
}
