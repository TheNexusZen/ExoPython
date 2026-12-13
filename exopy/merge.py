import copy
import gzip
from typing import Dict, Optional, Tuple
from . import _state
from .binary import BinaryReader
from .constants import DynamicType
from .decompile import _script_dict, _var_dict, read_exopy_meta
from .exolvl import types as p
from .exolvl.types._schema import ACTION_TYPE_FIELDS
from .scripts import Action, Activator, CallParameter, FunctionCall, Script
from .types_ext import Brush, BrushGrid, Pattern, Prefab, RawObject
from .variables import NovaValue, Parameter, Variable


def _remap_nova_dict(nv: dict, maps: dict) -> NovaValue:
    dt = nv["dt"]
    int_val = nv["i"]
    int_list = list(nv["il"]) if nv["il"] is not None else None
    subs = [_remap_nova_dict(s, maps) for s in nv["sub"]] if nv["sub"] is not None else None

    if dt == DynamicType.ObjectConstant and int_val in maps["entity"]:
        int_val = maps["entity"][int_val]
    elif dt == DynamicType.ObjectSetConstant and int_list is not None:
        int_list = [maps["entity"].get(eid, eid) for eid in int_list]
    elif dt == DynamicType.PrefabConstant and int_val in maps["prefab"]:
        int_val = maps["prefab"][int_val]
    elif dt in (
        DynamicType.BoolVariable, DynamicType.IntVariable, DynamicType.FloatVariable,
        DynamicType.StringVariable, DynamicType.ColorVariable, DynamicType.VectorVariable,
        DynamicType.SoundVariable, DynamicType.MusicVariable, DynamicType.ObjectVariable,
        DynamicType.ObjectSetVariable, DynamicType.TransitionVariable, DynamicType.EasingVariable,
        DynamicType.SpriteVariable, DynamicType.ScriptVariable, DynamicType.LayerVariable,
    ) and int_val in maps["var"]:
        int_val = maps["var"][int_val]
    elif dt in (
        DynamicType.BoolParameter, DynamicType.IntParameter, DynamicType.FloatParameter,
        DynamicType.StringParameter, DynamicType.ColorParameter, DynamicType.VectorParameter,
        DynamicType.SoundParameter, DynamicType.MusicParameter, DynamicType.ObjectParameter,
        DynamicType.ObjectSetParameter, DynamicType.TransitionParameter, DynamicType.EasingParameter,
        DynamicType.SpriteParameter, DynamicType.ScriptParameter, DynamicType.LayerParameter,
    ) and int_val in maps["param"]:
        int_val = maps["param"][int_val]
    elif dt == DynamicType.ScriptConstant and int_val in maps["script"]:
        int_val = maps["script"][int_val]
    elif dt == DynamicType.LayerConstant and int_val in maps["layer"]:
        int_val = maps["layer"][int_val]

    return NovaValue(
        dt,
        bool_value=nv["b"],
        int_value=int_val,
        float_value=nv["f"],
        string_value=nv["s"],
        color_value=nv["c"],
        vector_value=nv["v"],
        int_list_value=int_list,
        sub_values=subs,
        unknown5=nv.get("u5", b"\x00"),
        unknown6=nv.get("u6", b"\x00\x00\x00\x00"),
    )


def _rebuild_action(act: dict, maps: dict) -> Action:
    aid = act["aid"]
    rn = lambda value: _remap_nova_dict(value, maps).to_port()

    if aid == 0:
        fields = {
            "actions": [_rebuild_action(a, maps).to_port() for a in act["actions"]],
            "count": rn(act["count"]),
        }
    elif aid == 1:
        fields = {
            "actions": [_rebuild_action(a, maps).to_port() for a in act["actions"]],
            "condition": rn(act["condition"]),
        }
    elif aid == 2:
        fields = {
            "if_actions": [_rebuild_action(a, maps).to_port() for a in act["if_actions"]],
            "else_actions": [_rebuild_action(a, maps).to_port() for a in act["else_actions"]],
            "condition": rn(act["condition"]),
        }
    elif aid == 9:
        fields = {
            "variable": maps["var"].get(act["var_id"], act["var_id"]),
            "value": rn(act["value"]) if act["value"] is not None else None,
        }
    elif aid == 10:
        fields = {"variable": maps["var"].get(act["var_id"], act["var_id"])}
    elif aid == 47:
        fields = {
            "function": p.FunctionCall(
                id=maps["script"].get(act["fn_id"], act["fn_id"]),
                parameters=[
                    p.CallParameter(
                        parameter_id=p.ParameterId(maps["param"].get(pid, pid)),
                        value=rn(value),
                    )
                    for pid, value in act["params"]
                ],
            ),
        }
    elif aid == 48:
        fields = {
            "variable": maps["var"].get(act["var_id"], act["var_id"]),
            "value": rn(act["value"]) if act["value"] is not None else None,
            "duration": rn(act["duration"]),
            "easing": rn(act["easing"]),
        }
    elif aid == 49:
        fields = {
            "actions": [_rebuild_action(a, maps).to_port() for a in act["actions"]],
            "target_objects": rn(act["target"]),
        }
    else:
        fields = {
            name: rn(value)
            for (name, _kind), value in zip(ACTION_TYPE_FIELDS[aid][1], act.get("fields", []))
        }

    return Action(p.ActionType(aid, fields), wait=act["wait"], closed=act["closed"])


