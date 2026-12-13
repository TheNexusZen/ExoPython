"""The NovaScript builder DSL, backed by the exolvl port's action types.

Every builder method produces a :class:`exopy.exolvl.types.ActionType` holding
port ``NovaValue`` objects, and ``Script`` serializes as a port ``NovaScript``.
"""

from __future__ import annotations

import inspect

from . import _state
from .binary import BinaryWriter
from .constants import StaticType
from .exolvl import types as p
from .exolvl.types._schema import ACTION_TYPE_FIELDS
from .variables import (
    NovaValue,
    Variable,
    Parameter,
    as_nova,
    as_float_nova,
    as_object_set,
    as_typed_nova,
    default_nova_for,
    resolve_static_type,
    return_reg,
)


def _port_actions(actions):
    return [action.to_port() for action in actions]


def _port_field(value):
    """Convert a builder value into the representation the port expects."""
    if isinstance(value, NovaValue):
        return value.to_port()
    if isinstance(value, (Variable, Parameter)):
        return value.ref().to_port()
    if isinstance(value, list):
        return [_port_field(item) for item in value]
    return value


class Activator:
    def __init__(self, activator_type: int, params=()):
        self.activator_type = int(activator_type)
        self.parameters = [as_nova(param) for param in params]

    def to_port(self) -> p.Activator:
        return p.Activator(
            activator_type=self.activator_type,
            parameters=[value.to_port() for value in self.parameters],
        )

    @classmethod
    def from_port(cls, value: p.Activator) -> "Activator":
        return cls(
            value.activator_type,
            [NovaValue.from_port(param) for param in value.parameters],
        )

    def _write_to(self, w: BinaryWriter, ver: int = 23):
        self.to_port().write(w)


class Action:
    def __init__(self, action_type: p.ActionType, *, wait=False, closed=False):
        self.action_type = action_type
        self.wait = bool(wait)
        self.closed = bool(closed)

    @property
    def action_id(self) -> int:
        return self.action_type.tag

    def to_port(self) -> p.Action:
        return p.Action(closed=self.closed, wait=self.wait, action_type=self.action_type)

    @classmethod
    def from_port(cls, value: p.Action) -> "Action":
        return cls(value.action_type, wait=value.wait, closed=value.closed)

    def _write_to(self, w: BinaryWriter, ver: int = 23):
        self.to_port().write(w)


class CallParameter:
    def __init__(self, parameter_id: int, value: NovaValue):
        self.parameter_id = int(parameter_id)
        self.value = value

    def to_port(self) -> p.CallParameter:
        return p.CallParameter(
            parameter_id=p.ParameterId(self.parameter_id),
            value=self.value.to_port(),
        )

    def _write_to(self, w: BinaryWriter, ver: int = 23):
        self.to_port().write(w)


class FunctionCall:
    def __init__(self, script_id: int, parameters):
        self.script_id = int(script_id)
        self.parameters = list(parameters)

    def to_port(self) -> p.FunctionCall:
        return p.FunctionCall(
            id=self.script_id,
            parameters=[param.to_port() for param in self.parameters],
        )

    def _write_to(self, w: BinaryWriter, ver: int = 23):
        self.to_port().write(w)


def _unwrap(acts):
    if acts is None:
        return []
    return acts.actions if hasattr(acts, "actions") else list(acts)


