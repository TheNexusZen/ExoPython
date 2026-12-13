import base64, hashlib, marshal, zlib
import re
import gzip
import os
import struct
import sys
from dataclasses import asdict
from . import _state, types_ext
from .binary import BinaryReader, rgba_to_hex
from .constants import DynamicType, TILE_IDS, OBJECT_PROPERTIES
from .errors import (
    WrongMagicError,
    InvalidObjectPropertyError,
    InvalidActionTypeError,
)
from .exolvl import types as p
from .exolvl.types._schema import ACTION_TYPE_FIELDS
from .types_ext import (
    AuthorReplay, Brush, LegacyTileLayers, LocalLevel, Pattern, Prefab, TerrainCopyStyle,
)

_ID_TO_TILE = {v: k for k, v in TILE_IDS.items()}
_ID_TO_PROP = {pid: (name, ptype) for name, (pid, ptype) in OBJECT_PROPERTIES.items()}

KEYS_FILE = os.path.expanduser("~/.exopy_keys.txt")


def _check_owner_key(level_uuid: str, expected_hash_hex: str) -> bool:
    if not expected_hash_hex or not os.path.exists(KEYS_FILE):
        return False
    with open(KEYS_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if "=" in line:
                k, v = line.strip().split("=", 1)
                if k.strip() == level_uuid:
                    h = hashlib.sha256(v.strip().encode("utf-8")).digest()[:8].hex()
                    if h == expected_hash_hex:
                        return True
    return False


def _pack_obfuscated_py(code: str, seed: str) -> str:
    bc = marshal.dumps(compile(code, "<exopy>", "exec"))
    key = hashlib.sha256(seed.encode("utf-8")).digest()[:16]
    raw = zlib.compress(bc, 9)
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    blob = base64.b85encode(xored).decode("ascii")
    k_hex = key.hex()
    return (
        "# ExoPy Protected Bytecode\n"
        "import base64 as _b, marshal as _m, zlib as _z\n"
        f"_k=bytes.fromhex('{k_hex}')\n"
        f"_d=_b.b85decode(b'{blob}')\n"
        "exec(_m.loads(_z.decompress(bytes(x^_k[i%len(_k)] for i,x in enumerate(_d)))))\n"
    )


def read_exopy_meta(data: bytes):
    if len(data) >= 12 and data.endswith(b"YPXE"):
        body_len = struct.unpack("<H", data[-6:-4])[0]
        start = len(data) - 6 - body_len
        if start >= 0 and data[start : start + 4] == b"EXPY":
            flags = data[start + 4]
            wm_len = data[start + 5]
            wm = data[start + 6 : start + 6 + wm_len].decode("utf-8", errors="replace")
            kh = ""
            if flags & 0x08:
                kh_start = start + 6 + wm_len
                kh = data[kh_start : kh_start + 8].hex()
            return {
                "source": "footer",
                "compiled_by_exopy": bool(flags & 0x01),
                "decompiled_by_exopy": bool(flags & 0x02),
                "obfuscated": bool(flags & 0x04),
                "watermark": wm,
                "key_hash": kh,
            }, data[:start]
    return None, data


def _safe_ident(name: str, fallback: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_]", "_", name.strip()).strip("_").lower()
    if not s or s[0].isdigit():
        return fallback
    return s


def _try_box(corners):
    if len(corners) != 1 or len(corners[0]) != 4:
        return None
    xs = sorted(set(round(p[0], 3) for p in corners[0]))
    ys = sorted(set(round(p[1], 3) for p in corners[0]))
    if len(xs) == 2 and len(ys) == 2 and abs(xs[0] + xs[1]) < 1e-2 and abs(ys[0] + ys[1]) < 1e-2:
        return (round(xs[1] - xs[0], 3), round(ys[1] - ys[0], 3))
    return None


def _read_prop(r: BinaryReader):
    pid = r.i32()
    if pid not in _ID_TO_PROP:
        raise InvalidObjectPropertyError(pid)
    name, ptype = _ID_TO_PROP[pid]
    if ptype == "color":
        return name, rgba_to_hex(r.color())
    if ptype == "i32":
        return name, r.i32()
    if ptype == "f32":
        return name, r.f32()
    if ptype == "bool":
        return name, r.bool()
    if ptype == "vec2":
        return name, r.vec2()
    if ptype == "str":
        return name, r.string()
    if ptype == "vi32":
        return name, r.vec(r.i32)
    if ptype == "tcorners":
        return name, r.vec(lambda: r.vec(r.vec2))
    raise InvalidObjectPropertyError(ptype)


def _nova_dict(value: p.NovaValue) -> dict:
    return {
        "dt": value.dynamic_type.value,
        "b": value.bool_value,
        "i": value.int_value,
        "f": round(value.float_value, 4),
        "s": value.string_value,
        "c": (value.color_value.r, value.color_value.g, value.color_value.b, value.color_value.a),
        "v": (round(value.vector_value.x, 4), round(value.vector_value.y, 4)),
        "il": None if value.int_list_value is None else list(value.int_list_value),
        "sub": None if value.sub_values is None else [_nova_dict(v) for v in value.sub_values],
        "u5": value.unknown5,
        "u6": value.unknown6,
    }


def _fmt_nova(nv: dict, nested: bool = False) -> str:
    dt = nv["dt"]
    if dt == DynamicType.BoolConstant:
        return f"exovar.NovaValue.bool({nv['b']!r})" if nested else repr(nv["b"])
    if dt == DynamicType.IntConstant:
        return f"exovar.NovaValue.int({nv['i']!r})" if nested else repr(nv["i"])
    if dt == DynamicType.FloatConstant:
        return f"exovar.NovaValue.float({nv['f']!r})" if nested else repr(nv["f"])
    if dt == DynamicType.StringConstant:
        text = nv["s"] or ""
        return f"exovar.NovaValue.string({text!r})" if nested else repr(text)
    if dt == DynamicType.ColorConstant:
        color = rgba_to_hex(nv["c"])
        return f"exovar.NovaValue.color({color!r})" if nested else repr(color)
    if dt == DynamicType.VectorConstant:
        return f"exovar.NovaValue.vector({nv['v']!r})" if nested else repr(nv["v"])
    if dt == DynamicType.ObjectSetConstant:
        items = nv["il"] or []
        return (
            f"exovar.NovaValue.object_set({items!r})"
            if nested
            else f"exovar.object_set({items!r})"
        )
    if dt in (DynamicType.EasingConstant, DynamicType.TransitionConstant):
        if nested:
            factory = "easing" if dt == DynamicType.EasingConstant else "transition"
            return f"exovar.NovaValue.{factory}({nv['i']!r})"
        return repr(nv["i"])

    kw = []
    if nv["b"]:
        kw.append(f"bool_value={nv['b']!r}")
    if nv["i"]:
        kw.append(f"int_value={nv['i']!r}")
    if nv["f"]:
        kw.append(f"float_value={nv['f']!r}")
    if nv["s"] is not None:
        kw.append(f"string_value={nv['s']!r}")
    if any(abs(x) > 1e-6 for x in nv["c"]):
        kw.append(f"color_value={rgba_to_hex(nv['c'])!r}")
    if nv["v"] != (0.0, 0.0):
        kw.append(f"vector_value={nv['v']!r}")
    if nv["il"] is not None:
        kw.append(f"int_list_value={nv['il']!r}")
    if nv["sub"] is not None:
        subs = ", ".join(_fmt_nova(s, nested=True) for s in nv["sub"])
        kw.append(f"sub_values=[{subs}]")
    if nv.get("u5", b"\x00") != b"\x00":
        kw.append(f"unknown5={nv['u5']!r}")
    if nv.get("u6", b"\x00\x00\x00\x00") != b"\x00\x00\x00\x00":
        kw.append(f"unknown6={nv['u6']!r}")
    args = f"{dt}, " + ", ".join(kw) if kw else str(dt)
    return f"exovar.value({args})"


def _action_dict(action: p.Action) -> dict:
    tag = action.action_type.tag
    fields = action.action_type.fields
    data = {"aid": tag, "closed": action.closed, "wait": action.wait}
    if tag == 0:
        data["actions"] = [_action_dict(a) for a in fields["actions"]]
        data["count"] = _nova_dict(fields["count"])
    elif tag == 1:
        data["actions"] = [_action_dict(a) for a in fields["actions"]]
        data["condition"] = _nova_dict(fields["condition"])
    elif tag == 2:
        data["if_actions"] = [_action_dict(a) for a in fields["if_actions"]]
        data["else_actions"] = [_action_dict(a) for a in fields["else_actions"]]
        data["condition"] = _nova_dict(fields["condition"])
    elif tag == 9:
        data["var_id"] = fields["variable"]
        data["value"] = None if fields["value"] is None else _nova_dict(fields["value"])
    elif tag == 10:
        data["var_id"] = fields["variable"]
    elif tag == 47:
        function = fields["function"]
        data["fn_id"] = function.id
        data["params"] = [
            (param.parameter_id.value, _nova_dict(param.value))
            for param in function.parameters
        ]
    elif tag == 48:
        data["var_id"] = fields["variable"]
        data["value"] = None if fields["value"] is None else _nova_dict(fields["value"])
        data["duration"] = _nova_dict(fields["duration"])
        data["easing"] = _nova_dict(fields["easing"])
    elif tag == 49:
        data["actions"] = [_action_dict(a) for a in fields["actions"]]
        data["target"] = _nova_dict(fields["target_objects"])
    else:
        data["fields"] = [
            _nova_dict(fields[name]) for name, _kind in ACTION_TYPE_FIELDS[tag][1]
        ]
    return data


def _emit_actions(acts, target_var: str, indent: str = "", fn_lookup: dict = None) -> list:
    fn_lookup = fn_lookup or {}
    lines = []
    for a in acts:
        aid, wait = a["aid"], a["wait"]
        if aid == 0:
            lines.append(f"{indent}_rep = exoscript.block()")
            lines.extend(_emit_actions(a["actions"], "_rep", indent, fn_lookup))
            lines.append(f"{indent}{target_var}.repeat({_fmt_nova(a['count'])}, _rep, wait={wait!r})")
        elif aid == 1:
            lines.append(f"{indent}_whl = exoscript.block()")
            lines.extend(_emit_actions(a["actions"], "_whl", indent, fn_lookup))
            lines.append(f"{indent}{target_var}.repeat_while({_fmt_nova(a['condition'])}, _whl, wait={wait!r})")
        elif aid == 2:
            lines.append(f"{indent}_if = exoscript.block()")
            lines.extend(_emit_actions(a["if_actions"], "_if", indent, fn_lookup))
            lines.append(f"{indent}_el = exoscript.block()")
            lines.extend(_emit_actions(a["else_actions"], "_el", indent, fn_lookup))
            lines.append(f"{indent}{target_var}.if_else({_fmt_nova(a['condition'])}, _if, _el, wait={wait!r})")
        elif aid == 3:
            lines.append(f"{indent}{target_var}.wait({_fmt_nova(a['fields'][0])})")
        elif aid == 4:
            lines.append(f"{indent}{target_var}.wait_frames({_fmt_nova(a['fields'][0])})")
        elif aid == 5:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.move({f[0]}, {f[1]}, is_global={f[2]}, duration={f[3]}, easing={f[4]}, wait={wait!r})")
        elif aid == 6:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.scale({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 7:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.rotate({f[0]}, {f[1]}, shortest_path={f[2]}, is_global={f[3]}, duration={f[4]}, easing={f[5]}, wait={wait!r})")
        elif aid == 8:
            f = [_fmt_nova(x) for x in a["fields"]]
            if len(f) >= 7:
                lines.append(f"{indent}{target_var}.rotate_around({f[0]}, {f[1]}, {f[2]}, is_global={f[3]}, rotate_target={f[4]}, duration={f[5]}, easing={f[6]}, wait={wait!r})")
            else:
                lines.append(f"{indent}{target_var}.rotate_around({f[0]}, {f[1]}, {f[2]}, rotate_target={f[3]}, duration={f[4]}, easing={f[5]}, wait={wait!r})")
        elif aid == 9:
            val_s = _fmt_nova(a["value"]) if a["value"] is not None else "None"
            lines.append(f"{indent}{target_var}.set_var({a['var_id']}, {val_s})")
        elif aid == 10:
            lines.append(f"{indent}{target_var}.reset_var({a['var_id']})")
        elif aid == 11:
            lines.append(f"{indent}{target_var}.reset_object({_fmt_nova(a['fields'][0])})")
        elif aid == 12:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.set_color({f[0]}, {f[1]}, channel={f[2]}, duration={f[3]}, easing={f[4]}, wait={wait!r})")
        elif aid == 13:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.set_transparency({f[0]}, {f[1]}, channel={f[2]}, duration={f[3]}, easing={f[4]}, wait={wait!r})")
        elif aid == 14:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.set_secondary_color({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 15:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.set_secondary_transparency({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 16:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.set_border_color({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 17:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.set_border_transparency({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 18:
            lines.append(f"{indent}{target_var}.set_sprite({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 19:
            lines.append(f"{indent}{target_var}.set_text({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 20:
            lines.append(f"{indent}{target_var}.set_enabled({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 21:
            lines.append(f"{indent}{target_var}.activate({_fmt_nova(a['fields'][0])})")
        elif aid == 22:
            lines.append(f"{indent}{target_var}.deactivate({_fmt_nova(a['fields'][0])})")
        elif aid == 23:
            lines.append(f"{indent}{target_var}.damage({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 24:
            lines.append(f"{indent}{target_var}.kill({_fmt_nova(a['fields'][0])})")
        elif aid == 25:
            lines.append(f"{indent}{target_var}.game_finish()")
        elif aid == 26:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.camera_pan({f[0]}, duration={f[1]}, easing={f[2]}, wait={wait!r})")
        elif aid == 27:
            lines.append(f"{indent}{target_var}.camera_follow_player()")
        elif aid == 28:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.camera_zoom({f[0]}, duration={f[1]}, easing={f[2]}, wait={wait!r})")
        elif aid == 29:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.camera_zoom_reset(duration={f[0]}, easing={f[1]}, wait={wait!r})")
        elif aid == 30:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.camera_offset({f[0]}, duration={f[1]}, easing={f[2]}, wait={wait!r})")
        elif aid == 31:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.camera_offset_reset(duration={f[0]}, easing={f[1]}, wait={wait!r})")
        elif aid == 32:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.camera_shake({f[0]}, {f[1]}, {f[2]}, {f[3]}, {f[4]}, wait={wait!r})")
        elif aid == 33:
            f = [_fmt_nova(x) for x in a["fields"]]
            if len(f) >= 5:
                lines.append(f"{indent}{target_var}.play_sound({f[0]}, volume={f[1]}, pitch={f[2]}, looping={f[3]}, fade_in={f[4]})")
            else:
                lines.append(f"{indent}{target_var}.play_sound({f[0]}, volume={f[1]}, pitch={f[2]})")
        elif aid == 34:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.play_music({f[0]}, volume={f[1]}, pitch={f[2]})")
        elif aid == 35:
            lines.append(f"{indent}{target_var}.set_direction({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 36:
            lines.append(f"{indent}{target_var}.set_gravity({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 37:
            lines.append(f"{indent}{target_var}.set_velocity({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])})")
        elif aid == 38:
            lines.append(f"{indent}{target_var}.set_cinematic({_fmt_nova(a['fields'][0])})")
        elif aid == 39:
            lines.append(f"{indent}{target_var}.set_input_enabled({_fmt_nova(a['fields'][0])})")
        elif aid == 40:
            lines.append(f"{indent}{target_var}.set_timer_enabled({_fmt_nova(a['fields'][0])})")
        elif aid == 41:
            lines.append(f"{indent}{target_var}.game_text({_fmt_nova(a['fields'][0])}, {_fmt_nova(a['fields'][1])}, wait={wait!r})")
        elif aid == 42:
            f = [_fmt_nova(x) for x in a["fields"]]
            if len(f) >= 4:
                lines.append(f"{indent}{target_var}.dialogue_show({f[0]}, {f[1]}, {f[2]}, duration={f[3]}, wait={wait!r})")
            else:
                lines.append(f"{indent}{target_var}.dialogue_show({f[0]}, {f[1]}, {f[2]}, wait={wait!r})")
        elif aid == 43:
            lines.append(f"{indent}{target_var}.stop_script({_fmt_nova(a['fields'][0])})")
        elif aid == 44:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.transition_in({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 45:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.transition_out({f[0]}, {f[1]}, duration={f[2]}, easing={f[3]}, wait={wait!r})")
        elif aid == 46:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.time_scale({f[0]}, duration={f[1]}, easing={f[2]}, wait={wait!r})")
        elif aid == 47:
            fn_info = fn_lookup.get(a["fn_id"])
            param_map = dict(a["params"])
            if fn_info and set(param_map.keys()) == set(fn_info["param_ids"]):
                ordered_args = ", ".join(_fmt_nova(param_map[pid]) for pid in fn_info["param_ids"])
                sep = ", " if ordered_args else ""
                lines.append(f"{indent}{target_var}.call({fn_info['var']}{sep}{ordered_args}, wait={wait!r})")
            else:
                p_str = ", ".join(f"({pid}, {_fmt_nova(v)})" for pid, v in a["params"])
                lines.append(f"{indent}{target_var}.call_id({a['fn_id']}, [{p_str}], wait={wait!r})")
        elif aid == 48:
            val_s = _fmt_nova(a["value"]) if a["value"] is not None else "None"
            lines.append(f"{indent}{target_var}.set_var_over_time({a['var_id']}, {val_s}, duration={_fmt_nova(a['duration'])}, easing={_fmt_nova(a['easing'])}, wait={wait!r})")
        elif aid == 49:
            lines.append(f"{indent}_fe = exoscript.block()")
            lines.extend(_emit_actions(a["actions"], "_fe", indent, fn_lookup))
            lines.append(f"{indent}{target_var}.repeat_for_each({_fmt_nova(a['target'])}, _fe, wait={wait!r})")
        elif aid == 50:
            lines.append(f"{indent}{target_var}.stop_sound({_fmt_nova(a['fields'][0])}, fade_out={_fmt_nova(a['fields'][1])})")
        elif aid == 51:
            lines.append(f"{indent}{target_var}.play_particles({_fmt_nova(a['fields'][0])})")
        elif aid == 52:
            lines.append(f"{indent}{target_var}.stop_particles({_fmt_nova(a['fields'][0])}, clear={_fmt_nova(a['fields'][1])})")
        elif aid == 53:
            f = [_fmt_nova(x) for x in a["fields"]]
            lines.append(f"{indent}{target_var}.create_object({f[0]}, position={f[1]}, foreground={f[2]})")
        elif aid == 54:
            lines.append(f"{indent}{target_var}.delete_object({_fmt_nova(a['fields'][0])})")
        elif aid == 55:
            lines.append(f"{indent}{target_var}.set_world_gravity({_fmt_nova(a['fields'][0])})")
        elif aid == 56:
            lines.append(f"{indent}{target_var}.run_script({_fmt_nova(a['fields'][0])})")
        elif "fields" in a:
            f = ", ".join(_fmt_nova(x) for x in a["fields"])
            lines.append(f"{indent}{target_var}.raw_action({aid}{', ' + f if f else ''}, wait={wait!r})")
    return lines


def _var_dict(value, is_param: bool = False) -> dict:
    if is_param:
        return {
            "id": value.parameter_id.value,
            "name": value.name,
            "stype": value.static_type.value,
            "init": _nova_dict(value.default_value),
            "u4": b"\x00\x00\x00\x00",
        }
    return {
        "id": value.variable_id.value,
        "name": value.name,
        "stype": value.static_type.value,
        "init": _nova_dict(value.initial_value),
        "u4": value.unknown4,
    }


def _script_dict(script: p.NovaScript) -> dict:
    return {
        "id": script.script_id.value,
        "name": script.script_name,
        "is_fn": script.is_function,
        "act_cnt": script.activation_count,
        "cond": _nova_dict(script.condition),
        "activators": [
            (activator.activator_type, [_nova_dict(v) for v in activator.parameters])
            for activator in script.activation_list
        ],
        "params": [_var_dict(param, is_param=True) for param in script.parameters],
        "vars": [_var_dict(var) for var in script.variables],
        "actions": [_action_dict(action) for action in script.actions],
    }


def _terrain_style_from_port(level_data: p.LevelData) -> TerrainCopyStyle:
    return TerrainCopyStyle(
        unknown1=level_data.unknown1,
        pattern_id=level_data.custom_terrain_pattern_id.value,
        pattern_tiling=(
            round(level_data.custom_terrain_pattern_tiling.x, 4),
            round(level_data.custom_terrain_pattern_tiling.y, 4),
        ),
        pattern_offset=(
            round(level_data.custom_terrain_pattern_offset.x, 4),
            round(level_data.custom_terrain_pattern_offset.y, 4),
        ),
        color=(
            level_data.custom_terrain_color.r,
            level_data.custom_terrain_color.g,
            level_data.custom_terrain_color.b,
            level_data.custom_terrain_color.a,
        ),
        secondary_color=(
            level_data.custom_terrain_secondary_color.r,
            level_data.custom_terrain_secondary_color.g,
            level_data.custom_terrain_secondary_color.b,
            level_data.custom_terrain_secondary_color.a,
        ),
        blend_mode=level_data.custom_terrain_blend_mode,
        border_color=(
            level_data.custom_terrain_border_color.r,
            level_data.custom_terrain_border_color.g,
            level_data.custom_terrain_border_color.b,
            level_data.custom_terrain_border_color.a,
        ),
        border_thickness=round(level_data.custom_terrain_border_thickness, 4),
        border_corner_radius=round(level_data.custom_terrain_border_corner_radius, 4),
        round_reflex_angles=level_data.custom_terrain_round_reflex_angles,
        round_collider=level_data.custom_terrain_round_collider,
        friction=round(level_data.custom_terrain_friction, 4),
    )


def inspect_level(filepath: str) -> dict:
    with open(filepath, "rb") as f:
        raw = f.read()

    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    exopy_meta, data = read_exopy_meta(data)
    exolvl = p.Exolvl.read(BinaryReader(data))
    local = exolvl.local_level
    level = exolvl.level_data

    objects = []
    for obj in level.objects:
        props = dict(types_ext.from_port_props(obj.properties))
        if obj.tag == "__EXOPY_META__" and props.get("Text", "").startswith("EXOPY|"):
            continue
        objects.append({
            "entity_id": obj.entity_id.value,
            "tile_id": obj.tile_id.value,
            "tile_name": _ID_TO_TILE.get(obj.tile_id.value, str(obj.tile_id.value)),
            "prefab_entity_id": obj.prefab_entity_id.value,
            "prefab_id": obj.prefab_id.value,
            "position": [round(obj.position.x, 4), round(obj.position.y, 4)],
            "scale": [round(obj.scale.x, 4), round(obj.scale.y, 4)],
            "rotation": round(obj.rotation, 4),
            "tag": obj.tag,
            "properties": props,
            "in_layer": obj.in_layer.value,
            "in_group": obj.in_group,
            "group_members": list(obj.group_members),
        })

    layers = [{
        "layer_id": layer.layer_id.value,
        "layer_name": layer.layer_name,
        "selected": layer.selected,
        "invisible": layer.invisible,
        "locked": layer.locked,
        "foreground_type": layer.foreground_type,
        "parallax": [round(layer.parallax.x, 4), round(layer.parallax.y, 4)],
        "fixed_size": layer.fixed_size,
        "children": list(layer.children),
    } for layer in level.layers]

    prefabs = [
        {
            "prefab_id": prefab.prefab_id.value,
            "image_bytes": len(prefab.prefab_image_data.data),
            "items": [asdict(item) for item in Prefab.from_port(prefab).items],
        }
        for prefab in level.prefabs
    ]
    brushes = [asdict(Brush.from_port(brush)) for brush in level.brushes]
    patterns = [
        {
            "pattern_id": pattern.pattern_id.value,
            "frame_sizes": [len(frame.data) for frame in pattern.pattern_frames],
        }
        for pattern in level.patterns
    ]
    color_palette = (
        [rgba_to_hex((c.r, c.g, c.b, c.a)) for c in level.color_palette]
        if level.color_palette is not None
        else None
    )

    local_lvl = LocalLevel(
        serialization_version=local.serialization_version,
        level_id=str(local.level_id),
        level_version=local.level_version,
        level_name=local.level_name,
        thumbnail=local.thumbnail,
        creation_date_ticks=types_ext._datetime_to_ticks(local.creation_date),
        update_date_ticks=types_ext._datetime_to_ticks(local.update_date),
        author_time=types_ext._timedelta_to_ms(local.author_time),
        author_lap_times=[types_ext._timedelta_to_ms(t) for t in local.author_lap_times],
        silver_medal_time=types_ext._timedelta_to_ms(local.silver_medal_time),
        gold_medal_time=types_ext._timedelta_to_ms(local.gold_medal_time),
        laps=local.laps,
        private=local.private,
        nova_level=local.nova_level,
    )
    legacy_tiles = LegacyTileLayers(
        under_decoration_tiles=[t.value for t in level.under_decoration_tiles],
        background_decoration_tiles=[t.value for t in level.background_decoration_tiles],
        terrain_tiles=[t.value for t in level.terrain_tiles],
        floating_zone_tiles=[t.value for t in level.floating_zone_tiles],
        object_tiles=[t.value for t in level.object_tiles],
        foreground_decoration_tiles=[t.value for t in level.foreground_decoration_tiles],
    )
    terrain_style = asdict(_terrain_style_from_port(level))
    terrain_style["unknown1"] = list(terrain_style["unknown1"])
    replay = AuthorReplay(data=exolvl.author_replay.data)
    parsed_replay = replay.parse()

    return {
        "exopy_meta": exopy_meta,
        "local_level": asdict(local_lvl),
        "level_data": {
            "level_id": str(level.level_id),
            "level_version": level.level_version,
            "nova_level": level.nova_level,
            "legacy_tiles": asdict(legacy_tiles),
            "objects": objects,
            "layers": layers,
            "prefabs": prefabs,
            "brushes": brushes,
            "patterns": patterns,
            "color_palette": color_palette,
            "author_time": types_ext._timedelta_to_ms(level.author_time),
            "author_lap_times": [types_ext._timedelta_to_ms(t) for t in level.author_lap_times],
            "silver_medal_time": types_ext._timedelta_to_ms(level.silver_medal_time),
            "gold_medal_time": types_ext._timedelta_to_ms(level.gold_medal_time),
            "laps": level.laps,
            "center_camera": level.center_camera,
            "scripts": list(level.scripts),
            "unknown2": list(level.unknown2),
            "nova_scripts": [_script_dict(script) for script in level.nova_scripts],
            "unknown3": list(level.unknown3),
            "global_variables": [_var_dict(var) for var in level.global_variables],
            "theme": level.theme.value,
            "custom_background_color": rgba_to_hex((
                level.custom_background_color.r,
                level.custom_background_color.g,
                level.custom_background_color.b,
                level.custom_background_color.a,
            )),
            "terrain_copy_style": terrain_style,
            "default_music": level.default_music,
            "music_ids": list(level.music_ids),
            "allow_direction_change": level.allow_direction_change,
            "disable_replays": level.disable_replays,
            "disable_revive_pads": level.disable_revive_pads,
            "disable_start_animation": level.disable_start_animation,
            "enable_sensors": level.enable_sensors,
            "disable_screen_rotation": level.disable_screen_rotation,
            "gravity": [round(level.gravity.x, 4), round(level.gravity.y, 4)],
        },
        "author_replay": {
            "byte_length": len(replay.data),
            "version": parsed_replay.version,
            "total_time_ms": parsed_replay.total_time_ms,
            "frame_count": len(parsed_replay.frames),
        },
    }


def decompile(
    filepath: str,
    out_py: str = None,
    generator_mode: bool = None,
    include_meta: bool = False,
    extract_assets: bool = False,
):
    with open(filepath, "rb") as f:
        raw = f.read()

    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    exopy_meta, data = read_exopy_meta(data)
    gen = _state.generator_mode if generator_mode is None else bool(generator_mode)
    is_obf = bool(exopy_meta and exopy_meta.get("obfuscated"))
    exolvl = p.Exolvl.read(BinaryReader(data))
    local_lvl = exolvl.local_level
    level_data = exolvl.level_data
    ver = local_lvl.serialization_version
    uid = str(local_lvl.level_id)
    lver = local_lvl.level_version
    name = local_lvl.level_name
    thumb = local_lvl.thumbnail
    creation_ticks = types_ext._datetime_to_ticks(local_lvl.creation_date)
    update_ticks = types_ext._datetime_to_ticks(local_lvl.update_date)
    author_ms = types_ext._timedelta_to_ms(local_lvl.author_time)
    author_laps = [types_ext._timedelta_to_ms(t) for t in local_lvl.author_lap_times]
    silver_ms = types_ext._timedelta_to_ms(local_lvl.silver_medal_time)
    gold_ms = types_ext._timedelta_to_ms(local_lvl.gold_medal_time)
    laps = max(1, min(10, local_lvl.laps))
    private = local_lvl.private
    nova_lvl = local_lvl.nova_level

    legacy_tiles = LegacyTileLayers(
        under_decoration_tiles=[t.value for t in level_data.under_decoration_tiles],
        background_decoration_tiles=[t.value for t in level_data.background_decoration_tiles],
        terrain_tiles=[t.value for t in level_data.terrain_tiles],
        floating_zone_tiles=[t.value for t in level_data.floating_zone_tiles],
        object_tiles=[t.value for t in level_data.object_tiles],
        foreground_decoration_tiles=[t.value for t in level_data.foreground_decoration_tiles],
    )

    objects = []
    for obj in level_data.objects:
        props = dict(types_ext.from_port_props(obj.properties))
        tag = obj.tag
        if tag == "__EXOPY_META__" and "Text" in props and props["Text"].startswith("EXOPY|"):
            parts = dict(part.split("=", 1) for part in props["Text"].split("|")[1:] if "=" in part)
            exopy_meta = {
                "source": "object",
                "compiled_by_exopy": True,
                "decompiled_by_exopy": parts.get("dec") == "1",
                "obfuscated": parts.get("obf") == "1",
                "watermark": parts.get("wm", ""),
                "key_hash": parts.get("kh", ""),
            }
            if exopy_meta["obfuscated"]:
                is_obf = True
            continue
        objects.append((
            obj.entity_id.value,
            obj.tile_id.value,
            obj.prefab_entity_id.value,
            obj.prefab_id.value,
            (round(obj.position.x, 4), round(obj.position.y, 4)),
            (round(obj.scale.x, 4), round(obj.scale.y, 4)),
            round(obj.rotation, 4),
            tag,
            props,
            obj.in_layer.value,
            obj.in_group,
            list(obj.group_members),
        ))

    layers = [(
        layer.layer_id.value,
        layer.layer_name,
        layer.selected,
        layer.invisible,
        layer.locked,
        layer.foreground_type,
        (round(layer.parallax.x, 4), round(layer.parallax.y, 4)),
        layer.fixed_size,
    ) for layer in level_data.layers]

    prefabs = [Prefab.from_port(prefab) for prefab in level_data.prefabs]
    brushes = [Brush.from_port(brush) for brush in level_data.brushes]
    patterns = [Pattern.from_port(pattern) for pattern in level_data.patterns]
    color_palette = (
        [(c.r, c.g, c.b, c.a) for c in level_data.color_palette]
        if level_data.color_palette is not None
        else []
    )
    legacy_scripts = list(level_data.scripts)
    nova_scripts = [_script_dict(script) for script in level_data.nova_scripts]
    global_vars = [_var_dict(var) for var in level_data.global_variables]
    terrain_style = _terrain_style_from_port(level_data)
    author_replay = AuthorReplay(data=exolvl.author_replay.data)
    theme = level_data.theme.value.capitalize()
    gravity = (round(level_data.gravity.x, 4), round(level_data.gravity.y, 4))
    tail_note = None

    lvl_settings = {
        "uuid": uid,
        "Private": private,
        "SerializationVersion": ver,
        "LevelVersion": lver,
        "NovaLevel": nova_lvl,
        "CreationTicks": creation_ticks,
        "UpdateTicks": update_ticks,
        "_ExopyDecompiled": True,
    }
    if thumb:
        lvl_settings["Thumbnail"] = thumb
    if author_ms:
        lvl_settings["AuthorTime"] = round(author_ms / 1000.0, 3)
    if author_laps:
        lvl_settings["AuthorLapTimes"] = [round(x / 1000.0, 3) for x in author_laps]
    if silver_ms:
        lvl_settings["Silver"] = round(silver_ms / 1000.0, 3)
    if gold_ms:
        lvl_settings["Gold"] = round(gold_ms / 1000.0, 3)
    if color_palette:
        lvl_settings["ColorPalette"] = [rgba_to_hex(c) for c in color_palette]
    lvl_settings["CenterCamera"] = level_data.center_camera
    if level_data.unknown2 != b"\x00\x00\x00\x00":
        lvl_settings["_Unknown2"] = level_data.unknown2
    if level_data.unknown3 != b"\x00\x00\x00\x00":
        lvl_settings["_Unknown3"] = level_data.unknown3
    if theme == "Custom":
        lvl_settings["CustomBackgroundColor"] = rgba_to_hex((
            level_data.custom_background_color.r,
            level_data.custom_background_color.g,
            level_data.custom_background_color.b,
            level_data.custom_background_color.a,
        ))
    if not level_data.default_music and level_data.music_ids:
        lvl_settings["music"] = (
            level_data.music_ids[0] if len(level_data.music_ids) == 1 else list(level_data.music_ids)
        )
    lvl_settings["AllowDirectionChange"] = level_data.allow_direction_change
    lvl_settings["DisableReplays"] = level_data.disable_replays
    lvl_settings["DisableRevivePads"] = level_data.disable_revive_pads
    lvl_settings["DisableStartAnim"] = level_data.disable_start_animation
    lvl_settings["EnableSensors"] = level_data.enable_sensors
    lvl_settings["DisableScreenRotation"] = level_data.disable_screen_rotation

    base_name = os.path.splitext(os.path.basename(filepath))[0]
    if out_py is None:
        out_py = f"{base_name}_exopy.py"
    asset_dir = os.path.join(os.path.dirname(os.path.abspath(out_py)), f"{base_name}_assets")

    lines = [
        f"# Decompiled from {os.path.basename(filepath)} (format v{ver})",
        "import exopython as exo",
        "from exopython import scripts as exoscript",
        "from exopython import variables as exovar",
        "from exopython.types_ext import Brush, BrushGrid, BrushObject, Pattern, Prefab, RawObject, TerrainCopyStyle",
        "",
        f"Settings = {lvl_settings!r}",
        f"Level = exo.init({name!r}, {theme!r}, {laps}, {gravity!r}, Settings)",
        "",
    ]
    if tail_note:
        lines.append(f"# Note: {tail_note}")
        lines.append("")

    for lid, lname, sel, inv, lock, fg, plx, fixed in layers:
        if lid == 1:
            if lname != "Layer 1":
                lines.append(f"Level.layers[0].layer_name = {lname!r}")
            if sel or inv or lock or fixed or fg != 0 or plx != (0.0, 0.0):
                lines.append(
                    f"Level.layers[0].selected, Level.layers[0].invisible, Level.layers[0].locked, "
                    f"Level.layers[0].foreground_type, Level.layers[0].parallax, Level.layers[0].fixed_size = "
                    f"{sel!r}, {inv!r}, {lock!r}, {fg!r}, {plx!r}, {fixed!r}"
                )
            continue
        lines.append(f"layer_{lid} = exo.CreateLayer({lname!r}, foreground_type={fg}, parallax={plx})")
        if sel or inv or lock or fixed:
            lines.append(
                f"layer_{lid}.selected, layer_{lid}.invisible, layer_{lid}.locked, layer_{lid}.fixed_size = "
                f"{sel!r}, {inv!r}, {lock!r}, {fixed!r}"
            )
    if len(layers) > 1:
        lines.append("")

    if terrain_style != TerrainCopyStyle():
        lines.append(f"Level.terrain_style = {terrain_style!r}")
        lines.append("")

    # --- Patterns ---
    if patterns:
        lines.append("# --- Patterns ---")
        for pat in patterns:
            if extract_assets:
                os.makedirs(asset_dir, exist_ok=True)
                frame_exprs = []
                for fi, frame_bytes in enumerate(pat.pattern_frames):
                    fname = f"pattern_{pat.pattern_id}_f{fi}.png"
                    fpath = os.path.join(asset_dir, fname)
                    with open(fpath, "wb") as af:
                        af.write(frame_bytes)
                    frame_exprs.append(f"open({fpath!r}, 'rb').read()")
                lines.append(f"Level.patterns.append(Pattern(pattern_id={pat.pattern_id}, pattern_frames=[{', '.join(frame_exprs)}]))")
            elif len(pat.pattern_frames) == 1:
                b64_str = base64.b64encode(pat.pattern_frames[0]).decode("ascii")
                lines.append(f"pat_{pat.pattern_id} = exo.CreateImage({b64_str!r}, mode='pattern')")
                lines.append(f"pat_{pat.pattern_id}.pattern_id = {pat.pattern_id}")
                lines.append(f"Level.patterns[-1].pattern_id = {pat.pattern_id}")
            else:
                lines.append(f"Level.patterns.append({pat!r})")
        lines.append("")

    # --- Prefabs ---
    if prefabs:
        lines.append("# --- Prefabs ---")
        for pf in prefabs:
            if extract_assets and pf.prefab_image_data:
                os.makedirs(asset_dir, exist_ok=True)
                fpath = os.path.join(asset_dir, f"prefab_{pf.prefab_id}.png")
                with open(fpath, "wb") as af:
                    af.write(pf.prefab_image_data)
                lines.append(f"Level.prefabs.append(Prefab(prefab_id={pf.prefab_id}, prefab_image_data=open({fpath!r}, 'rb').read(), items={pf.items!r}))")
            else:
                lines.append(f"Level.prefabs.append({pf!r})")
        lines.append("")

    # --- Brushes ---
    if brushes:
        lines.append("# --- Brushes ---")
        for br in brushes:
            lines.append(f"Level.brushes.append({br!r})")
        lines.append("")

    # --- Legacy Scripts & Author Replay ---
    if legacy_scripts:
        lines.append(f"Level.legacy_scripts = {legacy_scripts!r}")
    if author_replay.data:
        lines.append(f"Level.author_replay.data = {author_replay.data!r}")
    if legacy_scripts or author_replay.data:
        lines.append("")

    # --- Objects ---
    for obj_index, (eid, tid, prefab_eid, prefab_id, pos, scale, rot, tag, props, layer, in_group, group_members) in enumerate(objects):
        tile_arg = repr(_ID_TO_TILE[tid]) if tid in _ID_TO_TILE else str(tid)
        cfg = {}
        if scale != (1.0, 1.0):
            cfg["Scale"] = scale
        if rot != 0.0:
            cfg["Rotation"] = rot
        if tag:
            cfg["Tag"] = tag
        if layer != 1:
            cfg["Layer"] = layer
        if prefab_eid:
            cfg["PrefabEntityId"] = prefab_eid
        if prefab_id:
            cfg["PrefabId"] = prefab_id
        if in_group:
            cfg["InGroup"] = in_group
        if group_members:
            cfg["GroupMembers"] = group_members
        for pk, pv in props.items():
            if pk == "TerrainCorners":
                box = _try_box(pv)
                if box:
                    cfg["Box"] = box
                    continue
            cfg[pk] = pv
        var = f"obj_{obj_index + 1}"
        call = f"exo.CreateObj({tile_arg}, {pos})"
        if cfg:
            call += f".settings({cfg!r})"
        lines.append(f"{var} = {call}")
        lines.append(f"{var}.entity_id = {eid}")
        lines.append(f"{var}.pack()")

    if objects:
        lines.append(f"Level._eid = {max(obj[0] for obj in objects) + 1}")

    if global_vars:
        lines.append("")
        lines.append("# --- Global Variables ---")
        for v in global_vars:
            u4_arg = f", unknown4={v['u4']!r}" if v.get("u4", b"\x00\x00\x00\x00") != b"\x00\x00\x00\x00" else ""
            lines.append(f"var_{v['id']} = exovar.Variable({v['id']}, {v['name']!r}, {v['stype']}, {_fmt_nova(v['init'])}{u4_arg})")
            lines.append(f"Level.global_variables.append(var_{v['id']})")

    if nova_scripts:
        lines.append("")
        lines.append("# --- ExoScripts & Functions ---")
        used_names = set()
        script_entries = []
        fn_lookup = {}
        for idx, sc in enumerate(nova_scripts):
            base = _safe_ident(sc["name"], f"script_{idx+1}")
            sv = base if base not in used_names else f"{base}_{idx+1}"
            used_names.add(sv)
            script_entries.append((sv, sc))
            if sc["is_fn"]:
                fn_lookup[sc["id"]] = {
                    "var": sv,
                    "param_ids": [param["id"] for param in sc["params"]],
                }

        ordered_scripts = [e for e in script_entries if e[1]["is_fn"]] + [
            e for e in script_entries if not e[1]["is_fn"]
        ]
        for sv, sc in ordered_scripts:
            c_args = [repr(sc["name"])]
            if sc["is_fn"]:
                c_args.append("is_function=True")
            if sc["act_cnt"] != 0:
                c_args.append(f"activation_count={sc['act_cnt']!r}")
            cond_s = _fmt_nova(sc["cond"])
            if cond_s != "True":
                c_args.append(f"condition={cond_s}")
            lines.append(f"{sv} = exoscript.create({', '.join(c_args)})")
            if sc["is_fn"]:
                lines.append(f"{sv}.script_id = {sc['id']}")
            for act_t, act_p in sc["activators"]:
                p_args = ", ".join(_fmt_nova(param) for param in act_p)
                lines.append(f"{sv}.on({act_t}{', ' + p_args if p_args else ''})")
            for param in sc["params"]:
                lines.append(f"{sv}.parameters.append(exovar.Parameter({param['id']}, {param['name']!r}, {param['stype']}, {_fmt_nova(param['init'])}))")
            for lv in sc["vars"]:
                u4_arg = f", unknown4={lv['u4']!r}" if lv.get("u4", b"\x00\x00\x00\x00") != b"\x00\x00\x00\x00" else ""
                lines.append(f"{sv}.variables.append(exovar.Variable({lv['id']}, {lv['name']!r}, {lv['stype']}, {_fmt_nova(lv['init'])}{u4_arg}))")
            lines.extend(_emit_actions(sc["actions"], sv, fn_lookup=fn_lookup))
            lines.append(f"{sv}.pack()")
            lines.append("")

    key_hash = exopy_meta.get("key_hash", "") if exopy_meta else ""
    owner_unlocked = is_obf and _check_owner_key(uid, key_hash)
    obf_arg = ", obfuscate=True" if is_obf else ""
    lines.append(f"Level.export('{base_name}_rebuilt.exolvl'{obf_arg})")
    code = "\n".join(lines) + "\n"
    if is_obf and not owner_unlocked:
        code = _pack_obfuscated_py(code, uid)

    with open(out_py, "w", encoding="utf-8") as f:
        f.write(code)

    gen = _state.generator_mode if generator_mode is None else bool(generator_mode)
    result = {
        "ok": tail_note is None,
        "path": out_py,
        "name": name,
        "uuid": uid,
        "counts": {
            "objects": len(objects),
            "scripts": len(nova_scripts),
            "variables": len(global_vars),
            "prefabs": len(prefabs),
            "brushes": len(brushes),
            "patterns": len(patterns),
        },
        "code": code,
    }
    if include_meta:
        result["obfuscated"] = is_obf
        result["unlocked"] = owner_unlocked if is_obf else True
        result["watermark"] = exopy_meta.get("watermark") if exopy_meta else None
    if tail_note:
        result["warning"] = tail_note
    if gen:
        return result
    return code


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(1)
    decompile(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
