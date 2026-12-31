"""Unity .unitypackage writer — tar.gz of per-asset GUID folders.

Format (what Unity's Package Manager expects):
    <guid>/pathname      → UTF-8 asset path, e.g. "Assets/Hexforge/..."
    <guid>/asset         → file bytes (absent for folders)
    <guid>/asset.meta    → Unity .meta YAML (guid must equal the folder name)

Deterministic: guids are md5(asset path), mtimes fixed → byte-stable builds.
"""

from __future__ import annotations

import hashlib
import io
import tarfile
from dataclasses import dataclass, field
from pathlib import Path

FIXED_MTIME = 1_700_000_000


def asset_guid(path: str) -> str:
    return hashlib.md5(path.encode("utf-8")).hexdigest()


@dataclass
class UnityAsset:
    path: str                      # "Assets/Hexforge/Textures/x.png"
    data: bytes | None = None      # None → folder
    kind: str = "default"          # default | folder | texture | model | mono | material

    @property
    def guid(self) -> str:
        return asset_guid(self.path)


# ── .meta templates ──────────────────────────────────────────────────

def _meta(guid: str, body: str) -> bytes:
    return f"fileFormatVersion: 2\nguid: {guid}\n{body}".encode("utf-8")


def _default_meta(guid: str) -> bytes:
    return _meta(guid,
                 "DefaultImporter:\n"
                 "  externalObjects: {}\n"
                 "  userData: \n  assetBundleName: \n  assetBundleVariant: \n")


def _folder_meta(guid: str) -> bytes:
    # Modern Unity (>=2019) folder meta: folderAsset + DefaultImporter.
    # The legacy "FolderImporter:" block breaks package import in 2022.3+.
    return _meta(guid,
                 "folderAsset: yes\n"
                 "DefaultImporter:\n"
                 "  externalObjects: {}\n"
                 "  userData: \n  assetBundleName: \n  assetBundleVariant: \n")


def _mono_meta(guid: str) -> bytes:
    return _meta(guid,
                 "MonoImporter:\n"
                 "  externalObjects: {}\n"
                 "  serializedVersion: 2\n"
                 "  defaultReferences: []\n"
                 "  executionOrder: 0\n"
                 "  icon: {instanceID: 0}\n"
                 "  userData: \n  assetBundleName: \n  assetBundleVariant: \n")


def _native_meta(guid: str) -> bytes:
    return _meta(guid,
                 "NativeFormatImporter:\n"
                 "  externalObjects: {}\n"
                 "  mainObjectFileID: 2100000\n"
                 "  userData: \n  assetBundleName: \n  assetBundleVariant: \n")


def _model_meta(guid: str) -> bytes:
    return _meta(guid,
                 "ModelImporter:\n"
                 "  serializedVersion: 22200\n"
                 "  materials:\n"
                 "    materialImportMode: 1\n"
                 "    materialName: 0\n"
                 "    materialSearch: 1\n"
                 "    materialLocation: 1\n"
                 "  animations: []\n"
                 "  userData: \n  assetBundleName: \n  assetBundleVariant: \n")


