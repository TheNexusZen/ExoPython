"""Tests for the Python port of the exolvl library."""

from __future__ import annotations

import unittest
import uuid
from pathlib import Path

import exopython.exolvl as exolvl
from exopython.exolvl import gzip
from exopython.exolvl.binary import Reader, Writer
from exopython.exolvl.types import (
    Action,
    ActionType,
    CallParameter,
    Color,
    DynamicType,
    Exolvl,
    FunctionCall,
    Image,
    LevelData,
    LocalLevel,
    NovaScript,
    NovaValue,
    ObjectProperty,
    OldAction,
    OldActionProperty,
    OldActionType,
    Parameter,
    ParameterId,
    ScriptId,
    StaticType,
    Variable,
    VariableId,
    Vec2,
)

TEST_FILES = Path(__file__).resolve().parent / "samples"


def dump(value) -> bytes:
    writer = Writer()
    value.write(writer)
    return writer.getvalue()


class SampleRoundTripTests(unittest.TestCase):
    def test_samples_round_trip_byte_for_byte(self):
        for path in sorted(TEST_FILES.glob("*.exolvl")):
            with self.subTest(path=path.name):
                decompressed = gzip.extract(path.read_bytes())
                level = exolvl.loads(decompressed)
                self.assertEqual(exolvl.dumps(level), decompressed)


class DefaultTests(unittest.TestCase):
    def test_default_level_round_trips(self):
        level = Exolvl.default()
        data = exolvl.dumps(level)
        self.assertEqual(exolvl.dumps(exolvl.loads(data)), data)

    def test_default_uses_shared_id(self):
        level = Exolvl.default()
        self.assertEqual(level.local_level.level_id, level.level_data.level_id)

    def test_local_level_default_with_id(self):
        level_id = uuid.uuid4()
        local = LocalLevel.default_with_id(level_id)
        self.assertEqual(local.serialization_version, 23)
        self.assertEqual(local.level_name, "New level")
        self.assertEqual(local.laps, 1)
        self.assertTrue(local.nova_level)

    def test_level_data_default_with_id(self):
        level_id = uuid.uuid4()
        data = LevelData.default_with_id(level_id)
        self.assertEqual(data.color_palette, [])
        self.assertEqual(data.gravity, Vec2(0.0, -75.0))
        self.assertTrue(data.default_music)


class NovaValueEncodingTests(unittest.TestCase):
    def test_wait_action_matches_hand_computed_bytes(self):
        value = NovaValue.new_float(DynamicType.FloatConstant, 1.0)
        action = Action(
            closed=True,
            wait=False,
            action_type=ActionType.from_name("Wait", duration=value),
        )
        expected = (
            "03000000"  # action tag: Wait
            "01"  # closed
            "00"  # wait
            "38000000"  # DynamicType::FloatConstant
            "00"  # bool_value
            "00000000"  # int_value
            "0000803f"  # float_value = 1.0
            "00"  # string_value: None
            "00000000000000000000000000000000"  # color_value
            "0000000000000000"  # vector_value
            "00"  # unknown5
            "00"  # int_list_value: None
            "00000000"  # unknown6
            "00"  # sub_values: None
        )
        self.assertEqual(dump(action).hex(), expected)

    def test_unknown_dynamic_type_is_preserved(self):
        value = DynamicType(123456)
        self.assertEqual(value.name, "Unknown(123456)")
        nova = NovaValue.new_int(value, 7)
        decoded = NovaValue.read(Reader(dump(nova)))
        self.assertEqual(decoded, nova)
        self.assertEqual(decoded.dynamic_type.value, 123456)

    def test_all_value_kinds_round_trip(self):
        values = [
            NovaValue.new_bool(DynamicType.BoolConstant, True),
            NovaValue.new_int(DynamicType.IntConstant, -42),
            NovaValue.new_float(DynamicType.FloatConstant, 0.5),
            NovaValue.new_string(DynamicType.StringConstant, "hello"),
            NovaValue.new_color(DynamicType.ColorConstant, Color(0.25, 0.5, 0.75, 1.0)),
            NovaValue.new_vector(DynamicType.VectorConstant, Vec2(1.5, -2.5)),
            NovaValue.new_int_list(DynamicType.ObjectSetConstant, [1, 2, 3]),
            NovaValue.new_sub_values(
                DynamicType.BoolAnd,
                [NovaValue.new_bool(DynamicType.BoolConstant, True)],
            ),
        ]
        for value in values:
            with self.subTest(kind=value.dynamic_type.name):
                self.assertEqual(NovaValue.read(Reader(dump(value))), value)