class _ActionBuilder:
    def __init__(self):
        self.actions = []

    def _push(self, name: str, fields=None, *, wait=False):
        converted = {key: _port_field(value) for key, value in (fields or {}).items()}
        action_type = p.ActionType.from_name(name, **converted)
        self.actions.append(Action(action_type, wait=wait))
        return self

    def wait(self, duration):
        return self._push("Wait", {"duration": as_float_nova(duration)}, wait=True)

    def wait_frames(self, frames):
        return self._push("WaitFrames", {"frames": as_nova(frames)}, wait=True)

    def repeat(self, count, body, *, wait=True):
        return self._push(
            "Repeat",
            {"actions": _port_actions(_unwrap(body)), "count": as_nova(count)},
            wait=wait,
        )

    def repeat_while(self, condition, body, *, wait=True):
        return self._push(
            "RepeatWhile",
            {
                "actions": _port_actions(_unwrap(body)),
                "condition": as_nova(condition),
            },
            wait=wait,
        )

    def if_else(self, condition, if_body, else_body=None, *, wait=True):
        return self._push(
            "ConditionBlock",
            {
                "if_actions": _port_actions(_unwrap(if_body)),
                "else_actions": _port_actions(_unwrap(else_body)),
                "condition": as_nova(condition),
            },
            wait=wait,
        )

    def move(self, target, pos, *, is_global=True, duration=0.0, easing=0, wait=False):
        return self._push(
            "Move",
            {
                "target_objects": as_object_set(target),
                "position": as_nova(pos),
                "global_": as_nova(bool(is_global)),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def scale(self, target, sc, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "Scale",
            {
                "target_objects": as_object_set(target),
                "scale": as_nova(sc),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def rotate(self, target, rot, *, shortest_path=True, is_global=False, duration=0.0, easing=0, wait=False):
        return self._push(
            "Rotate",
            {
                "target_objects": as_object_set(target),
                "rotation": as_float_nova(rot),
                "shortest_path": as_nova(bool(shortest_path)),
                "global_": as_nova(bool(is_global)),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def rotate_around(self, target, pivot, rotation, *, is_global=True, rotate_target=True, duration=0.0, easing=0, wait=False):
        return self._push(
            "RotateAround",
            {
                "target_objects": as_object_set(target),
                "pivot": as_nova(pivot),
                "rotation": as_float_nova(rotation),
                "global_": as_nova(bool(is_global)),
                "rotate_target": as_nova(bool(rotate_target)),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_var(self, var, value):
        vid = var.variable_id if isinstance(var, Variable) else int(var)
        val = as_nova(value) if value is not None else None
        return self._push("SetVariable", {"variable": vid, "value": val})

    def reset_var(self, var):
        vid = var.variable_id if isinstance(var, Variable) else int(var)
        return self._push("ResetVariable", {"variable": vid})

    def reset_object(self, target):
        return self._push("ResetObject", {"target_objects": as_object_set(target)})

    def set_color(self, target, color, *, channel=0, duration=0.0, easing=0, wait=False):
        col = as_nova(color) if isinstance(color, (NovaValue, Variable, Parameter)) else NovaValue.color(color)
        return self._push(
            "SetColor",
            {
                "target_objects": as_object_set(target),
                "color": col,
                "channel": NovaValue.int(channel),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_transparency(self, target, transparency, *, channel=0, duration=0.0, easing=0, wait=False):
        return self._push(
            "SetTransparency",
            {
                "target_objects": as_object_set(target),
                "transparency": as_float_nova(transparency),
                "channel": NovaValue.int(channel),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_secondary_color(self, target, color, *, duration=0.0, easing=0, wait=False):
        col = as_nova(color) if isinstance(color, (NovaValue, Variable, Parameter)) else NovaValue.color(color)
        return self._push(
            "SetSecondaryColor",
            {
                "target_objects": as_object_set(target),
                "color": col,
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_secondary_transparency(self, target, transparency, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "SetSecondaryTransparency",
            {
                "target_objects": as_object_set(target),
                "transparency": as_float_nova(transparency),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_border_color(self, target, color, *, duration=0.0, easing=0, wait=False):
        col = as_nova(color) if isinstance(color, (NovaValue, Variable, Parameter)) else NovaValue.color(color)
        return self._push(
            "SetBorderColor",
            {
                "target_objects": as_object_set(target),
                "color": col,
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_border_transparency(self, target, transparency, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "SetBorderTransparency",
            {
                "target_objects": as_object_set(target),
                "transparency": as_float_nova(transparency),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_sprite(self, target, sprite):
        sp = as_nova(sprite) if isinstance(sprite, (NovaValue, Variable, Parameter)) else NovaValue.sprite(sprite)
        return self._push(
            "SetSprite",
            {"target_objects": as_object_set(target), "sprite": sp},
        )

    def set_text(self, target, text):
        txt = as_nova(text) if isinstance(text, (NovaValue, Variable, Parameter)) else NovaValue.string(text)
        return self._push(
            "SetText",
            {"target_objects": as_object_set(target), "text": txt},
        )

    def set_enabled(self, target, enabled):
        return self._push(
            "SetEnabled",
            {"target_objects": as_object_set(target), "enabled": as_nova(enabled)},
        )

    def activate(self, target):
        return self._push("Activate", {"target_objects": as_object_set(target)})

    def deactivate(self, target):
        return self._push("Deactivate", {"target_objects": as_object_set(target)})

    def damage(self, target, amount):
        return self._push(
            "Damage",
            {"target_objects": as_object_set(target), "damage": as_float_nova(amount)},
        )

    def kill(self, target):
        return self._push("Kill", {"target_objects": as_object_set(target)})

    def game_finish(self):
        return self._push("GameFinish")

    def camera_pan(self, pos, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "CameraPan",
            {
                "position": as_nova(pos),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def camera_follow_player(self):
        return self._push("CameraFollowPlayer")

    def camera_zoom(self, viewport_size, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "CameraZoom",
            {
                "viewport_size": as_float_nova(viewport_size),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def camera_zoom_reset(self, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "CameraZoomReset",
            {
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def camera_offset(self, offset, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "CameraOffset",
            {
                "offset": as_nova(offset),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def camera_offset_reset(self, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "CameraOffsetReset",
            {
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def camera_shake(self, strength=0.8, roughness=8.0, fade_in=0.02, fade_out=0.15, duration=0.2, wait=False):
        return self._push(
            "CameraShake",
            {
                "strength": as_float_nova(strength),
                "roughness": as_float_nova(roughness),
                "fade_in": as_float_nova(fade_in),
                "fade_out": as_float_nova(fade_out),
                "duration": as_float_nova(duration),
            },
            wait=wait,
        )

    def play_sound(self, sound, *, volume=1.0, pitch=1.0, looping=False, fade_in=0.0):
        snd = as_nova(sound) if isinstance(sound, (NovaValue, Variable, Parameter)) else NovaValue.sound(sound)
        return self._push(
            "PlaySound",
            {
                "sound": snd,
                "volume": as_float_nova(volume),
                "pitch": as_float_nova(pitch),
                "looping": as_nova(bool(looping)),
                "fade_in": as_float_nova(fade_in),
            },
        )

    def play_music(self, music, *, volume=1.0, pitch=1.0):
        mus = as_nova(music) if isinstance(music, (NovaValue, Variable, Parameter)) else NovaValue.music(music)
        return self._push(
            "PlayMusic",
            {
                "music": mus,
                "volume": as_float_nova(volume),
                "pitch": as_float_nova(pitch),
            },
        )

    def set_direction(self, target, direction):
        return self._push(
            "SetDirection",
            {"target_objects": as_object_set(target), "direction": as_nova(direction)},
        )

    def set_gravity(self, target, gravity):
        return self._push(
            "SetGravity",
            {"target_objects": as_object_set(target), "gravity": as_nova(gravity)},
        )

    def set_velocity(self, target, velocity):
        return self._push(
            "SetVelocity",
            {"target_objects": as_object_set(target), "velocity": as_nova(velocity)},
        )

    def set_cinematic(self, enabled):
        return self._push("SetCinematic", {"enabled": as_nova(enabled)})

    def set_input_enabled(self, enabled):
        return self._push("SetInputEnabled", {"enabled": as_nova(enabled)})

    def set_timer_enabled(self, enabled):
        return self._push("SetTimerEnabled", {"enabled": as_nova(enabled)})

    def game_text(self, text, duration=2.0, wait=False):
        txt = as_nova(text) if isinstance(text, (NovaValue, Variable, Parameter)) else NovaValue.string(text)
        return self._push(
            "GameTextShow",
            {"text": txt, "duration": as_float_nova(duration)},
            wait=wait,
        )

    def dialogue_show(self, text, position=(0.0, 0.0), reverse_direction=False, duration=3.0, *, wait=False):
        txt = as_nova(text) if isinstance(text, (NovaValue, Variable, Parameter)) else NovaValue.string(text)
        return self._push(
            "DialogueShow",
            {
                "text": txt,
                "position": as_nova(position),
                "reverse_direction": as_nova(bool(reverse_direction)),
                "duration": as_float_nova(duration),
            },
            wait=wait,
        )

    def stop_script(self, script):
        sc = as_nova(script) if isinstance(script, (NovaValue, Variable, Parameter)) else NovaValue.script(script)
        return self._push("StopScript", {"script": sc})

    def transition_in(self, transition_type=0, color="#000000", *, duration=0.5, easing=0, wait=False):
        col = as_nova(color) if isinstance(color, (NovaValue, Variable, Parameter)) else NovaValue.color(color)
        return self._push(
            "TransitionIn",
            {
                "type_": NovaValue.transition(transition_type),
                "color": col,
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def transition_out(self, transition_type=0, color="#000000", *, duration=0.5, easing=0, wait=False):
        col = as_nova(color) if isinstance(color, (NovaValue, Variable, Parameter)) else NovaValue.color(color)
        return self._push(
            "TransitionOut",
            {
                "type_": NovaValue.transition(transition_type),
                "color": col,
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def time_scale(self, scale, *, duration=0.0, easing=0, wait=False):
        return self._push(
            "TimeScale",
            {
                "time_scale": as_float_nova(scale),
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def set_var_over_time(self, var, value, *, duration=1.0, easing=0, wait=False):
        vid = var.variable_id if isinstance(var, Variable) else int(var)
        val = as_nova(value) if value is not None else None
        return self._push(
            "SetVariableOverTime",
            {
                "variable": vid,
                "value": val,
                "duration": as_float_nova(duration),
                "easing": NovaValue.easing(easing),
            },
            wait=wait,
        )

    def repeat_for_each(self, target, body, *, wait=True):
        return self._push(
            "RepeatForEachObject",
            {
                "actions": _port_actions(_unwrap(body)),
                "target_objects": as_object_set(target),
            },
            wait=wait,
        )

    def stop_sound(self, sound_instance, *, fade_out=0.0):
        return self._push(
            "StopSound",
            {
                "sound_instance": as_nova(sound_instance),
                "fade_out": as_float_nova(fade_out),
            },
        )

    def play_particles(self, target):
        return self._push(
            "PlayParticleSystem", {"target_objects": as_object_set(target)}
        )

    def stop_particles(self, target, *, clear=False):
        return self._push(
            "StopParticleSystem",
            {
                "target_objects": as_object_set(target),
                "clear": as_nova(bool(clear)),
            },
        )

    def create_object(self, prefab, position=(0.0, 0.0), foreground=False):
        pf = as_nova(prefab) if isinstance(prefab, (NovaValue, Variable, Parameter)) else NovaValue.prefab(prefab)
        return self._push(
            "ObjectCreate",
            {
                "prefab": pf,
                "position": as_nova(position),
                "foreground": as_nova(bool(foreground)),
            },
        )

    def delete_object(self, target):
        return self._push("ObjectDelete", {"target_objects": as_object_set(target)})

    def set_world_gravity(self, gravity):
        return self._push("SetWorldGravity", {"gravity": as_nova(gravity)})

    def run_script(self, script):
        sc = as_nova(script) if isinstance(script, (NovaValue, Variable, Parameter)) else NovaValue.script(script)
        return self._push("RunScript", {"script": sc})

    def raw_action(self, action_id: int, *fields, wait=False):
        if action_id not in ACTION_TYPE_FIELDS:
            raise ValueError(f"Unknown action id: {action_id}")
        names = [name for name, _kind in ACTION_TYPE_FIELDS[action_id][1]]
        if len(fields) != len(names):
            raise ValueError(
                f"Action {ACTION_TYPE_FIELDS[action_id][0]} takes {len(names)} fields, got {len(fields)}"
            )
        action_type = p.ActionType(
            action_id,
            {name: _port_field(as_nova(value)) for name, value in zip(names, fields)},
        )
        self.actions.append(Action(action_type, wait=wait))
        return self

    def ret(self, value, stype=None):
        if stype is None:
            stype = resolve_static_type(None, value)
        else:
            stype = resolve_static_type(stype)
        reg = return_reg(stype)
        return self.set_var(reg, as_typed_nova(value, stype))

    def call(self, fn, *args, wait=True, **kwargs):
        if not isinstance(fn, Script) or not fn.is_function:
            raise TypeError(f"Expected an @exoscript.func / function Script, got {fn!r}")
        if len(args) > len(fn.parameters):
            raise TypeError(f"{fn.script_name}() takes {len(fn.parameters)} args, got {len(args)}")

        call_params = []
        for idx, param in enumerate(fn.parameters):
            if idx < len(args):
                val = as_typed_nova(args[idx], param.static_type)
            elif param.name in kwargs:
                val = as_typed_nova(kwargs[param.name], param.static_type)
            else:
                val = param.default_value
            call_params.append(CallParameter(param.parameter_id, val))

        fc = FunctionCall(fn.script_id, call_params)
        return self._push("RunFunction", {"function": fc.to_port()}, wait=wait)

    def call_id(self, script_id: int, params=(), *, wait=True):
        fc = FunctionCall(script_id, [CallParameter(pid, as_nova(val)) for pid, val in params])
        return self._push("RunFunction", {"function": fc.to_port()}, wait=wait)


class Script(_ActionBuilder):
    def __init__(self, name: str, *, is_function=False, activation_count=0, condition=True):
        super().__init__()
        lvl = _state.get_level()
        self.script_id = lvl._next_script_id()
        self.script_name = str(name)
        self.is_function = bool(is_function)
        self.activation_count = int(activation_count)
        self.condition = as_nova(condition)
        self.activation_list, self.parameters, self.variables = [], [], []
        self._level = lvl
        self._packed = False

    def on(self, activator_type: int, *params):
        self.activation_list.append(Activator(activator_type, params))
        return self

    def param(self, name: str, stype, default=None) -> Parameter:
        st = resolve_static_type(stype, default)
        dv = default_nova_for(st) if default is None else as_typed_nova(default, st)
        param = Parameter(self._level._next_param_id(), name, st, dv)
        self.parameters.append(param)
        return param

    def local(self, name: str, stype, default=None) -> Variable:
        st = resolve_static_type(stype, default)
        iv = default_nova_for(st) if default is None else as_typed_nova(default, st)
        var = Variable(self._level._next_var_id(), name, st, iv)
        self.variables.append(var)
        return var

    def pack(self):
        if not self._packed:
            self._level.nova_scripts.append(self)
            self._packed = True
        return self

    def to_port(self) -> p.NovaScript:
        return p.NovaScript(
            script_id=p.ScriptId(self.script_id),
            script_name=self.script_name,
            is_function=self.is_function,
            activation_count=self.activation_count,
            condition=self.condition.to_port(),
            activation_list=[activator.to_port() for activator in self.activation_list],
            parameters=[param.to_port() for param in self.parameters],
            variables=[var.to_port() for var in self.variables],
            actions=[action.to_port() for action in self.actions],
        )

    def _write_to(self, w: BinaryWriter, ver: int = 23):
        self.to_port().write(w)


def create(name: str, *, is_function=False, activation_count=0, condition=True) -> Script:
    return Script(name, is_function=is_function, activation_count=activation_count, condition=condition)


def function(name: str) -> Script:
    return Script(name, is_function=True, activation_count=0)


def block() -> _ActionBuilder:
    return _ActionBuilder()


def func(py_fn=None, *, name=None):
    def decorator(f):
        sig = inspect.signature(f)
        fn_script = function(name or f.__name__)
        param_objs = []
        for pname, param in sig.parameters.items():
            hint = None if param.annotation is inspect.Parameter.empty else param.annotation
            default = None if param.default is inspect.Parameter.empty else param.default
            param_objs.append(fn_script.param(pname, hint, default))

        body = f(*param_objs)
        if body is not None:
            fn_script.actions.extend(_unwrap(body))
        return fn_script.pack()

    return decorator(py_fn) if py_fn is not None else decorator