def _texture_meta(guid: str, max_size: int = 4096) -> bytes:
    return _meta(guid, f"""TextureImporter:
  internalIDToNameTable: []
  externalObjects: {{}}
  serializedVersion: 11
  mipmaps:
    mipMapMode: 0
    enableMipMap: 1
    sRGBTexture: 1
    linearTexture: 0
    fadeOut: 0
    borderMipMap: 0
    mipMapsPreserveCoverage: 0
    alphaTestReferenceValue: 0.5
    mipMapFadeDistanceStart: 1
    mipMapFadeDistanceEnd: 3
  bumpmap:
    convertToNormalMap: 0
    externalNormalMap: 0
    heightScale: 0.25
    normalMapFilter: 0
  isReadable: 0
  streamingMipmaps: 0
  streamingMipmapsPriority: 0
  vTOnly: 0
  ignoreMipmapLimit: 0
  grayScaleToAlpha: 0
  generateCubemap: 6
  cubemapConvolution: 0
  seamlessCubemap: 0
  textureFormat: 1
  maxTextureSize: {max_size}
  textureSettings:
    serializedVersion: 2
    filterMode: 1
    aniso: 1
    mipBias: 0
    wrapU: 0
    wrapV: 0
    wrapW: 0
  nPOTScale: 0
  lightmap: 0
  compressionQuality: 50
  spriteMode: 0
  spriteExtrude: 1
  spriteMeshType: 1
  alignment: 0
  spritePivot: {{x: 0.5, y: 0.5, z: 0}}
  spritePixelsToUnits: 100
  spriteBorder: {{x: 0, y: 0, z: 0, w: 0}}
  spriteGenerateFallbackPhysicsShape: 1
  alphaUsage: 1
  alphaIsTransparency: 0
  spriteTessellationDetail: -1
  textureType: 0
  textureShape: 1
  singleChannelComponent: 0
  flipbookRows: 1
  flipbookColumns: 1
  maxTextureSizeSet: 0
  compressionQualitySet: 0
  textureFormatSet: 0
  ignorePngGamma: 0
  applyGammaDecoding: 0
  swizzle: 50462976
  cookieLightType: 0
  platformSettings:
  - serializedVersion: 3
    buildTarget: DefaultTexturePlatform
    maxTextureSize: {max_size}
    resizeAlgorithm: 0
    textureFormat: -1
    textureCompression: 1
    compressionQuality: 50
    crunchedCompression: 0
    allowsAlphaSplitting: 0
    overridden: 0
    androidETC2FallbackOverride: 0
    forceMaximumCompressionQuality_BC6H_BC7: 0
  spriteSheet:
    serializedVersion: 2
    sprites: []
    outline: []
    physicsShape: []
    bones: []
    spriteID: 
    internalID: 0
    vertices: []
    indices: 
    edges: []
    weights: []
    secondaryTextures: []
    nameFileIdTable: {{}}
  pSDRemoveMatte: 0
  userData: 
  assetBundleName: 
  assetBundleVariant: 
""")


def _prefab_meta(guid: str) -> bytes:
    # Prefab main object = root GameObject (fileID 100100000).
    return _meta(guid,
                 "NativeFormatImporter:\n"
                 "  externalObjects: {}\n"
                 "  mainObjectFileID: 100100000\n"
                 "  userData: \n  assetBundleName: \n  assetBundleVariant: \n")


def _meta_for(asset: UnityAsset) -> bytes:
    return {
        "folder": _folder_meta,
        "texture": _texture_meta,
        "model": _model_meta,
        "mono": _mono_meta,
        "material": _native_meta,
        "prefab": _prefab_meta,
        "default": _default_meta,
    }[asset.kind](asset.guid)


def write_unitypackage(path: Path | str, assets: list[UnityAsset]) -> None:
    """Write a deterministic .unitypackage tar.gz from asset definitions."""
    import gzip

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as raw:
        # filename='' + mtime=0 → byte-identical builds across runs/paths
        with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
            # USTAR (not GNU/PAX): Unity's package importer is a strict
            # ustar reader — GNU/PAX extended headers can fail the import.
            with tarfile.open(fileobj=gz, mode="w",
                              format=tarfile.USTAR_FORMAT) as tf:
                for asset in sorted(assets, key=lambda a: a.path):
                    guid = asset.guid

                    def add(name: str, payload: bytes) -> None:
                        info = tarfile.TarInfo(name=f"{guid}/{name}")
                        info.size = len(payload)
                        info.mtime = FIXED_MTIME
                        info.uid = info.gid = 0
                        info.uname = info.gname = ""
                        info.mode = 0o644
                        tf.addfile(info, io.BytesIO(payload))

                    add("pathname", asset.path.encode("utf-8"))
                    add("asset.meta", _meta_for(asset))
                    if asset.data is not None:
                        add("asset", asset.data)


def material_yaml(name: str, *, basecolor_guid: str, normal_guid: str,
                  metallic_guid: str) -> bytes:
    """Built-in Standard shader material (URP/HDRP users: assign pipeline shader)."""
    return f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!21 &2100000