def _parse_raw_level(filepath: str) -> dict:
    with open(filepath, "rb") as f:
        raw = f.read()
    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    _, data = read_exopy_meta(data)
    level = p.Exolvl.read(BinaryReader(data)).level_data

    return {
        "objects": [RawObject.from_port(obj) for obj in level.objects],
        "layers": [{
            "layer_id": layer.layer_id.value,
            "layer_name": layer.layer_name,
            "selected": layer.selected,
            "invisible": layer.invisible,
            "locked": layer.locked,
            "foreground_type": layer.foreground_type,
            "parallax": (round(layer.parallax.x, 4), round(layer.parallax.y, 4)),
            "fixed_size": layer.fixed_size,
            "children": list(layer.children),
        } for layer in level.layers],
        "prefabs": [Prefab.from_port(prefab) for prefab in level.prefabs],
        "brushes": [Brush.from_port(brush) for brush in level.brushes],
        "patterns": [Pattern.from_port(pattern) for pattern in level.patterns],
        "nova_scripts": [_script_dict(script) for script in level.nova_scripts],
        "global_variables": [_var_dict(var) for var in level.global_variables],
    }


def merge_level(
    filepath: str,
    offset: Tuple[float, float] = (0.0, 0.0),
    *,
    layer_prefix: str = "",
    merge_layers: bool = True,
    merge_scripts: bool = True,
    tag_filter: Optional[str] = None,
) -> dict:
    from . import GameObject, Layer

    lvl = _state.get_level()
    src = _parse_raw_level(filepath)
    ox, oy = float(offset[0]), float(offset[1])

    maps: Dict[str, Dict[int, int]] = {
        "entity": {},
        "layer": {},
        "pattern": {},
        "prefab": {},
        "var": {},
        "param": {},
        "script": {},
    }

    if merge_layers:
        for linfo in src["layers"]:
            old_lid = linfo["layer_id"]
            if old_lid == 1 and not layer_prefix:
                maps["layer"][1] = lvl.layers[0].layer_id
                continue
            new_lid = lvl._next_layer_id()
            maps["layer"][old_lid] = new_lid
            lname = f"{layer_prefix}{linfo['layer_name']}" if layer_prefix else linfo["layer_name"]
            new_layer = Layer(new_lid, lname, linfo["foreground_type"], linfo["parallax"])
            new_layer.selected = linfo["selected"]
            new_layer.invisible = linfo["invisible"]
            new_layer.locked = linfo["locked"]
            new_layer.fixed_size = linfo["fixed_size"]
            lvl.layers.append(new_layer)
    else:
        for linfo in src["layers"]:
            maps["layer"][linfo["layer_id"]] = lvl.layers[0].layer_id

    for pat in src["patterns"]:
        new_pid = lvl._next_pattern_id()
        maps["pattern"][pat.pattern_id] = new_pid
        lvl.patterns.append(Pattern(pattern_id=new_pid, pattern_frames=list(pat.pattern_frames)))

    selected_objs = [
        o for o in src["objects"]
        if o.tag != "__EXOPY_META__" and (tag_filter is None or o.tag == tag_filter)
    ]
    for obj in selected_objs:
        maps["entity"][obj.entity_id] = lvl._next_entity_id()

    for pf in src["prefabs"]:
        new_pf_id = lvl._next_prefab_id()
        maps["prefab"][pf.prefab_id] = new_pf_id
        remapped_items = []
        for item in pf.items:
            it_copy = copy.deepcopy(item)
            it_copy.entity_id = maps["entity"].get(item.entity_id, lvl._next_entity_id())
            it_copy.prefab_id = new_pf_id
            it_copy.in_layer = maps["layer"].get(item.in_layer, lvl.layers[0].layer_id)
            remapped_items.append(it_copy)
        lvl.prefabs.append(Prefab(prefab_id=new_pf_id, prefab_image_data=pf.prefab_image_data, items=remapped_items))

    created_objects = []
    for raw_obj in selected_objs:
        gobj = GameObject(raw_obj.tile_id, (raw_obj.position[0] + ox, raw_obj.position[1] + oy), lvl)
        gobj.entity_id = maps["entity"][raw_obj.entity_id]
        lvl._eid -= 1
        gobj.prefab_entity_id = maps["entity"].get(raw_obj.prefab_entity_id, raw_obj.prefab_entity_id)
        gobj.prefab_id = maps["prefab"].get(raw_obj.prefab_id, raw_obj.prefab_id)
        gobj.scale = raw_obj.scale
        gobj.rotation = raw_obj.rotation
        gobj.tag = raw_obj.tag
        gobj.layer = maps["layer"].get(raw_obj.in_layer, lvl.layers[0].layer_id)
        gobj.in_group = maps["entity"].get(raw_obj.in_group, raw_obj.in_group)
        gobj.group_members = [maps["entity"].get(m, m) for m in raw_obj.group_members]

        for pname, pval in raw_obj.properties:
            if pname == "Pattern" and isinstance(pval, int) and pval in maps["pattern"]:
                gobj.properties[pname] = maps["pattern"][pval]
            elif pname == "LinkedObjects" and isinstance(pval, list):
                gobj.properties[pname] = [maps["entity"].get(eid, eid) for eid in pval]
            else:
                gobj.properties[pname] = copy.deepcopy(pval)

        gobj.pack()
        created_objects.append(gobj)

    for br in src["brushes"]:
        new_bid = lvl._next_brush_id()
        b_objs = []
        for bo in br.objects:
            bo_copy = copy.deepcopy(bo)
            bo_copy.entity_id = maps["entity"].get(bo.entity_id, bo.entity_id)
            b_objs.append(bo_copy)
        lvl.brushes.append(Brush(
            brush_id=new_bid,
            spread=br.spread,
            frequency=br.frequency,
            grid=BrushGrid(br.grid.x, br.grid.y),
            objects=b_objs,
        ))

    created_scripts = []
    if merge_scripts:
        for gv in src["global_variables"]:
            new_vid = lvl._next_var_id()
            maps["var"][gv["id"]] = new_vid
            init_nv = _remap_nova_dict(gv["init"], maps)
            lvl.global_variables.append(Variable(new_vid, gv["name"], gv["stype"], init_nv, unknown4=gv.get("u4", b"\x00\x00\x00\x00")))

        for sc in src["nova_scripts"]:
            maps["script"][sc["id"]] = lvl._next_script_id()
            for p in sc["params"]:
                maps["param"][p["id"]] = lvl._next_param_id()
            for lv in sc["vars"]:
                maps["var"][lv["id"]] = lvl._next_var_id()

        for sc in src["nova_scripts"]:
            new_sc = Script(
                sc["name"],
                is_function=sc["is_fn"],
                activation_count=sc["act_cnt"],
                condition=_remap_nova_dict(sc["cond"], maps),
            )
            new_sc.script_id = maps["script"][sc["id"]]
            lvl._sid -= 1

            for act_t, act_p in sc["activators"]:
                new_sc.activation_list.append(Activator(act_t, [_remap_nova_dict(p, maps) for p in act_p]))
            for p in sc["params"]:
                new_sc.parameters.append(
                    Parameter(maps["param"][p["id"]], p["name"], p["stype"], _remap_nova_dict(p["init"], maps))
                )
            for lv in sc["vars"]:
                new_sc.variables.append(
                    Variable(maps["var"][lv["id"]], lv["name"], lv["stype"], _remap_nova_dict(lv["init"], maps), unknown4=lv.get("u4", b"\x00\x00\x00\x00"))
                )
            new_sc.actions = [_rebuild_action(a, maps) for a in sc["actions"]]
            new_sc.pack()
            created_scripts.append(new_sc)

    return {
        "objects": created_objects,
        "scripts": created_scripts,
        "id_maps": maps,
    }


def extract_prefab(filepath: str, tag: Optional[str] = None, preview_image=None) -> Prefab:
    from . import CreatePrefab

    src = _parse_raw_level(filepath)
    items = [
        o for o in src["objects"]
        if o.tag != "__EXOPY_META__" and (tag is None or o.tag == tag)
    ]
    if not items:
        raise ValueError(f"No matching objects found in {filepath!r} (tag={tag!r})")
    return CreatePrefab(items, preview_image=preview_image)
