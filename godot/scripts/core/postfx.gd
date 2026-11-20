extends CanvasLayer
## 全屏 HD-2D 后期处理层（景深 + 暖调 + 暗角 + 顶部体积光）
##
## 为什么需要它：
##   参考原游戏的「HD-2D 感」主要来自镜头语言 —— 焦点外虚化、整体暖黄、
##   四角压暗、上方天空溢光。同一张场景截图加上这层后处理后，观感立刻
##   从「平面 2D 小游戏」变成「有景深布光的 2.5D」。
##
## 层级：世界(0) < WorldUI(40) < 本层(50) < HUD(60) < Dialogue(70) < QuestLog(72)
##   —— 必须低于 HUD/Dialogue，否则界面文字会被景深糊掉。

const SHADER_PATH := "res://shaders/hd2d_post.gdshader"

var rect: ColorRect
var mat: ShaderMaterial


func _ready() -> void:
	layer = 50

	var sh: Shader = null
	if ResourceLoader.exists(SHADER_PATH):
		sh = load(SHADER_PATH) as Shader
	if sh == null:
		push_warning("[PostFX] 找不到 " + SHADER_PATH + "，跳过后期处理")
		return

	rect = ColorRect.new()
	rect.name = "PostRect"
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rect.color = Color(1, 1, 1, 1)
	# 注意：anchors 必须在 add_child 之后设，否则节点尚未进入 tree，
	# 得到的 size 不是视口尺寸 —— 全屏层会小一圈、四周露黑边。
	add_child(rect)
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	if rect.has_method("set_anchors_and_offsets_preset"):
		rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	rect.offset_left = 0.0
	rect.offset_top = 0.0
	rect.offset_right = 0.0
	rect.offset_bottom = 0.0

	mat = ShaderMaterial.new()
	mat.shader = sh
	rect.material = mat

	_apply_preset()


## 让焦点始终跟着屏幕中心（玩家在画面正中），并按窗口比例调一点强度。
func _apply_preset() -> void:
	if mat == null:
		return
	mat.set_shader_parameter("focus_center", Vector2(0.5, 0.58))
	mat.set_shader_parameter("focus_radius", 0.30)
	mat.set_shader_parameter("falloff", 1.70)
	mat.set_shader_parameter("blur_max", 1.5)
	mat.set_shader_parameter("warm_tint", Vector3(1.055, 1.020, 0.935))
	mat.set_shader_parameter("contrast", 0.12)
	mat.set_shader_parameter("lift", 0.020)
	mat.set_shader_parameter("saturation", 1.06)
	mat.set_shader_parameter("vignette_amount", 0.30)
	mat.set_shader_parameter("vignette_power", 1.7)
	mat.set_shader_parameter("glow_center", Vector2(0.70, 0.02))
	mat.set_shader_parameter("glow_scale", Vector2(0.34, 0.26))
	mat.set_shader_parameter("glow_color", Vector3(0.16, 0.125, 0.055))
	mat.set_shader_parameter("glow_amount", 0.16)
	mat.set_shader_parameter("focus_boost", 0.05)


## 外部调参入口（做 A/B 对比或按场景定制时用）
func set_param(name: String, value: Variant) -> void:
	if mat == null:
		return
	mat.set_shader_parameter(name, value)


func set_enabled(on: bool) -> void:
	if rect != null and is_instance_valid(rect):
		rect.visible = on
