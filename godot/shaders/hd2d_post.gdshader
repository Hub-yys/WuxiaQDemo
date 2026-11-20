shader_type canvas_item;
// HD-2D 后期处理：景深 + 暖调 + 暗角 + 顶部体积光
//
// 为什么需要它：
//   参考原游戏（2560x1440 实测）的「HD-2D 感」主要来自镜头语言 ——
//   焦点外虚化、整体暖黄光、四角压暗、右上天空溢光，
//   而不是角色贴图的分辨率。同一张场景截图加这套后处理后
//   观感立刻从「平面 2D 小游戏」变成「景深布光的 2.5D」。
//
// 用法：挂在覆盖全屏的 ColorRect 上，置于世界之上、UI 之下。

uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;

// 焦点（NDC，0..1；y 向下）
uniform vec2 focus_center = vec2(0.5, 0.58);
uniform float focus_radius : hint_range(0.02, 0.90) = 0.30;
uniform float falloff : hint_range(0.30, 3.0) = 1.70;
uniform float blur_max : hint_range(0.0, 8.0) = 1.5;

// 影调
uniform vec3 warm_tint = vec3(1.055, 1.020, 0.935);
uniform float contrast : hint_range(0.0, 1.0) = 0.12;
uniform float lift : hint_range(0.0, 0.3) = 0.020;
uniform float saturation : hint_range(0.5, 1.6) = 1.06;

// 暗角
uniform float vignette_amount : hint_range(0.0, 1.2) = 0.30;
uniform float vignette_power : hint_range(0.6, 4.0) = 1.7;

// 顶部体积光
uniform vec2 glow_center = vec2(0.70, 0.02);
uniform vec2 glow_scale = vec2(0.34, 0.26);
uniform vec3 glow_color = vec3(0.16, 0.125, 0.055);
uniform float glow_amount : hint_range(0.0, 0.6) = 0.16;

// 局部提亮（角色附近稍微亮一点，把视线拉到主角）
uniform float focus_boost : hint_range(0.0, 0.4) = 0.05;

vec3 tap(vec2 uv) {
	return texture(screen_tex, clamp(uv, vec2(0.0), vec2(1.0))).rgb;
}

void fragment() {
	vec2 uv = SCREEN_UV;
	vec2 px = SCREEN_PIXEL_SIZE;
	float aspect = (1.0 / px.x) / max(1.0, 1.0 / px.y);

	// ---- 景深权重：离焦点越远越模糊 ----
	float ar = max(1.0, aspect);
	vec2 dv = vec2((uv.x - focus_center.x) * ar, uv.y - focus_center.y);
	float dist = length(dv);
	float t = clamp((dist - focus_radius) / max(0.001, 0.85 - focus_radius), 0.0, 1.0);
	t = pow(t, falloff);
	float blur = t * blur_max;

	// ---- 12 抽样环形模糊（半径按权重缩放，不模糊时只取中心）----
	vec3 col = tap(uv);
	if (blur > 0.05) {
		vec3 acc = col;
		float wsum = 1.0;
		const int N = 12;
		for (int i = 0; i < N; i++) {
			float a = float(i) * 6.2831853 / float(N);
			// 两圈：近圈权重大，远圈补足散景
			for (int k = 1; k <= 2; k++) {
				float r = blur * (0.55 + 0.85 * float(k));
				vec2 off = vec2(cos(a + float(k) * 0.52), sin(a + float(k) * 0.31)) * px * r;
				float w = 1.0 / float(k);
				acc += tap(uv + off) * w;
				wsum += w;
			}
		}
		col = acc / wsum;
	}

	// ---- 焦点区域轻微提亮（主角所在）----
	float fb = 1.0 - smoothstep(0.0, focus_radius * 1.9, dist);
	col *= 1.0 + fb * focus_boost;

	// ---- 顶部体积光 ----
	vec2 gv = (uv - glow_center) / glow_scale;
	float g = exp(-dot(gv, gv));
	col += glow_color * g * glow_amount * 3.0;

	// ---- 暖调 + 对比 + 饱和度 ----
	col *= warm_tint;
	float lum = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(vec3(lum), col, saturation);
	col = (col - 0.5) * (1.0 + contrast) + 0.5;
	col = col * (1.0 - lift) + lift;

	// ---- 暗角 ----
	vec2 vv = (uv - 0.5) * vec2(1.0, 1.0);
	float vig = 1.0 - vignette_amount * pow(clamp(dot(vv, vv) * 2.0, 0.0, 1.0), vignette_power);
	col *= vig;

	COLOR = vec4(clamp(col, vec3(0.0), vec3(1.0)), 1.0);
}
