"""Add FH3 bind-pose corrections to Encore's own avatar vertex shader."""

import json

SHADER_LENGTH = 0x1A75
POINTER_INSTRUCTION = 0x50FE4D
LENGTH_INSTRUCTION = 0x50FE5C


def vertex_shader(root, image):
    start = image.index(b"\nstruct Frame {\n")
    original = image[start:start + SHADER_LENGTH].decode("ascii")
    line = "            p += w * (m * vec4<f32>(v.pos, 1.0)).xyz;"
    assert original.count(line) == 1
    roster = [f"{sex}d{number}" for sex in "fm" for number in range(1, 8)]
    rigs = [json.loads((root / "drivers-retargeted" / driver / "rig.json").read_text()) for driver in roster]
    parents = rigs[0]["parents"]
    assert all(rig["parents"] == parents and len(rig["target"]) == len(parents) == 71 for rig in rigs)
    offsets = ",\n".join("    vec3<f32>(" + ", ".join(f"{a - b:.8f}" for a, b in zip(target, stock)) + ")"
                       for rig in rigs for target, stock in zip(rig["target"], rig["stock"]))
    table = ", ".join(f"{p}u" for p in parents)
    functions = f"""
const fh3_parent = array<u32, 71>({table});
const fh3_delta = array<vec3<f32>, 994>(
{offsets}
);

fn fh3_translation(rig: u32, joint: u32) -> vec3<f32> {{
    // The animation matrix already rotates around Encore's stock joint.
    // Move that pivot to the driver joint and carry each changed local
    // bind offset through the animated parent's rotation.
    let start = rig * 71u;
    var child = joint;
    var correction = -(frame.bones[joint] * vec4<f32>(fh3_delta[start + joint], 0.0)).xyz;
    for (var depth = 0u; depth < 32u; depth++) {{
        let parent = fh3_parent[child];
        let child_delta = fh3_delta[start + child];
        if (parent >= 71u) {{
            correction += child_delta;
            break;
        }}
        let extra = child_delta - fh3_delta[start + parent];
        correction += (frame.bones[parent] * vec4<f32>(extra, 0.0)).xyz;
        child = parent;
    }}
    return correction;
}}
"""
    replacement = line + """
            if (v.nuv == 2.0 && v.uv01.z == -1234.0 && v.uv01.w >= 0.0 && v.uv01.w < 14.0 && v.bones[k] < 71u) {
                p += w * fh3_translation(u32(v.uv01.w), v.bones[k]);
            }"""
    assert original.count("@vertex\nfn vs(v: VIn)") == 1
    enhanced = original.replace("@vertex\nfn vs(v: VIn)", functions + "\n@vertex\nfn vs(v: VIn)").replace(line, replacement)
    return start, enhanced.encode("ascii")
