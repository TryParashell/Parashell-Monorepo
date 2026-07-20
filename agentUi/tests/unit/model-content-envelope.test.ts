import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { modelMessageSchema, type ModelMessage } from "ai";

import { genericEnvelopeToModelOutput } from "../../lib/model-content-envelope";
import { sanitizeModelMessages } from "../../lib/sanitize-model-messages";

const FREECAD_PAD_OUTPUT = {
  Name: "CubePad",
  Label: "10 mm Cube Pad",
  TypeId: "PartDesign::Pad",
  Properties: {
    AddSubShape: "<Solid object at 000001B0B2BB4950>",
    AllowMultiFace: true,
    AlongSketchNormal: true,
    BaseFeature: "None",
    Direction: { x: 0, y: 0, z: 1 },
    ExpressionEngine: [],
    FuzzyTolerance: 0,
    Label: "10 mm Cube Pad",
    Label2: "",
    Length: "10.0 mm",
    Length2: "10.0 mm",
    Midplane: false,
    Offset: "0.0 mm",
    Offset2: "0.0 mm",
    Placement: {
      Base: { x: 0, y: 0, z: 0 },
      Rotation: { Axis: { x: 0, y: 0, z: 1 }, Angle: 0 },
    },
    PreviewShape: "<Shape object at 000001B0B2BB4E20>",
    Profile: ["<Sketcher::SketchObject>", []],
    ReferenceAxis: "None",
    Refine: true,
    Reversed: false,
    Shape: "<Solid object at 000001B0B2BB5240>",
    ShapeMaterial: "<Material at 000001B0B22CC250>",
    SideType: "One side",
    Suppressed: false,
    SuppressedShape: "<Shape object at 000001B0B2BB5660>",
    TaperAngle: "0.0 deg",
    TaperAngle2: "0.0 deg",
    Type: "Length",
    Type2: "Length",
    UpToFace: "None",
    UpToFace2: "None",
    UpToShape: [],
    UpToShape2: [],
    UseCustomVector: false,
    Visibility: true,
    _Body: "<body object>",
    _ElementMapVersion: "15.70200.5",
  },
  Placement: {
    Base: { x: 0, y: 0, z: 0 },
    Rotation: { Axis: { x: 0, y: 0, z: 1 }, Angle: 0 },
  },
  Shape: {
    Volume: 999.9999999999998,
    Area: 599.9999999999999,
    VertexCount: 8,
    EdgeCount: 12,
    FaceCount: 6,
  },
  ViewObject: {
    ShapeColor: [0.4470590054988861, 0.4745100140571594, 0.5019609928131104, 1],
    Transparency: 0,
    Visibility: true,
    DisplayMode: "Flat Lines",
    LineColor: [
      0.09803921729326248, 0.09803921729326248, 0.09803921729326248, 1,
    ],
    PointColor: [
      0.09803921729326248, 0.09803921729326248, 0.09803921729326248, 1,
    ],
    LineWidth: 2,
    PointSize: 2,
  },
};

function toolMessageWith(output: unknown): ModelMessage {
  return {
    role: "tool",
    content: [
      {
        type: "tool-result",
        toolCallId: "call_xS3ws8olH66upH7HBE91q83d",
        toolName: "get_object",
        output,
      },
    ],
  } as ModelMessage;
}

describe("genericEnvelopeToModelOutput with FreeCAD tool results", () => {
  it("passes a realistic FreeCAD object through as JSON without loss", () => {
    const output = genericEnvelopeToModelOutput({ output: FREECAD_PAD_OUTPUT });
    assert.deepEqual(output, { type: "json", value: FREECAD_PAD_OUTPUT });
  });

  it("produces a tool-result output that forms a valid ModelMessage", () => {
    const output = genericEnvelopeToModelOutput({ output: FREECAD_PAD_OUTPUT });
    const message = toolMessageWith(output);
    assert.equal(modelMessageSchema.safeParse(message).success, true);
    assert.equal(sanitizeModelMessages([message])[0], message);
  });

  it("survives the wire round-trip shape produced by the FreeCAD bridge", () => {
    const wireText = JSON.stringify(FREECAD_PAD_OUTPUT);
    const output = genericEnvelopeToModelOutput({
      output: JSON.parse(wireText),
    });
    assert.equal(output.type, "json");
    assert.equal(
      JSON.stringify(output.value),
      JSON.stringify(FREECAD_PAD_OUTPUT),
    );
  });

  it("strips non-serializable values so the output stays schema-valid", () => {
    const withJunk = {
      ...FREECAD_PAD_OUTPUT,
      Properties: {
        ...FREECAD_PAD_OUTPUT.Properties,
        Callback: () => 1,
        Missing: undefined,
        NotANumber: Number.NaN,
        Infinite: Number.POSITIVE_INFINITY,
      },
    };
    const output = genericEnvelopeToModelOutput({ output: withJunk });
    const message = toolMessageWith(output);
    assert.equal(modelMessageSchema.safeParse(message).success, true);

    const value = output.value as { Properties: Record<string, unknown> };
    assert.equal("Callback" in value.Properties, false);
    assert.equal("Missing" in value.Properties, false);
    assert.equal(value.Properties.NotANumber, null);
    assert.equal(value.Properties.Infinite, null);
  });
});
