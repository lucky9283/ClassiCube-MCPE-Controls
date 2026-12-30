#!/usr/bin/env python3
"""Version-locked MCPE-style touch controls patch for ClassiCube."""
from pathlib import Path
import subprocess
import sys

UPSTREAM_COMMIT = "74622c72624ab4b4418c0dfdb7c9a18b23cfb276"

def replace_once(root: Path, rel: str, old: str, new: str, label: str) -> None:
    path = root / rel
    if not path.is_file():
        raise SystemExit(f"Missing source file: {rel}")
    data = path.read_text(encoding="utf-8")
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"{rel}: expected one {label} anchor, found {count}")
    path.write_text(data.replace(old, new, 1), encoding="utf-8", newline="\n")

def apply(root: Path) -> None:
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception as exc:
        raise SystemExit(f"Could not identify upstream source commit: {exc}")
    if commit != UPSTREAM_COMMIT:
        raise SystemExit(
            f"Unsupported ClassiCube source revision {commit}; expected {UPSTREAM_COMMIT}"
        )

    # A setting lets the player switch between a fixed four-way D-pad and
    # the existing circular thumbstick.
    replace_once(root, "src/Options.h",
        '#define OPT_TOUCH_SCALE "gui-touchscale"\n',
        '#define OPT_TOUCH_SCALE "gui-touchscale"\n#define OPT_TOUCH_CONTROL_STYLE "gui-touch-control-style"\n',
        "touch-control option")

    # Generate a ray through the exact screen pixel that was touched.
    replace_once(root, "src/Camera.h",
        "void Camera_KeyLookUpdate(float delta);\n",
        "void Camera_KeyLookUpdate(float delta);\n"
        "/* Calculates a world ray through a screen-space pixel. */\n"
        "void Camera_GetPickingRay(int x, int y, Vec3* origin, Vec3* dir);\n",
        "camera picking-ray declaration")

    replace_once(root, "src/Camera.c",
        "static void PerspectiveCamera_GetPickedBlock(struct RayTracer* t) {\n"
        "\tstruct LocalPlayer* p = Entities.CurPlayer;\n"
        "\tstruct Entity* e      = &p->Base;\n\n"
        "\tVec3 dir    = Vec3_GetDirVector(e->Yaw * MATH_DEG2RAD, e->Pitch * MATH_DEG2RAD + Camera.TiltPitch);\n"
        "\tVec3 eyePos = Entity_GetEyePosition(e);\n"
        "\tPicking_CalcPickedBlock(&eyePos, &dir, p->ReachDistance, t);\n"
        "}\n",
        "static void PerspectiveCamera_GetPickedBlock(struct RayTracer* t) {\n"
        "\tstruct LocalPlayer* p = Entities.CurPlayer;\n"
        "\tstruct Entity* e      = &p->Base;\n\n"
        "\tVec3 dir    = Vec3_GetDirVector(e->Yaw * MATH_DEG2RAD, e->Pitch * MATH_DEG2RAD + Camera.TiltPitch);\n"
        "\tVec3 eyePos = Entity_GetEyePosition(e);\n"
        "\tPicking_CalcPickedBlock(&eyePos, &dir, p->ReachDistance, t);\n"
        "}\n\n"
        "/* Builds a ray from the active camera through a touch-screen pixel. */\n"
        "void Camera_GetPickingRay(int x, int y, Vec3* origin, Vec3* dir) {\n"
        "\tVec2 rot;\n"
        "\tVec3 forward, right, up, part;\n"
        "\tfloat halfFov, tanHalfFov, aspect, nx, ny;\n\n"
        "\tif (!Camera.Active || Game.Width <= 0 || Game.Height <= 0) {\n"
        "\t\tstruct Entity* e = &Entities.CurPlayer->Base;\n"
        "\t\t*origin = Entity_GetEyePosition(e);\n"
        "\t\t*dir = Vec3_GetDirVector(e->Yaw * MATH_DEG2RAD,\n"
        "\t\t\t\te->Pitch * MATH_DEG2RAD + Camera.TiltPitch);\n"
        "\t\treturn;\n"
        "\t}\n\n"
        "\t*origin = Camera.CurrentPos;\n"
        "\trot = Camera.Active->GetOrientation();\n"
        "\tforward = Vec3_GetDirVector(rot.x, rot.y);\n"
        "\tright = Vec3_Create3(Math_CosF(rot.x), 0.0f, Math_SinF(rot.x));\n"
        "\tup = Vec3_Create3(Math_SinF(rot.x) * Math_SinF(rot.y),\n"
        "\t\t\tMath_CosF(rot.y), -Math_CosF(rot.x) * Math_SinF(rot.y));\n\n"
        "\thalfFov = (Camera.Fov * 0.5f) * MATH_DEG2RAD;\n"
        "\ttanHalfFov = Math_SafeDiv(Math_SinF(halfFov), Math_CosF(halfFov));\n"
        "\taspect = (float)Game.Width / (float)Game.Height;\n"
        "\tnx = (2.0f * ((float)x + 0.5f) / (float)Game.Width) - 1.0f;\n"
        "\tny = 1.0f - (2.0f * ((float)y + 0.5f) / (float)Game.Height);\n\n"
        "\t*dir = forward;\n"
        "\tVec3_Mul1(&part, &right, nx * aspect * tanHalfFov);\n"
        "\tVec3_Add(dir, dir, &part);\n"
        "\tVec3_Mul1(&part, &up, ny * tanHalfFov);\n"
        "\tVec3_Add(dir, dir, &part);\n"
        "\tVec3_Normalise(dir);\n"
        "}\n",
        "camera picking-ray implementation")

    # All existing block operations continue to use the normal camera target
    # except while one touch action is being processed.
    replace_once(root, "src/InputHandler.c",
        "enum MouseButton_ { MOUSE_LEFT, MOUSE_RIGHT, MOUSE_MIDDLE };\n",
        "enum MouseButton_ { MOUSE_LEFT, MOUSE_RIGHT, MOUSE_MIDDLE };\n"
        "static struct RayTracer* input_selectedPos;\n"
        "static struct RayTracer* InputHandler_GetSelectedPos(void) {\n"
        "\treturn input_selectedPos ? input_selectedPos : &Game_SelectedPos;\n"
        "}\n",
        "temporary target selector")

    replace_once(root, "src/InputHandler.c",
        "CPE_SendPlayerClick(button, pressed, (EntityID)input_pickingId, &Game_SelectedPos);",
        "CPE_SendPlayerClick(button, pressed, (EntityID)input_pickingId, InputHandler_GetSelectedPos());",
        "server click target")

    replace_once(root, "src/InputHandler.c",
        "closestFace = Game_SelectedPos.closest;",
        "closestFace = InputHandler_GetSelectedPos()->closest;",
        "pushback placement face")

    replace_once(root, "src/InputHandler.c",
        "IVec3_ToVec3(&pos, &Game_SelectedPos.translatedPos);",
        "IVec3_ToVec3(&pos, &InputHandler_GetSelectedPos()->translatedPos);",
        "placement collision target")

    replace_once(root, "src/InputHandler.c",
        "static void InputHandler_DeleteBlock(void) {\n"
        "\tIVec3 pos;\n"
        "\tBlockID old;\n"
        "\t/* always play delete animations, even if we aren't deleting a block */\n"
        "\tHeldBlockRenderer_ClickAnim(true);\n\n"
        "\tpos = Game_SelectedPos.pos;\n"
        "\tif (!Game_SelectedPos.valid || !World_Contains(pos.x, pos.y, pos.z)) return;\n",
        "static void InputHandler_DeleteBlock(void) {\n"
        "\tstruct RayTracer* selected = InputHandler_GetSelectedPos();\n"
        "\tIVec3 pos;\n"
        "\tBlockID old;\n"
        "\t/* always play delete animations, even if we aren't deleting a block */\n"
        "\tHeldBlockRenderer_ClickAnim(true);\n\n"
        "\tpos = selected->pos;\n"
        "\tif (!selected->valid || !World_Contains(pos.x, pos.y, pos.z)) return;\n",
        "delete at selected target")

    replace_once(root, "src/InputHandler.c",
        "static void InputHandler_PlaceBlock(void) {\n"
        "\tIVec3 pos;\n"
        "\tBlockID old, block;\n"
        "\tpos = Game_SelectedPos.translatedPos;\n"
        "\tif (!Game_SelectedPos.valid || !World_Contains(pos.x, pos.y, pos.z)) return;\n",
        "static void InputHandler_PlaceBlock(void) {\n"
        "\tstruct RayTracer* selected = InputHandler_GetSelectedPos();\n"
        "\tIVec3 pos;\n"
        "\tBlockID old, block;\n"
        "\tpos = selected->translatedPos;\n"
        "\tif (!selected->valid || !World_Contains(pos.x, pos.y, pos.z)) return;\n",
        "place at selected face")

    replace_once(root, "src/InputHandler.c",
        "static void InputHandler_PickBlock(void) {\n"
        "\tIVec3 pos;\n"
        "\tBlockID cur;\n"
        "\tpos = Game_SelectedPos.pos;\n"
        "\tif (!World_Contains(pos.x, pos.y, pos.z)) return;\n",
        "static void InputHandler_PickBlock(void) {\n"
        "\tstruct RayTracer* selected = InputHandler_GetSelectedPos();\n"
        "\tIVec3 pos;\n"
        "\tBlockID cur;\n"
        "\tpos = selected->pos;\n"
        "\tif (!selected->valid || !World_Contains(pos.x, pos.y, pos.z)) return;\n",
        "pick selected target")

    replace_once(root, "src/InputHandler.c",
        "#ifdef CC_BUILD_TOUCH\n"
        "static cc_bool AnyBlockTouches(void);\n"
        "#endif\n"
        "void InputHandler_Tick(float delta) {\n"
        "\tcc_bool left, middle, right;\n",
        "#ifdef CC_BUILD_TOUCH\n"
        "static int GetBlockTouchIndex(void);\n"
        "#endif\n"
        "void InputHandler_Tick(float delta) {\n"
        "\tcc_bool left, middle, right;\n"
        "#ifdef CC_BUILD_TOUCH\n"
        "\tstruct RayTracer touchPick;\n"
        "\tVec3 touchOrigin, touchDir;\n"
        "\tint touchIndex;\n"
        "#endif\n",
        "touch pick state")

    replace_once(root, "src/InputHandler.c",
        "#ifdef CC_BUILD_TOUCH\n"
        "\tif (Input_TouchMode) {\n"
        "\t\tleft   = (Input_HoldMode == INPUT_MODE_DELETE) && AnyBlockTouches();\n"
        "\t\tright  = (Input_HoldMode == INPUT_MODE_PLACE)  && AnyBlockTouches();\n"
        "\t\tmiddle = false;\n"
        "\t}\n"
        "#endif\n",
        "#ifdef CC_BUILD_TOUCH\n"
        "\tif (Input_TouchMode) {\n"
        "\t\ttouchIndex = Input_HoldMode == INPUT_MODE_NONE ? -1 : GetBlockTouchIndex();\n"
        "\t\tif (touchIndex >= 0) {\n"
        "\t\t\tCamera_GetPickingRay(Pointers[touchIndex].x, Pointers[touchIndex].y,\n"
        "\t\t\t\t\t&touchOrigin, &touchDir);\n"
        "\t\t\tPicking_CalcPickedBlock(&touchOrigin, &touchDir,\n"
        "\t\t\t\t\tEntities.CurPlayer->ReachDistance, &touchPick);\n"
        "\t\t\tinput_selectedPos = &touchPick;\n"
        "\t\t\tleft  = Input_HoldMode == INPUT_MODE_DELETE;\n"
        "\t\t\tright = Input_HoldMode == INPUT_MODE_PLACE;\n"
        "\t\t} else {\n"
        "\t\t\tinput_selectedPos = NULL;\n"
        "\t\t\tleft = right = false;\n"
        "\t\t}\n"
        "\t\tmiddle = false;\n"
        "\t}\n"
        "#endif\n",
        "held action screen-space ray")

    replace_once(root, "src/InputHandler.c",
        "\tif (left) {\n"
        "\t\tInputHandler_DeleteBlock();\n"
        "\t} else if (right) {\n"
        "\t\tInputHandler_PlaceBlock();\n"
        "\t} else if (middle) {\n"
        "\t\tInputHandler_PickBlock();\n"
        "\t}\n"
        "}\n",
        "\tif (left) {\n"
        "\t\tInputHandler_DeleteBlock();\n"
        "\t} else if (right) {\n"
        "\t\tInputHandler_PlaceBlock();\n"
        "\t} else if (middle) {\n"
        "\t\tInputHandler_PickBlock();\n"
        "\t}\n"
        "#ifdef CC_BUILD_TOUCH\n"
        "\tinput_selectedPos = NULL;\n"
        "#endif\n"
        "}\n",
        "clear temporary touch target")

    replace_once(root, "src/InputHandler.c",
        "static cc_bool AnyBlockTouches(void) {\n"
        "\tint i;\n"
        "\tfor (i = 0; i < Pointers_Count; i++) {\n"
        "\t\tif (!(touches[i].type & TOUCH_TYPE_BLOCKS)) continue;\n\n"
        "\t\t/* Touch might be an 'all' type - remove 'gui' type */\n"
        "\t\ttouches[i].type &= TOUCH_TYPE_BLOCKS | TOUCH_TYPE_CAMERA;\n"
        "\t\treturn true;\n"
        "\t}\n"
        "\treturn false;\n"
        "}\n",
        "static int GetBlockTouchIndex(void) {\n"
        "\tint i;\n"
        "\tfor (i = 0; i < Pointers_Count; i++) {\n"
        "\t\tif (!(touches[i].type & TOUCH_TYPE_BLOCKS)) continue;\n\n"
        "\t\t/* Ignore UI touches, but keep camera+block touches active. */\n"
        "\t\ttouches[i].type &= TOUCH_TYPE_BLOCKS | TOUCH_TYPE_CAMERA;\n"
        "\t\treturn i;\n"
        "\t}\n"
        "\treturn -1;\n"
        "}\n",
        "locate actual block touch")

    replace_once(root, "src/InputHandler.c",
        "static void CheckBlockTap(int i) {\n"
        "\tint btn, pressed;\n"
        "\tif (Game.Time > touches[i].start + 0.25) return;\n"
        "\tif (touches[i].type != TOUCH_TYPE_ALL)   return;\n\n"
        "\tif (Input_TapMode == INPUT_MODE_PLACE) {\n"
        "\t\tbtn = MOUSE_RIGHT;\n"
        "\t} else if (Input_TapMode == INPUT_MODE_DELETE) {\n"
        "\t\tbtn = MOUSE_LEFT;\n"
        "\t} else { return; }\n\n"
        "\tpressed = input_buttonsDown[btn];\n"
        "\tMouseStatePress(btn);\n\n"
        "\tif (btn == MOUSE_LEFT) { \n"
        "\t\tInputHandler_DeleteBlock();\n"
        "\t} else { \n"
        "\t\tInputHandler_PlaceBlock();\n"
        "\t}\n"
        "\tif (!pressed) MouseStateRelease(btn);\n"
        "}\n",
        "static void CheckBlockTap(int i) {\n"
        "\tstruct RayTracer touchPick;\n"
        "\tstruct RayTracer* previousPick = input_selectedPos;\n"
        "\tVec3 touchOrigin, touchDir;\n"
        "\tint btn, pressed;\n"
        "\tif (Game.Time > touches[i].start + 0.25) return;\n"
        "\tif (touches[i].type != TOUCH_TYPE_ALL)   return;\n\n"
        "\tif (Input_TapMode == INPUT_MODE_PLACE) {\n"
        "\t\tbtn = MOUSE_RIGHT;\n"
        "\t} else if (Input_TapMode == INPUT_MODE_DELETE) {\n"
        "\t\tbtn = MOUSE_LEFT;\n"
        "\t} else { return; }\n\n"
        "\tCamera_GetPickingRay(Pointers[i].x, Pointers[i].y, &touchOrigin, &touchDir);\n"
        "\tPicking_CalcPickedBlock(&touchOrigin, &touchDir,\n"
        "\t\t\tEntities.CurPlayer->ReachDistance, &touchPick);\n"
        "\tinput_selectedPos = &touchPick;\n\n"
        "\tpressed = input_buttonsDown[btn];\n"
        "\tMouseStatePress(btn);\n\n"
        "\tif (btn == MOUSE_LEFT) {\n"
        "\t\tInputHandler_DeleteBlock();\n"
        "\t} else {\n"
        "\t\tInputHandler_PlaceBlock();\n"
        "\t}\n"
        "\tif (!pressed) MouseStateRelease(btn);\n"
        "\tinput_selectedPos = previousPick;\n"
        "}\n",
        "tap targets finger pixel")

    # The touch settings screen gains a selector for D-pad versus thumbstick.
    replace_once(root, "src/TouchUI.c", "#define TOUCHCTRLS_BTNS 5\n",
        "#define TOUCHCTRLS_BTNS 6\n", "touch settings button count")

    replace_once(root, "src/TouchUI.c",
        "static void TouchCtrls_UpdateScale(void* screen) {\n"
        "\tcc_string value; char valueBuffer[STRING_SIZE];\n"
        "\tstruct TouchCtrlsScreen* s = (struct TouchCtrlsScreen*)screen;\n"
        "\tString_InitArray(value, valueBuffer);\n\n"
        "\tString_AppendConst(&value, \"Scale: \");\n"
        "\tString_AppendFloat(&value, Gui.RawTouchScale, 1);\n"
        "\tButtonWidget_Set(&s->btns[3], &value, &s->font);\n"
        "\ts->dirty = true;\n"
        "}\n",
        "static void TouchCtrls_UpdateScale(void* screen) {\n"
        "\tcc_string value; char valueBuffer[STRING_SIZE];\n"
        "\tstruct TouchCtrlsScreen* s = (struct TouchCtrlsScreen*)screen;\n"
        "\tString_InitArray(value, valueBuffer);\n\n"
        "\tString_AppendConst(&value, \"Scale: \");\n"
        "\tString_AppendFloat(&value, Gui.RawTouchScale, 1);\n"
        "\tButtonWidget_Set(&s->btns[3], &value, &s->font);\n"
        "\ts->dirty = true;\n"
        "}\n\n"
        "static cc_bool TouchScreen_UsesDpad(void) {\n"
        "\treturn Options_GetInt(OPT_TOUCH_CONTROL_STYLE, 0, 1, 1) == 1;\n"
        "}\n"
        "static void TouchCtrls_UpdateStyle(void* screen) {\n"
        "\tstruct TouchCtrlsScreen* s = (struct TouchCtrlsScreen*)screen;\n"
        "\tButtonWidget_SetConst(&s->btns[4], TouchScreen_UsesDpad() ?\n"
        "\t\t\t\"Movement: D-pad\" : \"Movement: Joystick\", &s->font);\n"
        "\ts->dirty = true;\n"
        "}\n",
        "movement control style helper")

    replace_once(root, "src/TouchUI.c",
        "static void TouchCtrls_Scale(void* screen, void* w) {\n"
        "\tstruct TouchCtrlsScreen* s = (struct TouchCtrlsScreen*)screen;\n"
        "\tstatic struct MenuInputDesc desc;\n"
        "\tcc_string value; char valueBuffer[STRING_SIZE];\n"
        "\tString_InitArray(value, valueBuffer);\n\n"
        "\tMenuInput_Float(desc, 0.25f, 5.0f, 1.0f);\n"
        "\tString_AppendFloat(&value, Gui.RawTouchScale, 1);\n"
        "\tMenuInputOverlay_Show(&desc, &value, TouchCtrls_ScaleDone, true);\n"
        "\ts->btns[3].active = 0;\n"
        "}\n",
        "static void TouchCtrls_Scale(void* screen, void* w) {\n"
        "\tstruct TouchCtrlsScreen* s = (struct TouchCtrlsScreen*)screen;\n"
        "\tstatic struct MenuInputDesc desc;\n"
        "\tcc_string value; char valueBuffer[STRING_SIZE];\n"
        "\tString_InitArray(value, valueBuffer);\n\n"
        "\tMenuInput_Float(desc, 0.25f, 5.0f, 1.0f);\n"
        "\tString_AppendFloat(&value, Gui.RawTouchScale, 1);\n"
        "\tMenuInputOverlay_Show(&desc, &value, TouchCtrls_ScaleDone, true);\n"
        "\ts->btns[3].active = 0;\n"
        "}\n"
        "static void TouchCtrls_Style(void* screen, void* w) {\n"
        "\tint style = TouchScreen_UsesDpad() ? 0 : 1;\n"
        "\tOptions_SetInt(OPT_TOUCH_CONTROL_STYLE, style);\n"
        "\tTouchCtrls_UpdateStyle(screen);\n"
        "\tTouchScreen_Refresh();\n"
        "}\n",
        "movement control style toggle")

    replace_once(root, "src/TouchUI.c",
        "static const struct SimpleButtonDesc touchCtrls_btns[5] = {\n"
        "\t{ -102,  -50, \"\",     TouchCtrls_Tap  },\n"
        "\t{  102,  -50, \"\",     TouchCtrls_Hold },\n"
        "\t{ -102,    0, \"\",     TouchCtrls_Sensitivity },\n"
        "\t{  102,    0, \"\",     TouchCtrls_Scale },\n"
        "\t{    0,   50, \"On-screen controls\", TouchCtrls_Onscreen }\n"
        "};\n",
        "static const struct SimpleButtonDesc touchCtrls_btns[TOUCHCTRLS_BTNS] = {\n"
        "\t{ -102,  -50, \"\",     TouchCtrls_Tap  },\n"
        "\t{  102,  -50, \"\",     TouchCtrls_Hold },\n"
        "\t{ -102,    0, \"\",     TouchCtrls_Sensitivity },\n"
        "\t{  102,    0, \"\",     TouchCtrls_Scale },\n"
        "\t{ -102,   50, \"\",     TouchCtrls_Style },\n"
        "\t{  102,   50, \"On-screen controls\", TouchCtrls_Onscreen }\n"
        "};\n",
        "movement style settings button")

    replace_once(root, "src/TouchUI.c",
        "\tTouchCtrls_UpdateScale(s);\n"
        "}\n\n"
        "static void TouchCtrlsScreen_Layout(void* screen) {\n",
        "\tTouchCtrls_UpdateScale(s);\n"
        "\tTouchCtrls_UpdateStyle(s);\n"
        "}\n\n"
        "static void TouchCtrlsScreen_Layout(void* screen) {\n",
        "refresh movement style label")

    replace_once(root, "src/TouchUI.c",
        "\tMenu_AddButtons(s,  s->btns,     195, touchCtrls_btns,     4);\n"
        "\tMenu_AddButtons(s,  s->btns + 4, 400, touchCtrls_btns + 4, 1);\n",
        "\tMenu_AddButtons(s,  s->btns,     195, touchCtrls_btns,     4);\n"
        "\tMenu_AddButtons(s,  s->btns + 4, 400, touchCtrls_btns + 4, 2);\n",
        "construct movement style settings button")

    replace_once(root, "src/TouchUI.c",
        "#define TOUCH_EXTRA_BTNS 2\n"
        "#define TOUCH_MAX_BTNS (ONSCREEN_MAX_BTNS + TOUCH_EXTRA_BTNS + 1)\n",
        "#define TOUCH_EXTRA_BTNS 2\n"
        "#define TOUCH_DPAD_BTNS 4\n"
        "#define TOUCH_MAX_BTNS (ONSCREEN_MAX_BTNS + TOUCH_EXTRA_BTNS + 1)\n",
        "D-pad button count")

    replace_once(root, "src/TouchUI.c",
        "\tstruct ThumbstickWidget thumbstick;\n"
        "\tstruct ButtonWidget onscreen[ONSCREEN_MAX_BTNS];\n"
        "\tstruct ButtonWidget btns[TOUCH_EXTRA_BTNS], more;\n"
        "} TouchScreen;\n\n"
        "static struct Widget* touch_widgets[ONSCREEN_MAX_BTNS + TOUCH_EXTRA_BTNS + 2] = {\n"
        "\tNULL,NULL,NULL,NULL, NULL,NULL,NULL,NULL, NULL,NULL,NULL,NULL, NULL,\n"
        "\tNULL,NULL, (struct Widget*)&TouchScreen.thumbstick, (struct Widget*)&TouchScreen.more\n"
        "};\n"
        "#define TOUCH_MAX_VERTICES (THUMBSTICKWIDGET_MAX + TOUCH_MAX_BTNS * BUTTONWIDGET_MAX)\n",
        "\tstruct ThumbstickWidget thumbstick;\n"
        "\tstruct ButtonWidget dpad[TOUCH_DPAD_BTNS];\n"
        "\tstruct ButtonWidget onscreen[ONSCREEN_MAX_BTNS];\n"
        "\tstruct ButtonWidget btns[TOUCH_EXTRA_BTNS], more;\n"
        "} TouchScreen;\n\n"
        "#define TOUCH_WIDGETS_COUNT (ONSCREEN_MAX_BTNS + TOUCH_EXTRA_BTNS + TOUCH_DPAD_BTNS + 2)\n"
        "static struct Widget* touch_widgets[TOUCH_WIDGETS_COUNT];\n"
        "#define TOUCH_MAX_VERTICES (THUMBSTICKWIDGET_MAX + (TOUCH_MAX_BTNS + TOUCH_DPAD_BTNS) * BUTTONWIDGET_MAX)\n",
        "D-pad widgets and vertex capacity")

    replace_once(root, "src/TouchUI.c",
        "static struct TouchButtonDesc normDescs[1] = {\n"
        "\t{ \"\\x1E\", BIND_JUMP,     50,  10, TouchScreen_BindClick }\n"
        "};\n",
        "static struct TouchButtonDesc normDescs[1] = {\n"
        "\t{ \"\\x1E\", BIND_JUMP,     50,  10, TouchScreen_BindClick }\n"
        "};\n"
        "static struct TouchButtonDesc dpadDescs[TOUCH_DPAD_BTNS] = {\n"
        "\t{ \"^\", BIND_FORWARD, 0, 0, TouchScreen_BindClick },\n"
        "\t{ \"<\", BIND_LEFT,    0, 0, TouchScreen_BindClick },\n"
        "\t{ \">\", BIND_RIGHT,   0, 0, TouchScreen_BindClick },\n"
        "\t{ \"v\", BIND_BACK,    0, 0, TouchScreen_BindClick }\n"
        "};\n",
        "D-pad direction descriptors")

    replace_once(root, "src/TouchUI.c",
        "\tint i, j;\n"
        "\tfor (i = 0; i < ONSCREEN_MAX_BTNS + TOUCH_EXTRA_BTNS; i++) s->widgets[i] = NULL;\n",
        "\tint i, j;\n"
        "\tint dpadBase = ONSCREEN_MAX_BTNS + TOUCH_EXTRA_BTNS;\n"
        "\tfor (i = 0; i < TOUCH_WIDGETS_COUNT; i++) s->widgets[i] = NULL;\n",
        "reset touch widget pointer array")

    replace_once(root, "src/TouchUI.c",
        "\tfor (i = 0; i < s->numBtns; i++) \n"
        "\t{\n"
        "\t\ts->widgets[i + ONSCREEN_MAX_BTNS] = (struct Widget*)&s->btns[i];\n"
        "\t\tButtonWidget_Init(&s->btns[i], 60, descs[i].OnClick);\n"
        "\t\ts->btns[i].color = TOUCHSCREEN_BTN_COLOR;\n"
        "\t\ts->btns[i].meta.ptr = &descs[i];\n"
        "\t}\n"
        "}\n",
        "\tfor (i = 0; i < s->numBtns; i++) \n"
        "\t{\n"
        "\t\ts->widgets[i + ONSCREEN_MAX_BTNS] = (struct Widget*)&s->btns[i];\n"
        "\t\tButtonWidget_Init(&s->btns[i], 60, descs[i].OnClick);\n"
        "\t\ts->btns[i].color = TOUCHSCREEN_BTN_COLOR;\n"
        "\t\ts->btns[i].meta.ptr = &descs[i];\n"
        "\t}\n\n"
        "\tfor (i = 0; i < TOUCH_DPAD_BTNS; i++) {\n"
        "\t\tif (!TouchScreen_UsesDpad()) continue;\n"
        "\t\tButtonWidget_Init(&s->dpad[i], 60, TouchScreen_BindClick);\n"
        "\t\ts->dpad[i].color = TOUCHSCREEN_BTN_COLOR;\n"
        "\t\ts->dpad[i].meta.ptr = &dpadDescs[i];\n"
        "\t\ts->widgets[dpadBase + i] = (struct Widget*)&s->dpad[i];\n"
        "\t}\n"
        "\ts->widgets[dpadBase + TOUCH_DPAD_BTNS] = TouchScreen_UsesDpad() ?\n"
        "\t\t\tNULL : (struct Widget*)&s->thumbstick;\n"
        "\ts->widgets[dpadBase + TOUCH_DPAD_BTNS + 1] = (struct Widget*)&s->more;\n"
        "}\n",
        "configure D-pad or thumbstick widgets")

    replace_once(root, "src/TouchUI.c",
        "\tfor (i = 0; i < s->numBtns; i++)\n"
        "\t{\n"
        "\t\tdesc = (struct TouchButtonDesc*)s->btns[i].meta.ptr;\n"
        "\t\tButtonWidget_SetConst(&s->btns[i], desc->text, &s->font);\n"
        "\t}\n"
        "\tButtonWidget_SetConst(&s->more, \"...\", &s->font);\n",
        "\tfor (i = 0; i < s->numBtns; i++)\n"
        "\t{\n"
        "\t\tdesc = (struct TouchButtonDesc*)s->btns[i].meta.ptr;\n"
        "\t\tButtonWidget_SetConst(&s->btns[i], desc->text, &s->font);\n"
        "\t}\n"
        "\tif (TouchScreen_UsesDpad()) {\n"
        "\t\tfor (i = 0; i < TOUCH_DPAD_BTNS; i++) {\n"
        "\t\t\tButtonWidget_SetConst(&s->dpad[i], dpadDescs[i].text, &s->font);\n"
        "\t\t}\n"
        "\t}\n"
        "\tButtonWidget_SetConst(&s->more, \"...\", &s->font);\n",
        "set D-pad labels")

    replace_once(root, "src/TouchUI.c",
        "\tfor (i = 0; i < s->numBtns; i++) \n"
        "\t{\n"
        "\t\tif (w == (struct Widget*)&s->btns[i]) return TOUCH_TYPE_GUI | TOUCH_TYPE_CAMERA;\n"
        "\t}\n"
        "\treturn TOUCH_TYPE_GUI;\n",
        "\tfor (i = 0; i < s->numBtns; i++) \n"
        "\t{\n"
        "\t\tif (w == (struct Widget*)&s->btns[i]) return TOUCH_TYPE_GUI | TOUCH_TYPE_CAMERA;\n"
        "\t}\n"
        "\tfor (i = 0; i < TOUCH_DPAD_BTNS; i++) {\n"
        "\t\tif (w == (struct Widget*)&s->dpad[i]) return TOUCH_TYPE_GUI;\n"
        "\t}\n"
        "\treturn TOUCH_TYPE_GUI;\n",
        "keep D-pad touches out of block targeting")

    replace_once(root, "src/TouchUI.c",
        "\tfor (i = 0; i < s->numBtns; i++) \n"
        "\t{\n"
        "\t\tif (!(s->btns[i].active & id)) continue;\n"
        " \t\tdesc = (struct TouchButtonDesc*)s->btns[i].meta.ptr;\n\n"
        "\t\tif (desc->bind) {\n"
        "\t\t\tBind_OnReleased[desc->bind](0, &TouchDevice);\n"
        "\t\t}\n"
        "\t\ts->btns[i].active &= ~id;\n"
        "\t\treturn;\n"
        "\t}\n"
        "}\n",
        "\tfor (i = 0; i < s->numBtns; i++) \n"
        "\t{\n"
        "\t\tif (!(s->btns[i].active & id)) continue;\n"
        " \t\tdesc = (struct TouchButtonDesc*)s->btns[i].meta.ptr;\n\n"
        "\t\tif (desc->bind) {\n"
        "\t\t\tBind_OnReleased[desc->bind](0, &TouchDevice);\n"
        "\t\t}\n"
        "\t\ts->btns[i].active &= ~id;\n"
        "\t\treturn;\n"
        "\t}\n"
        "\tfor (i = 0; i < TOUCH_DPAD_BTNS; i++) {\n"
        "\t\tif (!(s->dpad[i].active & id)) continue;\n"
        "\t\tdesc = &dpadDescs[i];\n"
        "\t\tif (Bind_OnReleased[desc->bind]) Bind_OnReleased[desc->bind](0, &TouchDevice);\n"
        "\t\ts->dpad[i].active &= ~id;\n"
        "\t\treturn;\n"
        "\t}\n"
        "}\n",
        "release D-pad movement on finger lift")

    replace_once(root, "src/TouchUI.c",
        "\tWidget_SetLocation(&s->thumbstick, ANCHOR_MIN, ANCHOR_MAX, 30, 5);\n"
        "\ts->thumbstick.yOffset += height;\n"
        "\ts->thumbstick.scale = scale;\n"
        "\tWidget_Layout(&s->thumbstick);\n"
        "}\n\n"
        "static void TouchScreen_GetMovement(struct LocalPlayer* p, float* xMoving, float* zMoving) {\n"
        "\tThumbstickWidget_GetMovement(&TouchScreen.thumbstick, xMoving, zMoving);\n"
        "}\n",
        "\tif (TouchScreen_UsesDpad()) {\n"
        "\t\tstatic const int dpadX[TOUCH_DPAD_BTNS] = { 90, 30, 150, 90 };\n"
        "\t\tstatic const int dpadY[TOUCH_DPAD_BTNS] = { 130, 70, 70, 10 };\n"
        "\t\tfor (i = 0; i < TOUCH_DPAD_BTNS; i++) {\n"
        "\t\t\tWidget_SetLocation(&s->dpad[i], ANCHOR_MIN, ANCHOR_MAX, dpadX[i], dpadY[i]);\n"
        "\t\t\ts->dpad[i].yOffset += height;\n"
        "\t\t\ts->dpad[i].minWidth  = Display_ScaleX(60 * scale);\n"
        "\t\t\ts->dpad[i].minHeight = Display_ScaleY(60 * scale);\n"
        "\t\t\tWidget_Layout(&s->dpad[i]);\n"
        "\t\t}\n"
        "\t} else {\n"
        "\t\tWidget_SetLocation(&s->thumbstick, ANCHOR_MIN, ANCHOR_MAX, 30, 5);\n"
        "\t\ts->thumbstick.yOffset += height;\n"
        "\t\ts->thumbstick.scale = scale;\n"
        "\t\tWidget_Layout(&s->thumbstick);\n"
        "\t}\n"
        "}\n\n"
        "static void TouchScreen_GetMovement(struct LocalPlayer* p, float* xMoving, float* zMoving) {\n"
        "\tif (TouchScreen_UsesDpad()) return;\n"
        "\tThumbstickWidget_GetMovement(&TouchScreen.thumbstick, xMoving, zMoving);\n"
        "}\n",
        "layout D-pad or circular thumbstick")

    replace_once(root, "src/TouchUI.c",
        "\tTouchScreen_InitButtons(s);\n"
        "\tButtonWidget_Init(&s->more, 40, TouchScreen_MoreClick);\n"
        "\ts->more.color = TOUCHSCREEN_BTN_COLOR;\n"
        "\tThumbstickWidget_Init(&s->thumbstick);\n",
        "\tButtonWidget_Init(&s->more, 40, TouchScreen_MoreClick);\n"
        "\ts->more.color = TOUCHSCREEN_BTN_COLOR;\n"
        "\tThumbstickWidget_Init(&s->thumbstick);\n"
        "\tTouchScreen_InitButtons(s);\n",
        "initialise touch controls in safe order")

    manifest = root / "misc/android/app/src/main/AndroidManifest.xml"
    data = manifest.read_text(encoding="utf-8")
    pairs = [
        ('package="com.classicube.android.client"', 'package="net.classicube.mcpecontrols"'),
        ('android:authorities="com.classicube.android.client.provider"', 'android:authorities="net.classicube.mcpecontrols.provider"'),
        ('android:label="ClassiCube"', 'android:label="ClassiCube MCPE Controls"'),
        ('android:versionName="1.4.0"', 'android:versionName="1.4.0-mcpe-controls"'),
    ]
    for old, new in pairs:
        count = data.count(old)
        if count != (2 if old == 'android:label="ClassiCube"' else 1):
            raise SystemExit(f"AndroidManifest.xml: unexpected number of {old!r} entries ({count})")
        data = data.replace(old, new)
    manifest.write_text(data, encoding="utf-8", newline="\n")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: patch_classicube.py <ClassiCube-source-directory>")
    root = Path(sys.argv[1]).resolve()
    if not (root / "src" / "TouchUI.c").is_file():
        raise SystemExit(f"Not a ClassiCube source tree: {root}")
    apply(root)
    print("Applied MCPE D-pad, circle joystick option and screen-position block picking.")

if __name__ == "__main__":
    main()
