extends "res://scripts/world/world_ground.gd"
## 室内地面：直接铺一张预先画好的房间图（木地板 + 顶墙 + 边框 + 门洞），
## 其余能力（props / y-sort / 碰撞）全部沿用 world_ground。
##
## 为什么不用基类的调色板噪声：木地板需要清晰的板缝与木纹，程序噪声会糊成一块布。
## 房间图由 tools/art/gen_interior.py 生成（尺寸 = map_w*64 × map_h*64）。

var room_tex := ""
var wall_px := 176.0          # 顶墙高度（与房间图一致）
var border_px := 12.0         # 侧/底边框厚度（与房间图一致）
var door_cx := 0.0            # 门洞中心（像素）


func set_room(path: String, p_door_cx: float) -> void:
	room_tex = path
	door_cx = p_door_cx


func _build_tiles() -> void:
	var t := Util.tex(room_tex)
	if t == null:
		super._build_tiles()
		return
	var spr := Sprite2D.new()
	spr.texture = t
	spr.centered = false
	spr.z_index = -110
	add_child(spr)


func _ready() -> void:
	super._ready()
	_build_bounds()


## 房间四周的碰撞（门洞不参与，出门用 E 交互，避免玩家走出画面）
func _build_bounds() -> void:
	var body := StaticBody2D.new()
	body.name = "RoomWalls"
	body.collision_layer = 1
	body.collision_mask = 0
	add_child(body)

	var iw := float(map_w) * TILE
	var ih := float(map_h) * TILE
	_add_rect(body, Rect2(0, 0, iw, wall_px))
	_add_rect(body, Rect2(0, 0, border_px, ih))
	_add_rect(body, Rect2(iw - border_px, 0, border_px, ih))
	_add_rect(body, Rect2(0, ih - border_px, iw, border_px))


func _add_rect(body: StaticBody2D, r: Rect2) -> void:
	var cs := CollisionShape2D.new()
	var sh := RectangleShape2D.new()
	sh.size = r.size
	cs.shape = sh
	cs.position = r.position + r.size * 0.5
	body.add_child(cs)
