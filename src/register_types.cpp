#include "register_types.h"

#include "utf8.h"

#include <gdextension_interface.h>
#include <godot_cpp/core/defs.hpp>
#include <godot_cpp/godot.hpp>

// --- 核心 ---
#include "game_database.h"
#include "game_state.h"

// --- 实时战斗 ---
#include "rtbattle/realtime_unit.h"
#include "rtbattle/realtime_system.h"

// --- 任务 / 对话 ---
#include "npc/dialogue_runner.h"
#include "quest/quest_system.h"

using namespace godot;

void initialize_canghai_module(ModuleInitializationLevel p_level) {
	if (p_level != MODULE_INITIALIZATION_LEVEL_SCENE) {
		return;
	}

	GDREGISTER_CLASS(CangHaiGameState);
	GDREGISTER_CLASS(CangHaiDatabase);

	GDREGISTER_CLASS(CangHaiQuestSystem);
	GDREGISTER_CLASS(CangHaiDialogueRunner);

	GDREGISTER_CLASS(CangHaiRTUnit);
	GDREGISTER_CLASS(CangHaiRTSystem);

	UtilityFunctions::print(u8("[CangHai] GDExtension 已加载 —— 所有 C++ 玩法系统就绪。"));
}

void uninitialize_canghai_module(ModuleInitializationLevel p_level) {
	if (p_level != MODULE_INITIALIZATION_LEVEL_SCENE) {
		return;
	}
}

extern "C" {
GDExtensionBool GDE_EXPORT canghai_library_init(GDExtensionInterfaceGetProcAddress p_get_proc_address,
		const GDExtensionClassLibraryPtr p_library, GDExtensionInitialization *r_initialization) {
	godot::GDExtensionBinding::InitObject init_obj(p_get_proc_address, p_library, r_initialization);

	init_obj.register_initializer(initialize_canghai_module);
	init_obj.register_terminator(uninitialize_canghai_module);
	init_obj.set_minimum_library_initialization_level(MODULE_INITIALIZATION_LEVEL_SCENE);

	return init_obj.init();
}
}
