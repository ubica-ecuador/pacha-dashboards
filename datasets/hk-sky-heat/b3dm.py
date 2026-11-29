# Reads a b3dm (Batched 3D Model) of LandsD's building tileset into triangles in ECEF metres. A minimal glTF
# reader: positions and indices only (the tiles carry KHR_texture_basisu textures and byteStride 0, which
# general loaders refuse), with the node transforms applied.
import json, struct
import numpy as np

# glTF is Y-up; 3D Tiles is Z-up: x, y, z -> x, -z, y
Y_UP_TO_Z_UP = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=float)
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def _accessor(j, binb, i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    dt = np.dtype(CT[a['componentType']]); n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride') or dt.itemsize * n
    if stride == dt.itemsize * n:
        return np.frombuffer(binb, dt, a['count'] * n, off).reshape(a['count'], n)
    raw = np.frombuffer(binb, np.uint8, stride * (a['count'] - 1) + dt.itemsize * n, off)
    rows = np.lib.stride_tricks.as_strided(raw, (a['count'], dt.itemsize * n), (stride, 1))
    return rows.copy().view(dt).reshape(a['count'], n)


def _local(node):
    if 'matrix' in node:
        return np.array(node['matrix'], dtype=float).reshape(4, 4).T
    M = np.eye(4)
    if 'scale' in node: M = np.diag([*node['scale'], 1]) @ M
    if 'rotation' in node:
        x, y, z, w = node['rotation']
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        Rm = np.eye(4); Rm[:3, :3] = R; M = Rm @ M
    if 'translation' in node:
        Tm = np.eye(4); Tm[:3, 3] = node['translation']; M = Tm @ M
    return M


def triangles(data, origin):
    """(n, 3, 3) triangle vertices in ECEF."""
    magic, version, length, ftj, ftb, btj, btb = struct.unpack('<4sIIIIII', data[:28])
    assert magic == b'b3dm', magic
    ft = json.loads(data[28:28 + ftj] or b'{}')
    rtc = np.array(ft.get('RTC_CENTER', [0, 0, 0]), dtype=float)
    glb = data[28 + ftj + ftb + btj + btb:length]
    jl = struct.unpack('<I', glb[12:16])[0]
    j = json.loads(glb[20:20 + jl])
    binb = glb[20 + jl + 8:]
    out = []

    def visit(ni, parent):
        node = j['nodes'][ni]; M = parent @ _local(node)
        if 'mesh' in node:
            for p in j['meshes'][node['mesh']]['primitives']:
                if p.get('mode', 4) != 4:
                    continue
                v = _accessor(j, binb, p['attributes']['POSITION']).astype(float)
                idx = _accessor(j, binb, p['indices']).ravel().astype(np.int64) if 'indices' in p else np.arange(len(v))
                vh = np.c_[v, np.ones(len(v))] @ (Y_UP_TO_Z_UP @ M).T
                out.append(vh[:, :3][idx.reshape(-1, 3)] + rtc + origin)
        for c in node.get('children', []):
            visit(c, M)

    scenes = j.get('scenes', [{'nodes': list(range(len(j['nodes'])))}])
    for ni in scenes[j.get('scene', 0)]['nodes']:
        visit(ni, np.eye(4))
    return np.concatenate(out) if out else np.zeros((0, 3, 3))