class ActionTests(unittest.TestCase):
    def _script(self) -> NovaScript:
        duration = NovaValue.new_float(DynamicType.FloatConstant, 1.0)
        condition = NovaValue.new_bool(DynamicType.BoolConstant, True)
        target = NovaValue.new_int(DynamicType.IntConstant, 3)
        nested = Action(
            closed=False,
            wait=True,
            action_type=ActionType.from_name("Wait", duration=duration),
        )
        actions = [
            Action(
                closed=True,
                wait=False,
                action_type=ActionType.from_name("Wait", duration=duration),
            ),
            Action(
                closed=True,
                wait=True,
                action_type=ActionType.from_name(
                    "Move",
                    target_objects=target,
                    position=NovaValue.new_vector(DynamicType.VectorConstant, Vec2(1.0, 2.0)),
                    global_=condition,
                    duration=duration,
                    easing=NovaValue.new_int(DynamicType.IntConstant, 0),
                ),
            ),
            Action(
                closed=True,
                wait=False,
                action_type=ActionType.from_name(
                    "ConditionBlock",
                    if_actions=[nested],
                    else_actions=[],
                    condition=condition,
                ),
            ),
            Action(
                closed=False,
                wait=False,
                action_type=ActionType.from_name("SetVariable", variable=4, value=None),
            ),
            Action(
                closed=False,
                wait=False,
                action_type=ActionType.from_name(
                    "SetVariableOverTime",
                    variable=4,
                    value=NovaValue.new_int(DynamicType.IntConstant, 9),
                    duration=duration,
                    easing=NovaValue.new_int(DynamicType.IntConstant, 1),
                ),
            ),
            Action(
                closed=True,
                wait=False,
                action_type=ActionType.from_name(
                    "RunFunction",
                    function=FunctionCall(
                        id=12,
                        parameters=[CallParameter(parameter_id=ParameterId(5), value=target)],
                    ),
                ),
            ),
            Action(
                closed=True,
                wait=False,
                action_type=ActionType.from_name(
                    "RepeatForEachObject", actions=[nested], target_objects=target
                ),
            ),
            Action(
                closed=True,
                wait=False,
                action_type=ActionType.from_name(
                    "TransitionIn",
                    type_=target,
                    color=NovaValue.new_color(DynamicType.ColorConstant, Color(1.0, 0.0, 0.0, 1.0)),
                    duration=duration,
                    easing=target,
                ),
            ),
        ]
        return NovaScript(
            script_id=ScriptId(1),
            script_name="test script",
            is_function=False,
            activation_count=2,
            condition=condition,
            activation_list=[],
            parameters=[
                Parameter(
                    parameter_id=ParameterId(5),
                    name="p",
                    static_type=StaticType.Int,
                    default_value=target,
                )
            ],
            variables=[
                Variable(
                    variable_id=VariableId(4),
                    name="v",
                    static_type=StaticType.Int,
                    initial_value=target,
                )
            ],
            actions=actions,
        )

    def test_nova_script_round_trips(self):
        script = self._script()
        decoded = NovaScript.read(Reader(dump(script)))
        self.assertEqual(decoded, script)
        self.assertEqual(dump(decoded), dump(script))

    def test_level_with_nova_script_round_trips(self):
        level = Exolvl.default()
        level.level_data.nova_scripts = [self._script()]
        data = exolvl.dumps(level)
        decoded = exolvl.loads(data)
        self.assertEqual(decoded.level_data.nova_scripts, level.level_data.nova_scripts)
        self.assertEqual(exolvl.dumps(decoded), data)


class ObjectPropertyTests(unittest.TestCase):
    def test_every_object_property_tag_round_trips(self):
        from exopython.exolvl.types._schema import OBJECT_PROPERTY_FIELDS

        samples = {
            "color": Color(0.25, 0.5, 0.75, 1.0),
            "i32": -7,
            "f32": 0.5,
            "vec2": Vec2(1.0, 2.0),
            "bool": True,
            "str": "text",
            "vec_i32": [1, 2, 3],
            "vec_vec_vec2": [[Vec2(1.0, 2.0)], [Vec2(3.0, 4.0), Vec2(5.0, 6.0)]],
        }
        for tag, (name, kind) in OBJECT_PROPERTY_FIELDS.items():
            with self.subTest(tag=tag, name=name):
                prop = ObjectProperty(tag, samples[kind])
                self.assertEqual(ObjectProperty.read(Reader(dump(prop))), prop)
                self.assertEqual(prop.name, name)


class LegacyScriptTests(unittest.TestCase):
    def test_old_script_round_trips(self):
        from exopython.exolvl.types import Script
        from exopython.exolvl.types.datetime import DateTime

        script = Script(
            script_id=uuid.uuid4(),
            name="legacy",
            creation_date=DateTime(123456789012300),
            actions=[
                OldAction(
                    action_type=OldActionType.Wait,
                    wait=True,
                    properties=[OldActionProperty("time", "1.5")],
                )
            ],
        )
        self.assertEqual(Script.read(Reader(dump(script))), script)


class DateTimeTests(unittest.TestCase):
    def test_datetime_round_trips_nanoseconds(self):
        from exopython.exolvl.types.datetime import DateTime

        # 100 ns granularity, not representable as a Python datetime.
        value = DateTime(1_234_567_890_123_456_700)
        self.assertEqual(DateTime.read(Reader(dump(value))), value)
        self.assertEqual(dump(DateTime.read(Reader(dump(value)))), dump(value))


class GzipTests(unittest.TestCase):
    def test_compress_extract(self):
        data = b"hello world" * 100
        self.assertEqual(gzip.extract(gzip.compress(data)), data)


class ImageAndIdTests(unittest.TestCase):
    def test_image_and_ids(self):
        image = Image(b"\x89PNG\r\n")
        self.assertEqual(Image.read(Reader(dump(image))), image)
        from exopython.exolvl.types import EntityId, TileId

        self.assertEqual(EntityId.read(Reader(dump(EntityId(9)))), EntityId(9))
        self.assertEqual(TileId(0).value, 0)


if __name__ == "__main__":
    unittest.main()