Material:
  serializedVersion: 8
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_Name: {name}
  m_Shader: {{fileID: 46, guid: 0000000000000000f000000000000000, type: 0}}
  m_Parent: {{fileID: 0}}
  m_ModifiedSerializedProperties: 0
  m_ValidKeywords:
  - _NORMALMAP
  - _METALLICGLOSSMAP
  m_InvalidKeywords: []
  m_LightmapFlags: 4
  m_EnableInstancingVariants: 0
  m_DoubleSidedGI: 0
  m_CustomRenderQueue: -1
  stringTagMap: {{}}
  disabledShaderPasses: []
  m_LockedProperties: 
  m_SavedProperties:
    serializedVersion: 3
    m_TexEnvs:
    - _BumpMap:
        m_Texture: {{fileID: 2800000, guid: {normal_guid}, type: 3}}
        m_Scale: {{x: 1, y: 1}}
        m_Offset: {{x: 0, y: 0}}
    - _MainTex:
        m_Texture: {{fileID: 2800000, guid: {basecolor_guid}, type: 3}}
        m_Scale: {{x: 1, y: 1}}
        m_Offset: {{x: 0, y: 0}}
    - _MetallicGlossMap:
        m_Texture: {{fileID: 2800000, guid: {metallic_guid}, type: 3}}
        m_Scale: {{x: 1, y: 1}}
        m_Offset: {{x: 0, y: 0}}
    m_Ints: []
    m_Floats:
    - _BumpScale: 1
    - _Glossiness: 0.45
    - _Metallic: 1
    - _Mode: 0
    - _SrcBlend: 1
    - _DstBlend: 0
    - _ZWrite: 1
    m_Colors:
    - _Color: {{r: 1, g: 1, b: 1, a: 1}}
    - _EmissionColor: {{r: 0, g: 0, b: 0, a: 1}}
  m_BuildTextureStacks: []
""".encode("utf-8")


def prefab_yaml(name: str, *, mesh_guid: str, material_guid: str) -> bytes:
    """Minimal valid prefab: Transform + MeshRenderer + MeshFilter.

    fileID 4300000 = mesh sub-asset of an imported model (OBJ);
    fileID 2100000 = Material main object. Clean theme is the preset.
    """
    return f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1 &100100000
GameObject:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  serializedVersion: 6
  m_Component:
  - component: {{fileID: 400000}}
  - component: {{fileID: 230000}}
  - component: {{fileID: 330000}}
  m_Layer: 0
  m_Name: {name}
  m_TagString: Untagged
  m_Icon: {{fileID: 0}}
  m_NavMeshLayer: 0
  m_StaticEditorFlags: 0
  m_IsActive: 1
--- !u!4 &400000
Transform:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 100100000}}
  serializedVersion: 2
  m_LocalRotation: {{x: 0, y: 0, z: 0, w: 1}}
  m_LocalPosition: {{x: 0, y: 0, z: 0}}
  m_LocalScale: {{x: 1, y: 1, z: 1}}
  m_Children: []
  m_Father: {{fileID: 0}}
--- !u!23 &230000
MeshRenderer:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 100100000}}
  m_Enabled: 1
  m_CastShadows: 1
  m_ReceiveShadows: 1
  m_DynamicOccludee: 1
  m_StaticShadowCaster: 0
  m_MotionVectors: 1
  m_LightProbeUsage: 1
  m_ReflectionProbeUsage: 1
  m_RayTracingMode: 2
  m_RayTraceProcedural: 0
  m_SmallMeshCulling: 1
  m_ForceMeshLod: -1
  m_Materials:
  - {{fileID: 2100000, guid: {material_guid}, type: 2}}
  m_StaticBatchInfo:
    firstSubMesh: 0
    subMeshCount: 0
  m_StaticBatchRoot: {{fileID: 0}}
  m_ProbeAnchor: {{fileID: 0}}
  m_LightProbeVolumeOverride: {{fileID: 0}}
  m_ScaleInLightmap: 1
  m_ReceiveGI: 1
  m_PreserveUVs: 1
  m_IgnoreNormalsForChartDetection: 0
  m_ImportantGI: 0
  m_StitchLightmapSeams: 1
  m_RendererPriority: 0
--- !u!33 &330000
MeshFilter:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 100100000}}
  m_Mesh: {{fileID: 4300000, guid: {mesh_guid}, type: 3}}
""".encode("utf-8")
