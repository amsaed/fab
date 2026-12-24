"""Minimal glTF 2.0 binary (GLB) writer — self-contained, PBR material."""

from __future__ import annotations

import json
import struct
from typing import Sequence

import numpy as np

from .mesh import Mesh

_JSON_CHUNK = 0x4E4F534A  # 'JSON'
_BIN_CHUNK = 0x004E4942   # 'BIN\0'


def _pad4(b: bytes, fill: bytes = b"\x00") -> bytes:
    r = len(b) % 4
    return b if r == 0 else b + fill * (4 - r)


class _Buffer:
    def __init__(self) -> None:
        self.data = bytearray()

    def add(self, payload: bytes, *, pad: bool = True) -> tuple[int, int]:
        """Append (offset, length); 4-byte aligned start."""
        while len(self.data) % 4:
            self.data.append(0)
        off = len(self.data)
        self.data += payload
        if pad:
            while len(self.data) % 4:
                self.data.append(0)
        return off, len(payload)


def build_glb(models: Sequence[tuple[str, Mesh]],
              images: dict[str, bytes],
              material: dict) -> bytes:
    """models: [(name, mesh)] sharing one PBR material.

    material keys: basecolor / normal / metallic_roughness → image dict keys.
    """
    buf = _Buffer()
    buffer_views: list[dict] = []
    accessors: list[dict] = []
    meshes_json: list[dict] = []
    nodes_json: list[dict] = []

    def view(offset: int, length: int, target: int | None = None) -> int:
        bv: dict = {"buffer": 0, "byteOffset": offset, "byteLength": length}
        if target:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    for name, mesh in models:
        pos = np.asarray(mesh.positions, dtype="<f4")
        nrm = np.asarray(mesh.normals, dtype="<f4")
        uv = np.asarray(mesh.uvs, dtype="<f4")
        idx = np.asarray(mesh.indices, dtype="<u4").reshape(-1)

        o, l = buf.add(pos.tobytes())
        pos_bv = view(o, l, 34962)
        o, l = buf.add(nrm.tobytes())
        nrm_bv = view(o, l, 34962)
        o, l = buf.add(uv.tobytes())
        uv_bv = view(o, l, 34962)
        o, l = buf.add(idx.tobytes())
        idx_bv = view(o, l, 34963)

        pos_acc = len(accessors)
        accessors.append({
            "bufferView": pos_bv, "componentType": 5126, "count": len(pos),
            "type": "VEC3",
            "min": [float(pos[:, i].min()) for i in range(3)],
            "max": [float(pos[:, i].max()) for i in range(3)],
        })
        accessors.append({"bufferView": nrm_bv, "componentType": 5126,
                          "count": len(nrm), "type": "VEC3"})
        accessors.append({"bufferView": uv_bv, "componentType": 5126,
                          "count": len(uv), "type": "VEC2"})
        acc_idx = len(accessors)
        accessors.append({"bufferView": idx_bv, "componentType": 5125,
                          "count": len(idx), "type": "SCALAR"})

        meshes_json.append({
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": pos_acc, "NORMAL": pos_acc + 1,
                               "TEXCOORD_0": pos_acc + 2},
                "indices": acc_idx,
                "material": 0,
                "mode": 4,
            }],
        })
        nodes_json.append({"name": name, "mesh": len(meshes_json) - 1})

    # embedded images
    images_json: list[dict] = []
    textures_json: list[dict] = []
    for img_name, png in images.items():
        o, l = buf.add(png)
        images_json.append({"name": img_name, "mimeType": "image/png",
                            "bufferView": view(o, l)})
        textures_json.append({"sampler": 0, "source": len(images_json) - 1})

    tex_index = {k: i for i, k in enumerate(images.keys())}
    pbr: dict = {"metallicFactor": 1.0, "roughnessFactor": 1.0}
    if material.get("basecolor") in tex_index:
        pbr["baseColorTexture"] = {"index": tex_index[material["basecolor"]]}
    if material.get("metallic_roughness") in tex_index:
        pbr["metallicRoughnessTexture"] = {"index": tex_index[material["metallic_roughness"]]}
    mat_json: dict = {"name": material.get("name", "kit_material"), "pbrMetallicRoughness": pbr}
    if material.get("normal") in tex_index:
        mat_json["normalTexture"] = {"index": tex_index[material["normal"]]}

    gltf = {
        "asset": {"version": "2.0", "generator": "fab-factory gen3d"},
        "scene": 0,
        "scenes": [{"name": "hexforge_kit", "nodes": list(range(len(nodes_json)))}],
        "nodes": nodes_json,
        "meshes": meshes_json,
        "materials": [mat_json],
        "textures": textures_json,
        "images": images_json,
        "samplers": [{"magFilter": 9729, "minFilter": 9987,
                      "wrapS": 10497, "wrapT": 10497}],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(buf.data)}],
    }
    if not textures_json:
        gltf.pop("textures")
        gltf.pop("images")
        gltf.pop("samplers")

    json_bytes = _pad4(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), fill=b" ")
    bin_bytes = bytes(buf.data)
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    out = bytearray()
    out += struct.pack("<4sII", b"glTF", 2, total)
    out += struct.pack("<II", len(json_bytes), _JSON_CHUNK)
    out += json_bytes
    out += struct.pack("<II", len(bin_bytes), _BIN_CHUNK)
    out += bin_bytes
    assert len(out) == total, "GLB length mismatch"
    return bytes(out)


def write_glb(path, models, images, material) -> None:
    with open(path, "wb") as fh:
        fh.write(build_glb(models, images, material))
